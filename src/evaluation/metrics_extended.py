"""Metricas robustas (sugestao #3 do revisor).

Estende as metricas de run_evaluation.py com:
  - precision / recall / F1 dos RESULTADOS (conjunto-resposta gerado x gold)
  - taxa de consulta executavel
  - taxa de consulta vazia INDEVIDA (valida + executou + 0 linhas quando esperava >0)
  - taxa de erro sintatico / de esquema / semantico (via src.evaluation.error_taxonomy)

P/R/F1 EXATO precisa do conjunto-resposta gold por questao. Duas fontes, nesta ordem:
  1. output/gold_sets.json  -> gerado por src.evaluation.build_gold_sets (executa as queries
     gold no Fuseki UMA vez). Comparacao por VALORES das linhas, ignorando nomes de variaveis.
  2. fallback: campo `expected_contains` do gold (proxy de recall sobre substrings esperadas).

Le 100% offline (os bindings GERADOS ja estao em output/eval_*.json). So o passo 1 (gold_sets)
precisa de Fuseki, e e opcional.

Uso:
  PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.metrics_extended
  PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.metrics_extended --model output/eval_claude-sonnet-4-20250514.json
"""
import argparse
import json
import os
import sys

try:
    from src.evaluation.error_taxonomy import classify, load_friction
except ImportError:  # execucao fora de modulo
    from error_taxonomy import classify, load_friction


def normalize_rows(results):
    """Conjunto de linhas como set de frozenset(valores), ignorando nomes de variaveis.

    Cada binding SPARQL row = {var: {"value": ..., "type": ...}}. Reduz a frozenset dos
    valores -> robusto a renomeacao de variaveis entre query gold e query gerada.
    """
    out = set()
    for row in results or []:
        vals = []
        for cell in row.values():
            if isinstance(cell, dict):
                vals.append(str(cell.get("value", "")))
            else:
                vals.append(str(cell))
        out.add(frozenset(vals))
    return out


def prf(gold_set, pred_set):
    """Precision/recall/F1 de conjuntos. Convencao: conjuntos vazios -> 1.0 se ambos vazios."""
    if not gold_set and not pred_set:
        return 1.0, 1.0, 1.0
    inter = len(gold_set & pred_set)
    precision = inter / len(pred_set) if pred_set else 0.0
    recall = inter / len(gold_set) if gold_set else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return precision, recall, f1


def load_gold_questions(path="data/gold_standard/questions.json"):
    with open(path, encoding="utf-8") as f:
        qs = json.load(f)
    return {q["id"]: q for q in qs}


def load_gold_sets(path="output/gold_sets.json"):
    """{qid: {"rows": [[v,..],..]}} -> {qid: set(frozenset)}. Vazio se arquivo ausente."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    out = {}
    for qid, entry in raw.items():
        out[qid] = {frozenset(str(v) for v in row) for row in entry.get("rows", [])}
    return out


def _expected_contains_proxy(result, gold_q):
    """Proxy de recall quando nao ha gold_sets: fracao de `expected_contains` presentes."""
    expected = (gold_q or {}).get("expected_contains")
    if not expected:
        return None
    blob = json.dumps(result.get("execution", {}).get("results", []), ensure_ascii=False).lower()
    hit = sum(1 for e in expected if e.lower() in blob)
    recall = hit / len(expected)
    # sem conjunto gold completo nao da p/ precision; reporta recall como proxy e F1=None
    return recall


def compute(results, gold_questions, gold_sets, friction):
    total = len(results)
    if total == 0:
        return {}

    executable = sum(1 for r in results if r["execution"].get("success", False))
    empty_undue = sum(
        1 for r in results
        if r["execution"].get("success", False)
        and r["execution"].get("count", 0) == 0
        and r.get("expected_min_results", 1) > 0
    )

    # erros por bucket grosso
    coarse_counts = {"sintatico": 0, "esquema": 0, "semantico": 0, "outro": 0, "ok": 0}
    for r in results:
        coarse_counts[classify(r, friction)["coarse"]] += 1

    # P/R/F1
    prf_exact = []     # (p, r, f) quando ha gold set
    proxy_recalls = []
    for r in results:
        qid = r.get("question_id")
        gold_q = gold_questions.get(qid)
        if qid in gold_sets:
            pred = normalize_rows(r.get("execution", {}).get("results", []))
            p, rc, f = prf(gold_sets[qid], pred)
            prf_exact.append((p, rc, f))
        else:
            pr = _expected_contains_proxy(r, gold_q)
            if pr is not None:
                proxy_recalls.append(pr)

    def _avg(xs):
        return sum(xs) / len(xs) if xs else None

    out = {
        "total": total,
        "executable_rate": executable / total,
        "empty_undue": empty_undue,
        "empty_undue_rate": empty_undue / total,
        "error_syntactic": coarse_counts["sintatico"],
        "error_schema": coarse_counts["esquema"],
        "error_semantic": coarse_counts["semantico"],
        "error_syntactic_rate": coarse_counts["sintatico"] / total,
        "error_schema_rate": coarse_counts["esquema"] / total,
        "error_semantic_rate": coarse_counts["semantico"] / total,
    }
    if prf_exact:
        out["prf_source"] = "gold_sets"
        out["prf_n"] = len(prf_exact)
        out["macro_precision"] = _avg([x[0] for x in prf_exact])
        out["macro_recall"] = _avg([x[1] for x in prf_exact])
        out["macro_f1"] = _avg([x[2] for x in prf_exact])
    else:
        out["prf_source"] = "expected_contains_proxy"
        out["prf_n"] = len(proxy_recalls)
        out["macro_precision"] = None
        out["macro_recall"] = _avg(proxy_recalls)
        out["macro_f1"] = None
    return out


def to_latex(rows):
    """rows: list[(model, metrics)]. Ignora modelos sem metricas (results vazio)."""
    body = []
    for model, m in rows:
        if not m or "executable_rate" not in m:
            continue
        p = m.get("macro_precision")
        rc = m.get("macro_recall")
        f1 = m.get("macro_f1")
        ps = f"{p:.1%}" if p is not None else "--"
        rs = f"{rc:.1%}" if rc is not None else "--"
        fs = f"{f1:.1%}" if f1 is not None else "--"
        body.append(
            f"    {model:<28} & {m['executable_rate']:.1%} & {m['empty_undue_rate']:.1%} & "
            f"{ps} & {rs} & {fs} \\\\"
        )
    return f"""\\begin{{table}}[H]
