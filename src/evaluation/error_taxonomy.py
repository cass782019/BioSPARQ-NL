"""Taxonomia de erros (sugestao #4 do revisor).

Classifica cada questao falha dos output/eval_*.json em 7 categorias pedidas pelo
revisor, reusando:
  - data/friction_audit.json  (9 irredutiveis ja rotuladas por humano/auditoria)
  - validation.errors / validation.warnings / execution.error de cada eval_*.json

Gera:
  - output/error_taxonomy.md          (tabela legivel + por modelo)
  - output/tables/error_taxonomy.tex  (fragmento LaTeX p/ o paper)

Roda 100% OFFLINE (so le JSON ja gravado). Nao precisa Fuseki nem LM Studio.

Uso:
  PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.error_taxonomy
  PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.error_taxonomy --scenario scenario_a_with_validation
"""
import argparse
import json
import os
import sys

# Categorias do revisor (chave interna -> rotulo PT exibido)
FINE_LABELS = {
    "entity_not_recognized": "Entidade nao reconhecida",
    "nonexistent_property": "Propriedade inexistente",
    "wrong_prefix": "Prefixo incorreto",
    "wrong_cross_graph_join": "Juncao cross-graph incorreta",
    "missing_inference": "Ausencia de inferencia",
    "empty_result": "Resultado vazio",
    "llm_error": "Erro do LLM",
    "other": "Outro",
    "ok": "(acerto)",
}

# Mapa categoria fina -> bucket grosso usado em metrics_extended (#3)
FINE_TO_COARSE = {
    "wrong_prefix": "sintatico",
    "nonexistent_property": "esquema",
    "wrong_cross_graph_join": "esquema",
    "entity_not_recognized": "esquema",
    "missing_inference": "semantico",
    "empty_result": "semantico",
    "llm_error": "sintatico",   # malformed por padrao; sobrescrito p/ ambiguidade lexical
    "other": "outro",
    "ok": "ok",
}

# Mapa friction_audit.category -> categoria fina desta taxonomia
FRICTION_CATEGORY_MAP = {
    "alinhamento_puro": "wrong_cross_graph_join",
    "closure_incompleta": "missing_inference",
    "ambiguidade_lexical": "llm_error",
    "erro_modelagem_gold": "empty_result",
}


