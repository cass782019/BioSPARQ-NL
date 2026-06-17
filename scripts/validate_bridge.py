#!/usr/bin/env python3
"""validate_bridge.py -- valida data/bridge.ttl em 3 niveis (F005, RF-11/RF-12).

Nivel 1 (syntax): rdflib parse + contagem de triplas (RF-11)
Nivel 2 (conservativity): para cada par mim:X owl:sameAs omim:X, verifica
   classes atribuidas; conflitos viram data/bridge_exceptions.json (RF-12, D-05)
Nivel 3 (DL global): NAO neste script -- via ROBOT+ELK CLI (RF-13)

Uso:
    python scripts/validate_bridge.py --level syntax
    python scripts/validate_bridge.py --level conservativity
    python scripts/validate_bridge.py --level all

Encoding ASCII puro (R-ENC-1).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import OWL, RDF


REPO_ROOT = Path(__file__).resolve().parents[1]
BRIDGE_PATH = REPO_ROOT / "data" / "bridge.ttl"
DOID_PATH = REPO_ROOT / "data" / "doid.owl"
EXCEPTIONS_PATH = REPO_ROOT / "data" / "bridge_exceptions.json"
CHECKSUMS_PATH = REPO_ROOT / "data" / "CHECKSUMS.t2"

MIM = Namespace("http://identifiers.org/mim/")
OMIM = Namespace("http://identifiers.org/omim/")
OBOINOWL = Namespace("http://www.geneontology.org/formats/oboInOwl#")


def log(msg: str) -> None:
    print(f"[+] {msg}", flush=True)


def validate_syntax(bridge_path: Path) -> tuple[bool, int]:
    """Nivel 1: parse via rdflib. Retorna (ok, triple_count)."""
    log(f"Level 1 (syntax): parsing {bridge_path}...")
    if not bridge_path.exists():
        print(f"[FAIL] {bridge_path} does not exist.", file=sys.stderr)
        return False, 0
    try:
        g = Graph()
        g.parse(str(bridge_path), format="turtle")
        n = len(g)
        log(f"  parsed OK, {n} triples")
        if n == 0:
            print("[FAIL] Bridge is empty.", file=sys.stderr)
            return False, 0
        return True, n
    except Exception as e:
        print(f"[FAIL] Syntax error: {e}", file=sys.stderr)
        return False, 0


def _read_checksum(label: str) -> str:
    """Le SHA256 do label (e.g. 'doid.owl') de CHECKSUMS.t2; vazio se nao encontrado."""
    if not CHECKSUMS_PATH.exists():
        return ""
    for line in CHECKSUMS_PATH.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 2 and label in parts[1]:
            return parts[0]
    return ""


def validate_conservativity(bridge_path: Path, doid_path: Path) -> tuple[bool, int]:
    """Nivel 2: para cada par mim:X sameAs omim:X, checar classes em DOID.

    Politica D-05: excluir pares conflitantes; persistir em bridge_exceptions.json.
    Como HPOA classes nao estao trivialmente acessiveis nesta etapa, validamos
    apenas o lado DOID (mim:X). Conflicto HPOA fica deferred.

    Retorna (ok, exception_count).
    """
    log(f"Level 2 (conservativity): cross-checking {bridge_path} vs {doid_path}...")
    if not bridge_path.exists() or not doid_path.exists():
        print(f"[FAIL] Inputs missing.", file=sys.stderr)
        return False, 0

    bridge = Graph()
    bridge.parse(str(bridge_path), format="turtle")

    log(f"  bridge: {len(bridge)} triples")

    doid = Graph()
    log(f"  loading DOID (slow, ~30s)...")
    doid.parse(str(doid_path), format="application/rdf+xml")
    log(f"  DOID: {len(doid)} triples")

    # Para cada par mim:X owl:sameAs omim:X, verificar se mim:X aparece como Disease em DOID
    # como xref e se ha alguma classe attribuida explicitamente
    exceptions: list[dict] = []
    pairs_checked = 0
    for s, p, o in bridge.triples((None, OWL.sameAs, None)):
        if not (str(s).startswith(str(MIM)) and str(o).startswith(str(OMIM))):
            continue
        pairs_checked += 1
        mim_id = str(s).replace(str(MIM), "")
        omim_id = str(o).replace(str(OMIM), "")
        # Buscar em DOID por CLASSE que tem hasDbXref "MIM:X". Filtrar owl:Class:
        # nos owl:Axiom (anotacoes reificadas) tambem carregam hasDbXref e
        # inflariam a contagem, gerando exclusao falsa (bug pego em revisao).
        classes = [c for c in doid.subjects(OBOINOWL.hasDbXref, _l(f"MIM:{mim_id}"))
                   if (c, RDF.type, OWL.Class) in doid]
        if len(classes) > 1:
            # Heuristica: 2+ classes DOID compartilham o mesmo MIM xref ->
            # owl:sameAs pode colapsar duas doencas diferentes em uma. Excluir.
            exceptions.append({
                "mim_id": mim_id,
                "omim_id": omim_id,
                "reason": f"multiple DOID classes share MIM:{mim_id} xref",
                "doid_classes": [str(c) for c in classes],
                "hpoa_class": "(not checked at this stage)",
            })

    log(f"  pairs checked: {pairs_checked}")
    log(f"  exceptions found: {len(exceptions)}")

    if pairs_checked > 0:
        ratio = len(exceptions) / pairs_checked
        if ratio > 0.10:
            log(f"  WARNING: exception ratio {ratio:.1%} > 10% (R-PLAN-04 from roadmap)")

    # Persistir bridge_exceptions.json mesmo se vazio (consistente, audit trail)
    output = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "doid_sha256": _read_checksum("doid.owl"),
        "hp_sha256": _read_checksum("hp.owl"),
        "policy": "exclude pair on local conservativity violation (D-05 of F005 roadmap)",
        "pairs_checked": pairs_checked,
        "exceptions": exceptions,
    }
    EXCEPTIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    EXCEPTIONS_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=True), encoding="utf-8")
    log(f"  wrote {EXCEPTIONS_PATH}")

    return True, len(exceptions)


def _l(s: str):
    """Helper: cria Literal RDF."""
    from rdflib import Literal
    return Literal(s)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Bridging Ontology")
    parser.add_argument("--level", choices=["syntax", "conservativity", "all"], default="all")
    parser.add_argument("--bridge", default=str(BRIDGE_PATH))
    parser.add_argument("--doid", default=str(DOID_PATH))
    args = parser.parse_args()

    bridge_path = Path(args.bridge)
    doid_path = Path(args.doid)

    failed = False

    if args.level in ("syntax", "all"):
        ok, n = validate_syntax(bridge_path)
        if not ok:
            failed = True

    if args.level in ("conservativity", "all"):
        ok, n_exc = validate_conservativity(bridge_path, doid_path)
        if not ok:
            failed = True

    if failed:
        print("[FAIL] Validation failed.", file=sys.stderr)
        return 1
    print("[OK] Validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
