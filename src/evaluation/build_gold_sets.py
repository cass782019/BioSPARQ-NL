"""Constroi os conjuntos-resposta GOLD para P/R/F1 exato (sugestao #3, Onda 3).

Executa a consulta de referencia (`sparql`) de cada questao do gold standard contra o Fuseki
e salva os resultados em output/gold_sets.json. Depois, src.evaluation.metrics_extended usa
esse arquivo para calcular precision/recall/F1 reais (em vez do proxy expected_contains).

>>> PRECISA do Fuseki rodando com os grafos urn:doid / urn:hpo / urn:hpoa carregados. <<<
    (ver CLAUDE.md, secao "Servicos Necessarios"). Roda em segundos.

Uso:
  PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.build_gold_sets
  PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.build_gold_sets --endpoint http://localhost:3030/biomedical/sparql
"""
import argparse
import json
import os
import sys

import requests


def run_query(endpoint, sparql, timeout):
    """Executa SPARQL e retorna lista de linhas, cada linha = lista ordenada de valores (str)."""
    resp = requests.post(
        endpoint,
        data={"query": sparql},
        headers={"Accept": "application/sparql-results+json"},
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()
    bindings = data.get("results", {}).get("bindings", [])
    rows = []
    for b in bindings:
        # mesma normalizacao de metrics_extended.normalize_rows: valores, sem nomes de variaveis
        vals = sorted(str(cell.get("value", "")) for cell in b.values())
        rows.append(vals)
    return rows


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Gera output/gold_sets.json (P/R/F1 exato)")
    parser.add_argument("--endpoint", default="http://localhost:3030/biomedical/sparql")
    parser.add_argument("--gold", default="data/gold_standard/questions.json")
    parser.add_argument("--out", default="output/gold_sets.json")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()

    with open(args.gold, encoding="utf-8") as f:
        questions = json.load(f)

    out = {}
    ok = 0
    errors = 0
    for q in questions:
        qid = q["id"]
        sparql = q.get("sparql")
        if not sparql:
            continue
        try:
            rows = run_query(args.endpoint, sparql, args.timeout)
            out[qid] = {"count": len(rows), "rows": rows}
            ok += 1
            print(f"  {qid}: {len(rows)} linhas")
        except Exception as e:
            out[qid] = {"count": 0, "rows": [], "error": str(e)[:200]}
            errors += 1
            print(f"  {qid}: [FAIL] {str(e)[:80]}")

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"\n[OK] {ok} queries gold executadas, {errors} erros -> {args.out}")
    if errors:
        print("[AVISO] verifique se o Fuseki esta no ar e os grafos carregados (ver CLAUDE.md).")


if __name__ == "__main__":
    main()