def load_friction(path="data/friction_audit.json"):
    """Retorna dict question_id -> entrada da auditoria (ou {} se ausente)."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return {q["question_id"]: q for q in data.get("questions", [])}


def _text_of(result):
    """Concatena mensagens de erro/aviso de uma questao em texto unico minusculo."""
    val = result.get("validation", {})
    exe = result.get("execution", {})
    parts = list(val.get("errors", [])) + list(val.get("warnings", []))
    if exe.get("error"):
        parts.append(str(exe["error"]))
    return " ".join(parts).lower()


def _is_cross_graph(sparql):
    s = sparql or ""
    n_graphs = len({g for g in ("urn:doid", "urn:hpo", "urn:hpoa", "urn:inferred") if g in s})
    join_hint = ("mim:" in s.lower() or "omim:" in s.lower() or "source_id" in s)
    return n_graphs >= 2 and join_hint


def _uses_closure(sparql):
    s = sparql or ""
    return "subclassof+" in s.lower() or "subclassof*" in s.lower()


def classify(result, friction=None):
    """Classifica uma questao -> {"fine", "coarse"}.

    Precedencia: auditoria humana (friction_audit) > sinais do eval.
    Heuristica marcada 🟡 INFERIDO quando derivada de strings de erro.
    """
    friction = friction or {}
    qid = result.get("question_id")

    # Acerto: nao e erro
    if result.get("meets_expected"):
        return {"fine": "ok", "coarse": "ok"}

    # 1) Auditoria humana tem prioridade (so cobre as 9 irredutiveis)
    if qid in friction:
        cat = friction[qid].get("category")
        fine = FRICTION_CATEGORY_MAP.get(cat, "other")
        coarse = "semantico" if fine == "llm_error" else FINE_TO_COARSE.get(fine, "outro")
        return {"fine": fine, "coarse": coarse}

    # 2) Sinais do proprio eval
    text = _text_of(result)
    sparql = result.get("sparql", "")
    exe = result.get("execution", {})

    # 2a) prefixo
    if ("prefix" in text or "unresolved prefixed name" in text or "undefined_prefix" in text
            or "missing_prefix" in text):
        return {"fine": "wrong_prefix", "coarse": "sintatico"}

    # 2b) entidade / NER
    if "entitylinking" in text or "entity" in text:
        return {"fine": "entity_not_recognized", "coarse": "esquema"}

    # 2c) propriedade/predicado inexistente
    if "unsafe_predicate" in text or "predicate" in text or "unknown property" in text:
        return {"fine": "nonexistent_property", "coarse": "esquema"}

    # 2d) grafo invalido
    if "unsafe_graph" in text:
        return {"fine": "wrong_cross_graph_join", "coarse": "esquema"}

    # 2e) sintaxe malformada (atribuida ao LLM)
    if ("syntax_error" in text or "querybadformed" in text or "parse error" in text
            or "bad request" in text):
        return {"fine": "llm_error", "coarse": "sintatico"}

    # 2e2) falha de GERACAO/infra do LLM (modelo travou ao gerar) -> Erro do LLM,
    #       mas coarse=outro (nao e sintatico/esquema/semantico da query)
    if ("llm backend error" in text or "index out of range" in text
            or "connection error" in text or "timed out" in text or "timeout" in text):
        return {"fine": "llm_error", "coarse": "outro"}

    # 2e3) falha de ENGINE (query valida que o Fuseki nao executou: too-complex/internal)
    if "endpointinternalerror" in text or "endpoint returned the http status" in text:
        return {"fine": "other", "coarse": "outro"}

    # 2f) executou mas veio vazio quando esperava resultado
    executed = exe.get("success", False)
    count = exe.get("count", 0)
    expected = result.get("expected_min_results", 1)
    if executed and count == 0 and expected > 0:
        if _is_cross_graph(sparql):
            return {"fine": "wrong_cross_graph_join", "coarse": "esquema"}
        if _uses_closure(sparql):
            return {"fine": "missing_inference", "coarse": "semantico"}
        return {"fine": "empty_result", "coarse": "semantico"}

    # 2f2) executou e retornou linhas, mas abaixo do esperado (falha silenciosa) -> semantico
    if executed and count > 0:
        if _is_cross_graph(sparql):
            return {"fine": "wrong_cross_graph_join", "coarse": "semantico"}
        if _uses_closure(sparql):
            return {"fine": "missing_inference", "coarse": "semantico"}
        return {"fine": "other", "coarse": "semantico"}

    # 2g) fallback
    return {"fine": "other", "coarse": "outro"}


def _load_eval(path, scenario):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    block = data.get(scenario, {})
    return data.get("model", os.path.basename(path)), block.get("results", [])


def aggregate(eval_dir="output", scenario="scenario_a_with_validation"):
    friction = load_friction()
    per_model = {}   # model -> {fine: count}
    totals = {k: 0 for k in FINE_LABELS}
    eval_files = sorted(
        os.path.join(eval_dir, f)
        for f in os.listdir(eval_dir)
        if f.startswith("eval_") and f.endswith(".json")
    )
    for path in eval_files:
        model, results = _load_eval(path, scenario)
        counts = {k: 0 for k in FINE_LABELS}
        for r in results:
            fine = classify(r, friction)["fine"]
            counts[fine] += 1
            totals[fine] += 1
        per_model[model] = counts
    return per_model, totals, eval_files


def to_markdown(per_model, totals):
    error_keys = [k for k in FINE_LABELS if k not in ("ok",)]
    lines = ["# Taxonomia de erros — BioSPARQL-NL", ""]
    lines.append("Classificacao automatica das questoes que NAO atingiram o esperado, agregada sobre")
    lines.append("todos os `output/eval_*.json` (cenario com validacao). Categorias = sugestao #4 do revisor.")
    lines.append("")
    lines.append("## Total por categoria (todos os modelos)")
    lines.append("")
    lines.append("| Categoria de erro | Ocorrencias |")
    lines.append("|---|---:|")
    for k in error_keys:
        lines.append(f"| {FINE_LABELS[k]} | {totals[k]} |")
    lines.append(f"| **Acertos** | {totals['ok']} |")
    lines.append("")
    lines.append("## Por modelo")
    lines.append("")
    header = "| Modelo | " + " | ".join(FINE_LABELS[k] for k in error_keys) + " |"
    sep = "|---|" + "---:|" * len(error_keys)
    lines.append(header)
    lines.append(sep)
    for model, counts in per_model.items():
        row = f"| {model} | " + " | ".join(str(counts[k]) for k in error_keys) + " |"
        lines.append(row)
    lines.append("")
    lines.append("> Fonte: `data/friction_audit.json` (9 irredutiveis rotuladas) + sinais de "
                 "`validation.errors`/`execution.error`. Categorias derivadas de strings de erro = 🟡 INFERIDO.")
    return "\n".join(lines)


def to_latex(totals):
    error_keys = [k for k in FINE_LABELS if k not in ("ok",)]
    rows = "\n".join(
        f"    {FINE_LABELS[k]:<30} & {totals[k]} \\\\" for k in error_keys
    )
    return f"""\\begin{{table}}[H]
\\centering
\\caption{{An\\'alise de erros por categoria (agregado multi-modelo).}}
\\label{{tab:taxonomia_erros}}
\\small
\\begin{{tabular}}{{lr}}
\\toprule
\\textbf{{Categoria de erro}} & \\textbf{{Ocorr.}} \\\\
\\midrule
{rows}
\\bottomrule
\\end{{tabular}}
\\end{{table}}"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Taxonomia de erros BioSPARQL-NL (#4)")
    parser.add_argument("--scenario", default="scenario_a_with_validation")
    parser.add_argument("--eval-dir", default="output")
    args = parser.parse_args()

    per_model, totals, eval_files = aggregate(args.eval_dir, args.scenario)
    if not eval_files:
        print("[FAIL] nenhum output/eval_*.json encontrado")
        return

    os.makedirs("output/tables", exist_ok=True)
    md = to_markdown(per_model, totals)
    with open("output/error_taxonomy.md", "w", encoding="utf-8") as f:
        f.write(md)
    with open("output/tables/error_taxonomy.tex", "w", encoding="utf-8") as f:
        f.write(to_latex(totals))

    print(f"[OK] {len(eval_files)} eval files processados")
    for k, v in totals.items():
        if k != "ok":
            print(f"  {FINE_LABELS[k]:<30} {v}")
    print("[OK] output/error_taxonomy.md")
    print("[OK] output/tables/error_taxonomy.tex")


if __name__ == "__main__":
    main()
