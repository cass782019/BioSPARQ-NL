#!/usr/bin/env python3
"""aggregate_t2_ab.py -- agrega N repeticoes do A/B T2 (media +/- desvio).

O A/B com Claude CLI e nao-deterministico (sem controle de temperature/seed); uma
unica corrida confunde sinal com ruido. Este script le N relatorios
output/t2_ab_recovery<sufixo>.json (gerados por run_t2_ab.py --output-suffix _r1,
_r2, ...) e reporta o delta de correcao medio +/- desvio e a estabilidade por
questao (com que frequencia cada questao passa em ON), separando efeito de ruido.

Uso:
    # 1) rodar N repeticoes (cada uma e uma corrida completa do mesmo config):
    #    for i in 1 2 3; do python scripts/run_t2_ab.py --output-suffix _r$i; done
    # 2) agregar:
    PYTHONPATH=. .venv/Scripts/python.exe scripts/aggregate_t2_ab.py --glob "t2_ab_recovery_r*.json"

Escreve: output/t2_ab_aggregate.json/.md
Encoding ASCII puro (R-ENC-1).
"""
from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "output"


def _mean_sd(xs):
    if not xs:
        return 0.0, 0.0
    m = statistics.mean(xs)
    sd = statistics.pstdev(xs) if len(xs) > 1 else 0.0
    return round(m, 2), round(sd, 2)


def main() -> int:
    ap = argparse.ArgumentParser(description="Agrega repeticoes do A/B T2")
    ap.add_argument("--glob", default="t2_ab_recovery_r*.json",
                    help="padrao dos relatorios em output/ (default: t2_ab_recovery_r*.json)")
    args = ap.parse_args()

    paths = sorted(OUT_DIR.glob(args.glob))
    if len(paths) < 2:
        print(f"[FAIL] precisa de >=2 relatorios casando 'output/{args.glob}'; "
              f"achei {len(paths)}. Rode run_t2_ab.py --output-suffix _r1 _r2 ...")
        return 1

    deltas, off_rates, on_rates = [], [], []
    on_pass = defaultdict(int)   # qid -> quantas vezes passou em ON
    off_pass = defaultdict(int)
    n_reps = len(paths)
    for p in paths:
        d = json.loads(p.read_text(encoding="utf-8"))
        s = d["summary"]
        deltas.append(s["delta_pp"])
        off_rates.append(s["off_rate"] * 100)
        on_rates.append(s["on_rate"] * 100)
        for r in d["per_question"]:
            if r["on_meets"]:
                on_pass[r["question_id"]] += 1
            if r["off_meets"]:
                off_pass[r["question_id"]] += 1

    dm, dsd = _mean_sd(deltas)
    offm, offsd = _mean_sd(off_rates)
    onm, onsd = _mean_sd(on_rates)
    # Questoes instaveis: passam em alguns reps e falham noutros (ruido)
    all_qids = sorted(set(on_pass) | set(off_pass))
    unstable_on = [q for q in all_qids if 0 < on_pass[q] < n_reps]

    summary = {
        "n_repeats": n_reps,
        "reports": [p.name for p in paths],
        "off_rate_mean_pct": offm, "off_rate_sd": offsd,
        "on_rate_mean_pct": onm, "on_rate_sd": onsd,
        "delta_pp_mean": dm, "delta_pp_sd": dsd,
        "delta_pp_per_repeat": deltas,
        "unstable_on_ids": unstable_on,
        "verdict": ("delta dentro do ruido (|media| <= desvio): sem efeito T2 significativo"
                    if abs(dm) <= dsd or dsd == 0 and dm == 0
                    else "delta fora do ruido: efeito T2 possivelmente real"),
    }
    (OUT_DIR / "t2_ab_aggregate.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=True), encoding="utf-8")

    md = [
        "# A/B T2 agregado (N repeticoes)", "",
        f"Repeticoes: {n_reps} ({', '.join(summary['reports'])})", "",
        f"- T2 OFF: {offm:.1f}% (+/-{offsd:.1f})",
        f"- T2 ON:  {onm:.1f}% (+/-{onsd:.1f})",
        f"- **Delta: {dm:+.1f}pp (+/-{dsd:.1f})** por repeticao: {deltas}",
        f"- Questoes ON instaveis (ruido): {', '.join(summary['unstable_on_ids']) or '--'}",
        "", f"> {summary['verdict']}", "",
    ]
    (OUT_DIR / "t2_ab_aggregate.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"[OK] N={n_reps} | delta {dm:+.1f}pp +/-{dsd:.1f} | OFF {offm:.1f}% ON {onm:.1f}% "
          f"| instaveis: {unstable_on}")
    print(f"[OK] {summary['verdict']}")
    print("[OK] output/t2_ab_aggregate.json /.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
