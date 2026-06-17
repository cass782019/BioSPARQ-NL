#!/usr/bin/env python3
"""run_t2_eval.py -- avaliacao end-to-end da camada semantica T2.

Mede QUANTAS das 9 falhas irredutiveis (que falham mesmo sob o Claude Sonnet,
catalogadas em data/friction_audit.json) sao recuperadas quando a consulta passa
a usar a clausura materializada urn:inferred (Componente B / F006) sobre a
ontologia de pontes owl:sameAs (Componente A / F005).

Metodo LLM-independente: isola a contribuicao da camada de dados T2 controlando
pelo LLM. Para cada questao roda dois variantes da MESMA consulta SPARQL do
Claude (campo sparql_claude do friction_audit):

  baseline : a consulta original contra os grafos crus (urn:doid/hpo/hpoa).
             Por definicao retorna < expected_min_results (e por isso irredutivel).
  t2       : a consulta apos a transformacao "graph-redirect" -- as referencias
             a <urn:doid> e <urn:hpo> sao trocadas por <urn:inferred> (o grafo
             merge+reasoned que contem doid+hpo+bridge e suas inferencias),
             mantendo <urn:hpoa> intacto. owl:sameAs e rdfs:subClassOf passam a
             estar materializados e diretamente consultaveis.

Uma questao e considerada RECUPERADA se t2 atinge expected_min_results e baseline
nao. O resultado por graph-redirect e um LIMITE INFERIOR da recuperacao por T2:
questoes que tambem exigem reescrita estrutural da consulta (componentes C/D, em
curso) podem ser cobertas por um override curado em data/t2_eval_queries.json.

Override: data/t2_eval_queries.json (opcional) mapeia question_id -> SPARQL T2
curado, tendo precedencia sobre o graph-redirect automatico. Formato:
  { "Q16": { "sparql": "...", "verified": false, "strategy": "..." }, ... }

Pre-requisitos para rodar: Fuseki em http://localhost:3030/biomedical com os
grafos urn:doid, urn:hpo, urn:hpoa E urn:inferred carregados. Ver CLAUDE.md
secao "Comandos rapidos T2" (materialize_elk.sh -> load_inferred_to_fuseki.sh).

Uso:
  PYTHONPATH=. .venv/Scripts/python.exe scripts/run_t2_eval.py
  ... --fuseki-url http://localhost:3030/biomedical
  ... --skip-preflight        # nao checa urn:inferred antes
  ... --out output/t2_recovery_report

Escreve: output/t2_recovery_report.json e .md

Encoding ASCII puro (R-ENC-1 / ADR-0013): prints usam [OK]/[FAIL], nunca emojis.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
FRICTION_PATH = REPO_ROOT / "data" / "friction_audit.json"
OVERRIDE_PATH = REPO_ROOT / "data" / "t2_eval_queries.json"
DEFAULT_FUSEKI = "http://localhost:3030/biomedical"

# Componentes T2 considerados enderecaveis pela camada semantica (vs fora_escopo).
ADDRESSABLE = {"A", "B", "A+B"}

# O friction_audit registra as SPARQL do Claude com o prefixo hpoa errado
# (http://example.org/hpoa/), mas os dados carregados (gate1 + hpoa_to_rdf.py)
# usam o namespace canonico abaixo. Normalizamos em AMBOS os variantes (baseline
# e t2) para que a comparacao isole o efeito da camada T2 (graph-redirect), e nao
# o bug de prefixo. A normalizacao e registrada em cada resultado.
STALE_HPOA_NS = "http://example.org/hpoa/"
CANONICAL_HPOA_NS = "https://github.com/cass78/biosparql-nl/ns/hpoa#"


def normalize_hpoa(sparql: str) -> tuple[str, bool]:
    """Troca o prefixo hpoa obsoleto pelo canonico. Retorna (sparql, mudou)."""
    if STALE_HPOA_NS in sparql:
        return sparql.replace(STALE_HPOA_NS, CANONICAL_HPOA_NS), True
    return sparql, False


def log(msg: str) -> None:
    print(f"[+] {msg}", flush=True)


def err(msg: str) -> None:
    print(f"[FAIL] {msg}", file=sys.stderr, flush=True)


def graph_redirect(sparql: str) -> str:
    """Troca <urn:doid> e <urn:hpo> por <urn:inferred> (T2 graph-redirect).

    Mantem <urn:hpoa> intacto (anotacoes nao entram na clausura ELK).
    Deterministico e reproduzivel; documentado no cabecalho do modulo.
    """
    out = re.sub(r"<urn:doid>", "<urn:inferred>", sparql)
    out = re.sub(r"<urn:hpo>", "<urn:inferred>", out)
    return out


def run_query(fuseki_url: str, sparql: str, timeout: int = 90) -> tuple[int, str]:
    """Executa SPARQL e retorna (n_resultados, erro_ou_vazio).

    n_resultados = -1 em caso de erro (sintaxe, timeout, conexao).
    """
    try:
        resp = requests.post(
            f"{fuseki_url}/sparql",
            data={"query": sparql},
            headers={"Accept": "application/sparql-results+json"},
            timeout=timeout,
        )
        if resp.status_code != 200:
            return -1, f"HTTP {resp.status_code}: {resp.text[:160]}"
        bindings = resp.json().get("results", {}).get("bindings", [])
        return len(bindings), ""
    except requests.exceptions.RequestException as e:
        return -1, str(e)
    except (ValueError, KeyError) as e:
        return -1, f"resposta malformada: {e}"


def preflight(fuseki_url: str) -> bool:
    """Confirma que urn:inferred esta carregado (COUNT > 0)."""
    q = "SELECT (COUNT(*) AS ?n) WHERE { GRAPH <urn:inferred> { ?s ?p ?o } }"
    try:
        resp = requests.post(
            f"{fuseki_url}/sparql",
            data={"query": q},
            headers={"Accept": "application/sparql-results+json"},
            timeout=30,
        )
        n = int(resp.json()["results"]["bindings"][0]["n"]["value"])
        if n <= 0:
            err("urn:inferred vazio. Rode load_inferred_to_fuseki.sh primeiro.")
            return False
        log(f"preflight OK: urn:inferred tem {n} triplas")
        return True
    except Exception as e:
        err(f"preflight falhou (Fuseki acessivel em {fuseki_url}?): {e}")
        return False


def load_overrides() -> dict:
    if not OVERRIDE_PATH.exists():
        return {}
    try:
        data = json.loads(OVERRIDE_PATH.read_text(encoding="utf-8"))
        n = sum(1 for k in data if not k.startswith("_"))
        log(f"overrides curados: {n} questao(oes) em {OVERRIDE_PATH.name}")
        return data
    except (ValueError, OSError) as e:
        err(f"override ilegivel ({OVERRIDE_PATH}): {e}; ignorando")
        return {}


def main() -> int:
    ap = argparse.ArgumentParser(description="Avaliacao end-to-end da camada T2")
    ap.add_argument("--fuseki-url", default=DEFAULT_FUSEKI)
    ap.add_argument("--skip-preflight", action="store_true",
                    help="Nao checa urn:inferred antes de rodar")
    ap.add_argument("--out", default=str(REPO_ROOT / "output" / "t2_recovery_report"),
                    help="Prefixo de saida (gera .json e .md)")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args()

    if not FRICTION_PATH.exists():
        err(f"{FRICTION_PATH} ausente.")
        return 1
    audit = json.loads(FRICTION_PATH.read_text(encoding="utf-8"))
    questions = audit.get("questions", [])
    if not questions:
        err("friction_audit.json sem questoes.")
        return 1
    log(f"{len(questions)} questoes irredutiveis carregadas de {FRICTION_PATH.name}")

    if not args.skip_preflight and not preflight(args.fuseki_url):
        err("Abortado. Use --skip-preflight para forcar (nao recomendado).")
        return 2

    overrides = load_overrides()
    results = []
    for q in questions:
        qid = q["question_id"]
        comp = q.get("t2_component", "?")
        expected = int(q.get("expected_min_results", 1))
        raw_sparql = q.get("sparql_claude", "")
        baseline_sparql, hpoa_norm = normalize_hpoa(raw_sparql)

        ov = overrides.get(qid)
        if ov and ov.get("sparql"):
            t2_sparql, _ = normalize_hpoa(ov["sparql"])
            t2_source = "override"
            t2_verified = bool(ov.get("verified", False))
        else:
            t2_sparql = graph_redirect(baseline_sparql)
            t2_source = "graph-redirect"
            t2_verified = False

        b_n, b_err = run_query(args.fuseki_url, baseline_sparql, args.timeout)
        t_n, t_err = run_query(args.fuseki_url, t2_sparql, args.timeout)

        baseline_meets = b_n >= expected
        t2_meets = t_n >= expected
        recovered = t2_meets and not baseline_meets
        addressable = comp in ADDRESSABLE

        # Classifica o desfecho separando casos nao-avaliaveis (query truncada na
        # fonte, timeout, erro HTTP) de falhas/recuperacoes reais.
        if b_err or t_err:
            outcome = "nao_avaliavel"
        elif baseline_meets:
            outcome = "ja_ok_no_baseline"
        elif t2_meets:
            outcome = "recuperada"
        else:
            outcome = "nao_recuperada"

        results.append({
            "question_id": qid,
            "difficulty": q.get("difficulty"),
            "category": q.get("category"),
            "t2_component": comp,
            "addressable": addressable,
            "expected_min_results": expected,
            "baseline_count": b_n,
            "baseline_meets": baseline_meets,
            "baseline_error": b_err,
            "t2_count": t_n,
            "t2_meets": t2_meets,
            "t2_error": t_err,
            "t2_source": t2_source,
            "t2_verified": t2_verified,
            "hpoa_prefix_normalized": hpoa_norm,
            "recovered": recovered,
            "outcome": outcome,
        })
        log(f"  {qid} [{comp:>10}] base={b_n} t2={t_n} (exp>={expected}) -> {outcome}")

    addr = [r for r in results if r["addressable"]]
    oos = [r for r in results if not r["addressable"]]

    def ids(rs, oc):
        return [r["question_id"] for r in rs if r["outcome"] == oc]

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "fuseki_url": args.fuseki_url,
        "total_irreducible": len(results),
        "hpoa_prefix_normalized": True,
        "addressable_total": len(addr),
        "addressable_recovered": len(ids(addr, "recuperada")),
        "addressable_recovered_ids": ids(addr, "recuperada"),
        "addressable_already_ok_ids": ids(addr, "ja_ok_no_baseline"),
        "addressable_not_recovered_ids": ids(addr, "nao_recuperada"),
        "addressable_not_evaluable_ids": ids(addr, "nao_avaliavel"),
        "out_of_scope_total": len(oos),
        "out_of_scope_recovered_ids": ids(oos, "recuperada"),
        "out_of_scope_already_ok_ids": ids(oos, "ja_ok_no_baseline"),
        "out_of_scope_not_evaluable_ids": ids(oos, "nao_avaliavel"),
        "projection_in_paper": "auditoria projetava 6/9 enderecaveis (A/A+B/B)",
        "strategy_note": ("graph-redirect e LIMITE INFERIOR. 'nao_avaliavel' = "
                          "SPARQL truncada na fonte (friction_audit) ou timeout, "
                          "nao falha de T2. 'ja_ok_no_baseline' = retorna sem T2 "
                          "(apos normalizar prefixo hpoa). Recuperacao real exige "
                          "SPARQL curado em data/t2_eval_queries.json (comp. C/D)."),
    }

    out_prefix = Path(args.out)
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    json_path = out_prefix.with_suffix(".json")
    json_path.write_text(
        json.dumps({"summary": summary, "results": results}, indent=2, ensure_ascii=True),
        encoding="utf-8",
    )
    log(f"[OK] JSON: {json_path}")

    md = _render_md(summary, results)
    md_path = out_prefix.with_suffix(".md")
    md_path.write_text(md, encoding="utf-8")
    log(f"[OK] MD:   {md_path}")

    print()
    log(f"RESULTADO: {len(summary['addressable_recovered_ids'])}/{len(addr)} "
        f"enderecaveis recuperadas por T2 | "
        f"ja-ok-baseline: {len(summary['addressable_already_ok_ids'])} | "
        f"nao-recuperadas: {len(summary['addressable_not_recovered_ids'])} | "
        f"nao-avaliaveis: {len(summary['addressable_not_evaluable_ids'])} "
        f"(projecao no paper: 6/{len(results)})")
    return 0


def _render_md(summary: dict, results: list) -> str:
    lines = [
        "# BioSPARQL-NL: Recuperacao das falhas irredutiveis via camada T2",
        "",
        f"Gerado em: {summary['generated_at']}",
        f"Fuseki: {summary['fuseki_url']}",
        "",
        "## Resumo",
        "",
        f"- Falhas irredutiveis avaliadas: **{summary['total_irreducible']}** "
        f"(prefixo hpoa normalizado em ambos os variantes)",
        f"- Enderecaveis por T2 (A/A+B/B): **{summary['addressable_total']}**",
        f"  - recuperadas por T2: **{len(summary['addressable_recovered_ids'])}** "
        f"({', '.join(summary['addressable_recovered_ids']) or '--'})",
        f"  - ja-ok no baseline (sem T2): {len(summary['addressable_already_ok_ids'])} "
        f"({', '.join(summary['addressable_already_ok_ids']) or '--'})",
        f"  - nao recuperadas: {len(summary['addressable_not_recovered_ids'])} "
        f"({', '.join(summary['addressable_not_recovered_ids']) or '--'})",
        f"  - nao avaliaveis (truncada/timeout): "
        f"{len(summary['addressable_not_evaluable_ids'])} "
        f"({', '.join(summary['addressable_not_evaluable_ids']) or '--'})",
        f"- Projecao no paper: {summary['projection_in_paper']}",
        "",
        f"> {summary['strategy_note']}",
        "",
        "## Por questao",
        "",
        "| ID | Comp. | Enderec. | Exp>= | Baseline | T2 | Desfecho | Fonte T2 |",
        "|----|-------|----------|-------|----------|----|----------|----------|",
    ]
    for r in results:
        b = r["baseline_count"] if r["baseline_count"] >= 0 else "ERR"
        t = r["t2_count"] if r["t2_count"] >= 0 else "ERR"
        addr = "sim" if r["addressable"] else "fora"
        lines.append(
            f"| {r['question_id']} | {r['t2_component']} | {addr} | "
            f"{r['expected_min_results']} | {b} | {t} | {r['outcome']} | {r['t2_source']} |"
        )
    errs = [r for r in results if r["baseline_error"] or r["t2_error"]]
    if errs:
        lines += ["", "## Erros de consulta", ""]
        for r in errs:
            if r["baseline_error"]:
                lines.append(f"- {r['question_id']} baseline: {r['baseline_error']}")
            if r["t2_error"]:
                lines.append(f"- {r['question_id']} t2: {r['t2_error']}")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
