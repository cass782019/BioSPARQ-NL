"""A/B focado: T2 hint-only (t2_on) vs loop vivo C->D (t2_semantic), F007+F008.

Isola o efeito do Componente C no loop: mesmas 30 questoes do gold, dois unicos regimes.
Mede correctness_rate e avg_time_seconds (custo da chamada HermiT no retry). Reusa
evaluate/compute_metrics de run_evaluation. Saida: output/eval_semantic_loop.json.

Precisa de Fuseki + LM Studio (como run_ablation). Para o loop vivo agir de verdade,
data/doid.owl + data/hp.owl + lib/robot.jar devem existir; senao o checker fica None e
t2_semantic degrada honestamente para t2_on (registrado em checker_active, sem inventar
numero). ASCII puro (R-ENC-1).
"""
import json
import logging
import os
import sys

os.environ["HF_HUB_DISABLE_XET"] = "1"
logging.basicConfig(level=logging.WARNING)

from src.evaluation.run_evaluation import evaluate, compute_metrics

CONFIGS = {
    "t2_on": {"enable_t2": True},
    "t2_semantic": {"enable_t2": True, "enable_semantic_check": True},
}


def main():
    import argparse

    parser = argparse.ArgumentParser(description="A/B T2 hint-only vs loop vivo C->D")
    parser.add_argument("--model", default="nvidia/nemotron-3-nano-4b")
    parser.add_argument("--backend", default="lm_studio", choices=["lm_studio", "anthropic"])
    parser.add_argument("--max-questions", type=int, default=None)
    args = parser.parse_args()

    sys.stdout.reconfigure(encoding="utf-8")

    base_config = {
        "endpoint": "http://localhost:3030/biomedical/sparql",
        "lm_studio_url": "http://localhost:1234/v1",
        "llm_model": args.model,
        "backend": args.backend,
        "max_retries": 2,
        "top_k_examples": 3,
        "llm_timeout": 180.0,
        "fuseki_timeout": 30,
    }

    with open("data/gold_standard/questions.json", encoding="utf-8") as f:
        questions = json.load(f)
    if args.max_questions:
        questions = questions[:args.max_questions]

    from src.pipeline.nl_to_sparql import BioSPARQLPipeline

    out = {"model": args.model, "n_questions": len(questions), "configs": {}}
    print(f"Modelo: {args.model} (backend: {args.backend}) | Questoes: {len(questions)}")

    for name, overrides in CONFIGS.items():
        print(f"\n{'=' * 60}\n{name}: {overrides}\n{'=' * 60}")
        pipeline = BioSPARQLPipeline({**base_config, **overrides})
        checker_active = pipeline.checker is not None
        if name == "t2_semantic" and not checker_active:
            print("[WARN] checker None (faltam ontologias/robot.jar) -> degrada p/ t2_on")
        results = evaluate(pipeline, questions, use_validation=True)
        metrics = compute_metrics(results)
        out["configs"][name] = {
            "overrides": overrides,
            "checker_active": checker_active,
            # Telemetria do checker DL (auditabilidade do "0 inconsistencias"):
            # quantas checagens rodaram e quantas acusaram inconsistencia.
            "semantic_check": dict(pipeline._semantic_stats),
            "metrics": metrics,
        }

    print(f"\n{'Config':<16}{'Correcao':>10}{'Tempo':>10}{'Checks':>8}{'Inconsist':>10}")
    print("-" * 54)
    for name, d in out["configs"].items():
        m = d["metrics"]
        sc = d["semantic_check"]
        print(f"{name:<16}{m.get('correctness_rate', 0):>9.1%} "
              f"{m.get('avg_time_seconds', 0):>8.1f}s "
              f"{sc['ran']:>7} {sc['inconsistent']:>9}")

    os.makedirs("output", exist_ok=True)
    out_path = "output/eval_semantic_loop.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, default=str, ensure_ascii=False)
    print(f"\n[OK] Resultados salvos em {out_path}")


if __name__ == "__main__":
    main()
