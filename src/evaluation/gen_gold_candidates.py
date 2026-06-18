"""Andaime para expandir o gold standard 52 -> 100-150 (sugestao #2).

NAO substitui o anotador humano. Faz as duas partes automatizaveis do trabalho:

  --template N    Emite um esqueleto JSON com N stubs de questao, balanceados por
                  dificuldade (easy/medium/hard) e com a mesma estrutura do gold atual,
                  para o humano preencher (pergunta + SPARQL de referencia).

  --validate F    Valida um arquivo de candidatos F: executa o `sparql` de cada um no
                  Fuseki e marca executavel / nao-vazio / erro. Garante que cada nova
                  questao tem consulta de referencia que realmente roda. (precisa Fuseki)

A curadoria final (a pergunta faz sentido clinico? a SPARQL responde a pergunta?
a dificuldade esta correta?) continua sendo humana.

Uso:
  PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.gen_gold_candidates --template 50
  PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.gen_gold_candidates --validate data/gold_standard/candidates.json
"""
import argparse
import json
import os
import sys


PATTERN_POOL = [
    "BASIC_GRAPH_PATTERN", "GRAPH_JOIN", "COUNT", "PROPERTY_PATH",
    "UNION", "OPTIONAL", "AGGREGATION", "FILTER_REGEX",
]


def make_template(n, start_index):
    """Gera n stubs balanceados por dificuldade."""
    diffs = ["easy", "medium", "hard"]
    stubs = []
    for i in range(n):
        idx = start_index + i
        diff = diffs[i % 3]
        stubs.append({
            "id": f"Q{idx:02d}",
            "question_pt": "<PREENCHER: pergunta em portugues>",
            "question_en": "<FILL: question in English>",
            "sparql": "<PREENCHER: SPARQL de referencia validada (use scripts/ + Fuseki)>",
            "type": "<factoid|count|list|aggregation|complex_join|set_operation>",
            "difficulty": diff,
            "expected_min_results": 1,
            "expected_contains": [],
            "sparql_patterns": [],
            "annotator": "<iniciais do anotador>",
            "_pattern_hint": PATTERN_POOL[i % len(PATTERN_POOL)],
            "_status": "TODO",
        })
    return stubs


def validate(path, endpoint, timeout):
    import requests
    with open(path, encoding="utf-8") as f:
        cands = json.load(f)
    report = []
    for q in cands:
        sparql = q.get("sparql", "")
        entry = {"id": q.get("id"), "executable": False, "non_empty": False, "error": None}
        if not sparql or sparql.startswith("<PREENCHER"):
            entry["error"] = "sparql ausente/stub"
            report.append(entry)
            continue
        try:
            r = requests.post(endpoint, data={"query": sparql},
                              headers={"Accept": "application/sparql-results+json"},
                              timeout=timeout)
            r.raise_for_status()
            n = len(r.json().get("results", {}).get("bindings", []))
            entry["executable"] = True
            entry["non_empty"] = n > 0
            entry["count"] = n
        except Exception as e:
            entry["error"] = str(e)[:160]
        report.append(entry)
    return report


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Andaime gold standard 52->150 (#2)")
    parser.add_argument("--template", type=int, help="emite N stubs para anotacao humana")
    parser.add_argument("--start", type=int, default=53, help="indice inicial dos IDs")
    parser.add_argument("--validate", help="valida executabilidade de um arquivo de candidatos")
    parser.add_argument("--endpoint", default="http://localhost:3030/biomedical/sparql")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--out", default="data/gold_standard/candidates_template.json")
    args = parser.parse_args()

    if args.template:
        stubs = make_template(args.template, args.start)
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(stubs, f, indent=2, ensure_ascii=False)
        print(f"[OK] {args.template} stubs (IDs Q{args.start:02d}..Q{args.start+args.template-1:02d}) "
              f"-> {args.out}")
        print("     Proximo passo (humano): preencher question_*/sparql e validar com --validate.")
        return

    if args.validate:
        report = validate(args.validate, args.endpoint, args.timeout)
        ok = sum(1 for r in report if r["executable"] and r["non_empty"])
        print(f"[OK] {ok}/{len(report)} candidatos executaveis e nao-vazios")
        for r in report:
            flag = "OK " if (r["executable"] and r["non_empty"]) else "XX "
            print(f"  {flag}{r['id']}: exec={r['executable']} non_empty={r['non_empty']} "
                  f"{r.get('error') or ''}")
        return

    parser.print_help()


if __name__ == "__main__":
    main()
