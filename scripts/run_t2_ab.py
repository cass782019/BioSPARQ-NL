#!/usr/bin/env python3
"""run_t2_ab.py -- avaliacao A/B controlada da camada T2 (live, via Claude CLI).

Roda o pipeline sobre o gold standard em duas configuracoes que diferem APENAS
no flag enable_t2 (t2_off e byte-identico ao pipeline atual; t2_on liga
urn:inferred no prompt/validator + o hint do verbalizer no loop semantico).
Mede o delta de correcao atribuivel exclusivamente a camada T2.

Backend: claude_cli (ClaudeCLIBackend, OAuth, sem API key) -- upper bound.
Pre-req: Fuseki em localhost:3030/biomedical com urn:doid/hpo/hpoa E urn:inferred
carregados (bash scripts/serve_and_load.sh).

Uso:
  PYTHONPATH=. .venv/Scripts/python.exe scripts/run_t2_ab.py
  ... --max-questions 10        # subconjunto (reporta N)
  ... --ids Q05 Q14 Q20         # questoes especificas
  ... --model claude-sonnet-4-5 --backend claude_cli

Escreve: output/t2ab_off.json, output/t2ab_on.json, output/t2_ab_recovery.json/.md
Encoding ASCII puro (R-ENC-1).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

os.environ["HF_HUB_DISABLE_XET"] = "1"
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

REPO_ROOT = Path(__file__).resolve().parents[1]
GOLD = REPO_ROOT / "data" / "gold_standard" / "questions.json"


def _evalo(pipeline, questions, use_validation):
    from src.evaluation.run_evaluation import evaluate
    return evaluate(pipeline, questions, use_validation=use_validation)


def _load(path: Path) -> dict:
    if path.exists():
        try:
            return index_by_id(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            return {}
    return {}


def index_by_id(results) -> dict:
    out = {}
    items = results.values() if isinstance(results, dict) else results
    for r in items:
        out[r.get("question_id") or r.get("question")] = r
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="A/B controlado T2 (t2_off vs t2_on)")
    ap.add_argument("--model", default="claude-sonnet-4-5")
    ap.add_argument("--backend", default="claude_cli")
    ap.add_argument("--max-questions", type=int, default=None)
    ap.add_argument("--ids", nargs="*", default=None)
    ap.add_argument("--llm-timeout", type=float, default=300.0)
    ap.add_argument("--output-suffix", default="",
                    help="Sufixo nos arquivos de saida (ex.: _r1) para repeticoes N "
                         "do mesmo config -- variancia estocastica do LLM (claude_cli "
                         "nao aceita temperature; repetir capta o ruido run-a-run).")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    questions = json.loads(GOLD.read_text(encoding="utf-8"))
    if args.ids:
        wanted = set(args.ids)
        questions = [q for q in questions if q.get("id") in wanted]
    if args.max_questions:
        questions = questions[: args.max_questions]
    print(f"[+] A/B sobre {len(questions)} questoes | backend={args.backend} model={args.model}")

    base_config = {
        "endpoint": "http://localhost:3030/biomedical/sparql",
        "lm_studio_url": "http://localhost:1234/v1",
        "llm_model": args.model,
        "backend": args.backend,
        "max_retries": 2,
        "top_k_examples": 3,
        "llm_timeout": args.llm_timeout,
        "fuseki_timeout": 30,
    }

    sfx = args.output_suffix
    off_path = REPO_ROOT / "output" / f"t2ab_off{sfx}.json"
    on_path = REPO_ROOT / "output" / f"t2ab_on{sfx}.json"
    off_i = _load(off_path)   # resume: questoes ja feitas sao puladas
    on_i = _load(on_path)
    pending = [q for q in questions if not (q.get("id") in off_i and q.get("id") in on_i)]
    print(f"[+] {len(off_i)} OFF + {len(on_i)} ON ja em disco; {len(pending)} pendentes")

    if pending:
        from src.pipeline.nl_to_sparql import BioSPARQLPipeline
        off_pipe = BioSPARQLPipeline({**base_config, "enable_t2": False})
        on_pipe = BioSPARQLPipeline({**base_config, "enable_t2": True})

        def _lean(r):
            # Descarta os bindings da execucao (podem ser milhares de linhas) --
            # o A/B so usa count/meets_expected. Evita MemoryError no _save().
            # Guarda r E ex: ambos isinstance-checados (None-safe ponta a ponta);
            # quando execution e None/vazio nao ha 'results' a remover.
            if isinstance(r, dict):
                ex = r.get("execution")
                if isinstance(ex, dict):
                    ex.pop("results", None)
            return r

        def _save():
            # Aplica _lean a TODOS os registros (inclusive os ja carregados via
            # _load num resume), senao bindings antigos voltam a serializar e o
            # MemoryError persiste em runs retomados.
            for r in list(off_i.values()) + list(on_i.values()):
                _lean(r)
            off_path.write_text(json.dumps(list(off_i.values()), indent=2, default=str,
                                           ensure_ascii=True), encoding="utf-8")
            on_path.write_text(json.dumps(list(on_i.values()), indent=2, default=str,
                                          ensure_ascii=True), encoding="utf-8")

        for q in pending:
            qid = q.get("id")
            if qid not in off_i:
                off_i[qid] = _lean(_evalo(off_pipe, [q], use_validation=True)[0])
                _save()  # incremental: sobrevive a kill por timeout do tool
            if qid not in on_i:
                on_i[qid] = _lean(_evalo(on_pipe, [q], use_validation=True)[0])
                _save()

    # Diff honesto: so questoes concluidas em AMBOS os passes
    done = [qid for qid in sorted(off_i) if qid in on_i]
    recovered, regressed, per_q = [], [], []
    for qid in done:
        o, n = off_i[qid], on_i[qid]
        o_ok = bool(o.get("meets_expected"))
        n_ok = bool(n.get("meets_expected"))
        if n_ok and not o_ok:
            recovered.append(qid)
        if o_ok and not n_ok:
            regressed.append(qid)
        per_q.append({
            "question_id": qid,
            "difficulty": o.get("difficulty"),
            "off_count": o.get("execution", {}).get("count"),
            "on_count": n.get("execution", {}).get("count"),
            "off_meets": o_ok, "on_meets": n_ok,
            "off_attempts": o.get("attempts"), "on_attempts": n.get("attempts"),
        })

    n_done = len(done)
    off_correct = sum(1 for qid in done if off_i[qid].get("meets_expected"))
    on_correct = sum(1 for qid in done if on_i[qid].get("meets_expected"))
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "backend": args.backend, "model": args.model,
        "n_questions": n_done,
        "off_correct": off_correct, "on_correct": on_correct,
        "off_rate": round(off_correct / n_done, 4) if n_done else 0,
        "on_rate": round(on_correct / n_done, 4) if n_done else 0,
        "delta_pp": round((on_correct - off_correct) / n_done * 100, 1) if n_done else 0,
        "recovered_ids": recovered,
        "regressed_ids": regressed,
        "note": ("t2_off byte-identico ao pipeline atual; delta atribuivel so a T2. "
                 "Claude CLI e nao-deterministico; acompanhar com run_t2_eval.py (LLM-independente)."),
    }
    (REPO_ROOT / "output" / f"t2_ab_recovery{sfx}.json").write_text(
        json.dumps({"summary": summary, "per_question": per_q}, indent=2, ensure_ascii=True),
        encoding="utf-8")

    md = [
        "# A/B controlado da camada T2 (live, Claude CLI)", "",
        f"Gerado: {summary['generated_at']} | N={n_done} | backend={args.backend}", "",
        f"- T2 OFF: **{off_correct}/{n_done}** ({summary['off_rate']:.1%})",
        f"- T2 ON:  **{on_correct}/{n_done}** ({summary['on_rate']:.1%})",
        f"- Delta: **{summary['delta_pp']:+.1f}pp**",
        f"- Recuperadas (off falha -> on passa): {', '.join(recovered) or '--'}",
        f"- Regredidas (off passa -> on falha): {', '.join(regressed) or '--'}", "",
        f"> {summary['note']}", "",
        "| ID | Dif | off_n | on_n | off | on | off_tent | on_tent |",
        "|----|-----|-------|------|-----|----|----------|---------|",
    ]
    for p in per_q:
        md.append(f"| {p['question_id']} | {p['difficulty']} | {p['off_count']} | "
                  f"{p['on_count']} | {p['off_meets']} | {p['on_meets']} | "
                  f"{p['off_attempts']} | {p['on_attempts']} |")
    (REPO_ROOT / "output" / f"t2_ab_recovery{sfx}.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"\n[OK] T2 OFF {off_correct}/{n_done} | T2 ON {on_correct}/{n_done} "
          f"| delta {summary['delta_pp']:+.1f}pp | recuperadas={recovered} regredidas={regressed}")
    print("[OK] output/t2_ab_recovery.json /.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
