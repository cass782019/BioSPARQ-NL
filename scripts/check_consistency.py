#!/usr/bin/env python3
"""check_consistency.py -- checagem DL real da bridge + ontologia (T2 F007, RF-13).

Usa o Componente C (src/t2/checker.SemanticChecker, HermiT via ROBOT) para
verificar, UMA vez, se a ontologia de pontes (data/bridge.ttl) e consistente com
DOID+HPO. Escreve um artefato citavel data/consistency_report.json.

Honestidade: a bridge liga URIs identifiers.org (mim:/omim:, orpha:/ordo:) via
owl:sameAs; essas URIs nao sao classes do DOID/HPO, entao a checagem tende a ser
trivialmente consistente -- o relatorio registra exatamente o que foi medido,
incluindo timeout/erro se o HermiT nao convergir no orcamento. Sem smoke, sem
numero inventado.

Uso:
    PYTHONPATH=. .venv/Scripts/python.exe scripts/check_consistency.py
    ... --inputs data/bridge.ttl data/doid.owl data/hp.owl
    ... --timeout 600

Encoding ASCII puro (R-ENC-1).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from src.t2.checker import SemanticChecker

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUTS = ["data/bridge.ttl", "data/doid.owl", "data/hp.owl"]
OUT_PATH = REPO_ROOT / "data" / "consistency_report.json"


def log(msg: str) -> None:
    print(f"[+] {msg}", flush=True)


def sha256_of(path: Path) -> str:
    if not path.exists():
        return ""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description="DL consistency check (HermiT) da bridge + ontologia")
    ap.add_argument("--inputs", nargs="+", default=DEFAULT_INPUTS,
                    help="abox + tbox (default: bridge.ttl doid.owl hp.owl)")
    ap.add_argument("--reasoner", default="HermiT")
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()

    inputs = [str((REPO_ROOT / p) if not Path(p).is_absolute() else Path(p)) for p in args.inputs]
    for p in inputs:
        if not Path(p).exists():
            print(f"[FAIL] input ausente: {p}", file=sys.stderr)
            return 1

    abox = inputs[0]
    tbox = inputs[1:] if len(inputs) > 1 else None
    log(f"abox={abox}")
    log(f"tbox={tbox}")
    log(f"reasoner={args.reasoner} timeout={args.timeout}s")

    checker = SemanticChecker(reasoner=args.reasoner, timeout=args.timeout)
    start = time.time()
    status = "ok"
    consistent = None
    explanation: list[str] = []
    error = ""
    try:
        consistent, explanation = checker.check(abox, tbox)
    except Exception as e:  # timeout, OOM, jar ausente -> reporta honesto, sem inventar
        status = "error"
        error = f"{type(e).__name__}: {e}"
        log(f"[FAIL] checagem nao concluida: {error}")
    elapsed = round(time.time() - start, 1)

    report = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "reasoner": args.reasoner,
        "status": status,
        "consistent": consistent,
        "explanation": explanation,
        "error": error,
        "elapsed_seconds": elapsed,
        "inputs": [
            {"path": str(Path(p).relative_to(REPO_ROOT)) if str(p).startswith(str(REPO_ROOT)) else p,
             "sha256": sha256_of(Path(p))}
            for p in inputs
        ],
    }
    OUT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=True), encoding="utf-8")
    if status == "ok":
        log(f"consistent={consistent} explanation_axioms={len(explanation)} ({elapsed}s)")
    log(f"[OK] relatorio -> {OUT_PATH}")
    return 0 if status == "ok" else 2


if __name__ == "__main__":
    sys.exit(main())
