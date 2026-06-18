"""Captura do ambiente de execucao (sugestao #5: controle explicito de ambiente).

Registra hardware/SO/versoes para anexar a cada rodada de avaliacao, separando
"resultado cientifico" de "limitacao de infraestrutura" (thermal throttling, GPU, etc.).
Rode ANTES e DEPOIS de uma corrida longa para flagrar degradacao termica.

Uso:
  PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.env_capture --label antes
  PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.env_capture --label depois
Saida: output/run_environment.jsonl (uma linha por captura).
"""
import argparse
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone


def _nvidia_smi():
    """Retorna lista de GPUs com nome/mem/temp/throttle, ou [] se nvidia-smi ausente."""
    query = "name,memory.total,memory.used,temperature.gpu,clocks_throttle_reasons.active"
    try:
        out = subprocess.run(
            ["nvidia-smi", f"--query-gpu={query}", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10,
        )
        if out.returncode != 0:
            return []
        gpus = []
        for line in out.stdout.strip().splitlines():
            cols = [c.strip() for c in line.split(",")]
            keys = ["name", "memory_total", "memory_used", "temperature_c", "throttle_reasons"]
            gpus.append(dict(zip(keys, cols)))
        return gpus
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []


def _ram_gb():
    try:
        import psutil
        return round(psutil.virtual_memory().total / 1e9, 1)
    except Exception:
        return None


def capture(label):
    return {
        "label": label,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "os": platform.platform(),
        "python": platform.python_version(),
        "processor": platform.processor(),
        "cpu_count": os.cpu_count(),
        "ram_gb": _ram_gb(),
        "gpus": _nvidia_smi(),
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Captura ambiente de execucao (#5)")
    parser.add_argument("--label", default="run", help="rotulo (ex: antes, depois, modelo X)")
    parser.add_argument("--out", default="output/run_environment.jsonl")
    args = parser.parse_args()

    rec = capture(args.label)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"[OK] ambiente capturado ({args.label}) -> {args.out}")
    print(f"  OS: {rec['os']}")
    print(f"  CPU: {rec['processor']} ({rec['cpu_count']} threads), RAM: {rec['ram_gb']} GB")
    if rec["gpus"]:
        for g in rec["gpus"]:
            print(f"  GPU: {g.get('name')} mem={g.get('memory_used')}/{g.get('memory_total')} "
                  f"temp={g.get('temperature_c')} throttle={g.get('throttle_reasons')}")
    else:
        print("  GPU: nvidia-smi indisponivel")


if __name__ == "__main__":
    main()
