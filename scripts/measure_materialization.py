#!/usr/bin/env python3
"""measure_materialization.py -- mede a materializacao ELK + smoke Marfan.

T2 F006 RF-04 + RF-05 + RN-07 + RN-08.

Uso:
    python scripts/measure_materialization.py                # materializa + mede + smoke
    python scripts/measure_materialization.py --skip-materialize  # so mede + smoke (assume inferred.nt ja existe)

Escreve: data/materialization_metrics.json (versionado, schema RN-07)

Encoding ASCII puro (R-ENC-1).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import rdflib

REPO_ROOT = Path(__file__).resolve().parents[1]
INFERRED_PATH = REPO_ROOT / "data" / "inferred.ttl"
METRICS_PATH = REPO_ROOT / "data" / "materialization_metrics.json"
DOID_PATH = REPO_ROOT / "data" / "doid.owl"
HPO_PATH = REPO_ROOT / "data" / "hp.owl"
BRIDGE_PATH = REPO_ROOT / "data" / "bridge.ttl"
CHECKSUMS_PATH = REPO_ROOT / "data" / "CHECKSUMS.t2"
MATERIALIZE_SCRIPT = REPO_ROOT / "scripts" / "materialize_elk.sh"
ROBOT_SCRIPT = REPO_ROOT / "scripts" / "robot.sh"
FUSEKI_URL = "http://localhost:3030/biomedical"


def log(msg: str) -> None:
    print(f"[+] {msg}", flush=True)


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def read_existing_checksum(label: str) -> str:
    """Le SHA256 do label (e.g. 'doid.owl') de CHECKSUMS.t2."""
    if not CHECKSUMS_PATH.exists():
        return ""
    for line in CHECKSUMS_PATH.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 2 and label in parts[1]:
            return parts[0]
    return ""


def get_robot_version() -> str:
    try:
        result = subprocess.run(
            ["bash", str(ROBOT_SCRIPT), "--version"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return result.stdout.strip() or result.stderr.strip()
    except Exception as e:
        return f"unknown ({e})"


def get_host_specs() -> dict:
    try:
        import psutil
        ram_gb = round(psutil.virtual_memory().total / 1e9, 1)
    except ImportError:
        ram_gb = None
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "ram_gb": ram_gb,
        "jvm_xmx": "4G",
    }


def run_materialize() -> dict:
    """Executa scripts/materialize_elk.sh e cronometra. Retorna dict de timings."""
    log("Running materialize_elk.sh...")
    start = time.time()
    result = subprocess.run(
        ["bash", str(MATERIALIZE_SCRIPT)],
        capture_output=True,
        text=True,
    )
    elapsed = time.time() - start
    if result.returncode != 0:
        print("[FAIL] materialize_elk.sh failed:", file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        raise RuntimeError("Materialization failed")
    log(f"materialize done in {elapsed:.1f}s")
    return {
        "merge": 0.0,
        "reason": 0.0,
        "reduce": 0.0,
        "convert": 0.0,
        "total_materialize_script": round(elapsed, 2),
    }


def run_smoke_marfan(graph_count_in_inferred: int) -> dict:
    """Smoke RF-05: query Marfan via inferred (sem BIND) e via T1 BIND REPLACE."""
    log("Running smoke Marfan test...")

    # Via urn:inferred: navega o owl:sameAs materializado pela bridge -> ?omim_uri
    # e constroi a string canonica "MIM:X" para JOIN com hpoa:source_id (hpoa agora
    # usa a convencao do DOID, MIM:/ORDO:, apos a canonicalizacao na carga).
    sparql_via_inferred = """
PREFIX hpoa: <https://github.com/cass78/biosparql-nl/ns/hpoa#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX mim: <http://identifiers.org/mim/>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
SELECT (COUNT(?label) AS ?n) WHERE {
  GRAPH <urn:inferred> { mim:154700 owl:sameAs ?omim_uri }
  BIND(REPLACE(STR(?omim_uri), "http://identifiers.org/omim/", "MIM:") AS ?source_id_str)
  GRAPH <urn:hpoa>     { ?ann hpoa:source_id ?source_id_str ; hpoa:has_phenotype ?p }
  GRAPH <urn:hpo>      { ?p rdfs:label ?label }
}
"""

    sparql_via_t1_bind = """