\\centering
\\caption{{M\\'etricas estendidas: execut\\'avel, vazia indevida e P/R/F1 dos resultados.}}
\\label{{tab:metricas_estendidas}}
\\small
\\begin{{tabular}}{{lccccc}}
\\toprule
\\textbf{{Modelo}} & \\textbf{{Exec.}} & \\textbf{{Vazia ind.}} & \\textbf{{Prec.}} & \\textbf{{Rec.}} & \\textbf{{F1}} \\\\
\\midrule
{chr(10).join(body)}
\\bottomrule
\\end{{tabular}}
\\end{{table}}"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Metricas estendidas BioSPARQL-NL (#3)")
    parser.add_argument("--scenario", default="scenario_a_with_validation")
    parser.add_argument("--model", default=None, help="caminho de um eval_*.json (padrao: todos)")
    parser.add_argument("--eval-dir", default="output")
    args = parser.parse_args()

    gold_questions = load_gold_questions()
    gold_sets = load_gold_sets()
    friction = load_friction()

    if args.model:
        eval_files = [args.model]
    else:
        eval_files = sorted(
            os.path.join(args.eval_dir, f)
            for f in os.listdir(args.eval_dir)
            if f.startswith("eval_") and f.endswith(".json")
        )
    if not eval_files:
        print("[FAIL] nenhum eval_*.json encontrado")
        return

    summary = {}
    rows = []
    for path in eval_files:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        model = data.get("model", os.path.basename(path))
        results = data.get(args.scenario, {}).get("results", [])
        m = compute(results, gold_questions, gold_sets, friction)
        # chave por arquivo evita colisao quando 2 evals tem o mesmo nome de modelo
        summary[os.path.basename(path)] = {"model": model, **m}
        rows.append((model, m))

    os.makedirs("output/tables", exist_ok=True)
    with open("output/metrics_extended.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    with open("output/tables/metrics_extended.tex", "w", encoding="utf-8") as f:
        f.write(to_latex(rows))

    src_note = "gold_sets" if gold_sets else "expected_contains (proxy)"
    print(f"[OK] fonte P/R/F1: {src_note}")
    print(f"{'Modelo':<30}{'Exec':>8}{'VaziaInd':>10}{'Prec':>8}{'Rec':>8}{'F1':>8}")
    for model, m in rows:
        if not m or "executable_rate" not in m:
            print(f"{model:<30}{'(sem resultados)':>26}")
            continue
        def fmt(x):
            return f"{x:.1%}" if isinstance(x, float) else "--"
        print(f"{model:<30}{m['executable_rate']:>8.1%}{m['empty_undue_rate']:>10.1%}"
              f"{fmt(m['macro_precision']):>8}{fmt(m['macro_recall']):>8}{fmt(m['macro_f1']):>8}")
    print("[OK] output/metrics_extended.json")
    print("[OK] output/tables/metrics_extended.tex")


if __name__ == "__main__":
    main()
