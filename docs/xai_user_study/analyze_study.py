"""Analise do estudo de usuario da interface XAI (sugestao #11).

Le um responses.csv (layout em questionnaire.md) e reporta:
  - acuracia de deteccao de erro (sobre as tarefas com erro plantado)
  - medias Likert por dimensao (Clareza C1/C2, Confianca F1, Utilidade U1, Deteccao E1)
  - SUS score medio (0-100) a partir das linhas task=SUS (colunas sus1..sus10)

Roda OFFLINE, so stdlib. Uso:
  python docs/xai_user_study/analyze_study.py --csv docs/xai_user_study/responses.csv
"""
import argparse
import csv
import statistics
import sys


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _truthy(x):
    return str(x).strip().lower() in ("1", "true", "yes", "sim", "y")


def sus_score(row):
    """SUS classico: itens impares -> v-1; pares -> 5-v; soma * 2.5 (0-100)."""
    vals = []
    for i in range(1, 11):
        v = _num(row.get(f"sus{i}"))
        if v is None:
            return None
        vals.append(v - 1 if i % 2 == 1 else 5 - v)
    return sum(vals) * 2.5


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Analise estudo XAI (#11)")
    parser.add_argument("--csv", required=True)
    args = parser.parse_args()

    with open(args.csv, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    task_rows = [r for r in rows if str(r.get("task", "")).upper() != "SUS"]
    sus_rows = [r for r in rows if str(r.get("task", "")).upper() == "SUS"]

    # Deteccao de erro
    planted = [r for r in task_rows if _truthy(r.get("error_planted"))]
    detection = [_num(r.get("correct_detection")) for r in planted]
    detection = [d for d in detection if d is not None]
    det_acc = statistics.mean(detection) if detection else None

    # Likert por dimensao
    dims = {"C1": "Clareza (consulta/entidades)", "C2": "Clareza (resultados)",
            "F1": "Confianca (validacao)", "U1": "Utilidade (decisao)",
            "E1": "Deteccao (percebeu erro)"}
    dim_means = {}
    for key in dims:
        vals = [_num(r.get(key)) for r in task_rows]
        vals = [v for v in vals if v is not None]
        dim_means[key] = statistics.mean(vals) if vals else None

    # SUS
    sus_vals = [s for s in (sus_score(r) for r in sus_rows) if s is not None]
    sus_mean = statistics.mean(sus_vals) if sus_vals else None

    n_part = len({r.get("participant") for r in rows if r.get("participant")})
    print(f"Participantes: {n_part} | tarefas avaliadas: {len(task_rows)}")
    print("-" * 48)
    if det_acc is not None:
        print(f"Acuracia de deteccao de erro: {det_acc:.0%}  (n={len(detection)} tarefas plantadas)")
    else:
        print("Acuracia de deteccao de erro: sem dados")
    print("\nMedias Likert (1-5):")
    for key, label in dims.items():
        m = dim_means[key]
        print(f"  {label:<32} {m:.2f}" if m is not None else f"  {label:<32} --")
    if sus_mean is not None:
        verdict = "boa" if sus_mean >= 68 else "abaixo da media (68)"
        print(f"\nSUS medio: {sus_mean:.1f}/100  ({verdict})  n={len(sus_vals)}")
    else:
        print("\nSUS medio: sem dados")


if __name__ == "__main__":
    main()