PREFIX hpoa: <https://github.com/cass78/biosparql-nl/ns/hpoa#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT (COUNT(?label) AS ?n) WHERE {
  GRAPH <urn:hpoa> { ?ann hpoa:source_id "MIM:154700" ; hpoa:has_phenotype ?p }
  GRAPH <urn:hpo>  { ?p rdfs:label ?label }
}
"""

    import requests
    n_via_inferred = -1
    n_via_t1 = -1
    try:
        r = requests.post(f"{FUSEKI_URL}/sparql",
                          data={"query": sparql_via_inferred},
                          headers={"Accept": "application/sparql-results+json"},
                          timeout=60)
        n_via_inferred = int(r.json()["results"]["bindings"][0]["n"]["value"])
    except Exception as e:
        log(f"  via_inferred query failed: {e}")

    try:
        r = requests.post(f"{FUSEKI_URL}/sparql",
                          data={"query": sparql_via_t1_bind},
                          headers={"Accept": "application/sparql-results+json"},
                          timeout=60)
        n_via_t1 = int(r.json()["results"]["bindings"][0]["n"]["value"])
    except Exception as e:
        log(f"  via_t1_bind query failed: {e}")

    log(f"  via_inferred (sem BIND): {n_via_inferred} fenotipos")
    log(f"  via T1 BIND REPLACE:    {n_via_t1} fenotipos")

    conclusion_parts = []
    if n_via_inferred >= 5:
        conclusion_parts.append(f"RQ2 CONFIRMED ({n_via_inferred} fenotipos via owl:sameAs materializado)")
    elif n_via_inferred == 0:
        conclusion_parts.append("RQ2 NOT CONFIRMED (0 fenotipos -- urn:inferred pode nao estar carregado ou owl:sameAs nao materializado)")
    else:
        conclusion_parts.append(f"RQ2 PARTIAL ({n_via_inferred} fenotipos < 5 limiar)")

    if n_via_t1 >= 20:
        conclusion_parts.append(f"T1 R-XREF-6 nao-regressao OK ({n_via_t1} fenotipos)")
    else:
        conclusion_parts.append(f"T1 R-XREF-6 REGRESSAO ({n_via_t1} fenotipos < 20)")

    return {
        "test_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "inferred_graph_triples": graph_count_in_inferred,
        "via_inferred_without_bind": n_via_inferred,
        "via_t1_bind_replace": n_via_t1,
        "conclusion": "; ".join(conclusion_parts),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure F006 materialization + smoke Marfan")
    parser.add_argument("--skip-materialize", action="store_true",
                        help="Skip running materialize_elk.sh; use existing data/inferred.nt")
    parser.add_argument("--skip-smoke", action="store_true",
                        help="Skip Fuseki smoke test (requires urn:inferred loaded)")
    args = parser.parse_args()

    timings = {"merge": 0.0, "reason": 0.0, "reduce": 0.0, "convert": 0.0,
               "total_materialize_script": 0.0, "load_into_fuseki": 0.0}
    if not args.skip_materialize:
        timings.update(run_materialize())
    else:
        log("Skipping materialize (--skip-materialize)")

    if not INFERRED_PATH.exists():
        print(f"[FAIL] {INFERRED_PATH} missing. Run without --skip-materialize.", file=sys.stderr)
        return 1

    log(f"Reading {INFERRED_PATH}...")
    g = rdflib.Graph()
    g.parse(str(INFERRED_PATH), format="turtle")
    triples_count = len(g)
    log(f"  {triples_count} triples parsed")
    file_bytes = INFERRED_PATH.stat().st_size
    log(f"  {file_bytes} bytes")

    log("Computing SHA256...")
    inferred_sha = sha256_of(INFERRED_PATH)
    log(f"  {inferred_sha[:16]}...")

    smoke = {}
    if not args.skip_smoke:
        smoke = run_smoke_marfan(triples_count)
    else:
        log("Skipping smoke (--skip-smoke)")

    metrics = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "host_specs": get_host_specs(),
        "robot_version": get_robot_version(),
        "elk_version": "0.6.0 (bundled in ROBOT)",
        "inputs": {
            "doid_path": str(DOID_PATH.relative_to(REPO_ROOT)),
            "doid_sha256": read_existing_checksum("doid.owl"),
            "hp_path": str(HPO_PATH.relative_to(REPO_ROOT)),
            "hp_sha256": read_existing_checksum("hp.owl"),
            "bridge_path": str(BRIDGE_PATH.relative_to(REPO_ROOT)),
            "bridge_sha256": sha256_of(BRIDGE_PATH) if BRIDGE_PATH.exists() else "",
        },
        "timings_seconds": timings,
        "output": {
            "inferred_path": str(INFERRED_PATH.relative_to(REPO_ROOT)),
            "inferred_triples_count": triples_count,
            "inferred_file_bytes": file_bytes,
            "inferred_sha256": inferred_sha,
        },
        "el_profile_warnings": [],
        "smoke_marfan": smoke,
    }

    METRICS_PATH.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=True),
        encoding="utf-8",
    )
    log(f"[OK] Metrics written to {METRICS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
