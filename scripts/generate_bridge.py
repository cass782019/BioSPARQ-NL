#!/usr/bin/env python3
"""generate_bridge.py -- gera Bridging Ontology para T2 (Feature 005).

Le DOID (e opcionalmente HPOA/HPO) e emite owl:sameAs entre identifiers
das bases biomedicas: mim:X <-> omim:X (sempre), orpha:X <-> ordo:X (condicional).

Uso:
    python scripts/generate_bridge.py --doid data/doid.owl --hpo data/hp.owl \\
                                       --out data/bridge.ttl \\
                                       --include-orpha auto

Opcoes --include-orpha:
    auto -- le data/friction_audit.json; ativa ORPHA se >=1 questao depende (D-04)
    yes  -- forca inclusao ORPHA
    no   -- so MIM/OMIM

Encoding ASCII puro (R-ENC-1 / ADR-0013).
Saidas deterministicas (ordenadas por ID asc) -- D-11 do roadmap.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import OWL, RDFS, RDF, DCTERMS, XSD


# Namespaces
MIM = Namespace("http://identifiers.org/mim/")
OMIM = Namespace("http://identifiers.org/omim/")
ORPHA = Namespace("http://identifiers.org/orphanet/")
ORDO = Namespace("http://www.orpha.net/ORDO/Orphanet_")
BSP = Namespace("http://biosparql.unisinos.br/bridge#")
OBOINOWL = Namespace("http://www.geneontology.org/formats/oboInOwl#")


def log(msg: str) -> None:
    print(f"[+] {msg}", flush=True)


def extract_mim_xrefs(doid_graph: Graph) -> tuple[list[str], list[str]]:
    """Retorna (mantidos, excluidos): MIM ids de DOID apos conservatividade local.

    Regra D-05 (roadmap F005): um MIM compartilhado por mais de uma classe DOID
    tornaria a equivalencia owl:sameAs nao-conservativa (colapsaria classes
    distintas na materializacao), entao e excluido. Aqui a exclusao e aplicada
    na geracao -- nao apenas reportada em bridge_exceptions.json.
    """
    # ?d DEVE ser owl:Class: sem isso, nos owl:Axiom (anotacoes reificadas de
    # synonym/xref) que tambem carregam oboInOwl:hasDbXref inflam o COUNT, fazendo
    # a conservatividade excluir por engano MIMs validos de classe unica
    # (ex.: MIM:606640 = 1 classe + 1 axiom). Bug pego em revisao adversarial.
    query = """
    PREFIX oboInOwl: <http://www.geneontology.org/formats/oboInOwl#>
    PREFIX owl: <http://www.w3.org/2002/07/owl#>
    SELECT ?xref (COUNT(DISTINCT ?d) AS ?n) WHERE {
        ?d a owl:Class ; oboInOwl:hasDbXref ?xref .
        FILTER(STRSTARTS(STR(?xref), "MIM:"))
    } GROUP BY ?xref
    """
    results = doid_graph.query(query)
    ids = set()
    excluded = []
    for row in results:
        raw = str(row.xref)
        # Remover prefixo "MIM:" e validar numerico
        suffix = raw.replace("MIM:", "").strip()
        if not suffix.isdigit():
            continue
        if int(row.n) > 1:
            excluded.append(suffix)  # conservatividade: compartilhado por >1 classe
            continue
        ids.add(suffix)
    if excluded:
        log(f"  conservatividade: {len(excluded)} MIM excluidos (compartilhados por >1 classe DOID)")
    return sorted(ids, key=int), sorted(excluded, key=int)


def extract_orpha_xrefs(doid_graph: Graph) -> list[str]:
    """Retorna lista ordenada de identificadores ORPHA presentes em DOID."""
    query = """
    PREFIX oboInOwl: <http://www.geneontology.org/formats/oboInOwl#>
    SELECT DISTINCT ?xref WHERE {
        ?d oboInOwl:hasDbXref ?xref .
        FILTER(STRSTARTS(STR(?xref), "ORDO:") || STRSTARTS(STR(?xref), "ORPHA:") || STRSTARTS(STR(?xref), "Orphanet:"))
    }
    """
    results = doid_graph.query(query)
    ids = set()
    for row in results:
        raw = str(row.xref)
        for prefix in ("ORDO:", "ORPHA:", "Orphanet:"):
            if raw.startswith(prefix):
                suffix = raw.replace(prefix, "").strip()
                if suffix.isdigit():
                    ids.add(suffix)
                break
    return sorted(ids, key=int)


def decide_include_orpha(mode: str, friction_audit_path: Path) -> bool:
    """Decide se ORPHA entra no bridge.

    auto -> le friction_audit.json; True se >=1 questao tem category=alinhamento_puro
            e mencao a ORPHA. Q16+Q30 ja satisfazem por inspecao preview.
    yes  -> True
    no   -> False
    """
    if mode == "yes":
        return True
    if mode == "no":
        return False
    # auto
    if not friction_audit_path.exists():
        log(f"  auto: {friction_audit_path} not found -> defaulting to True (Q16+Q30 from preview)")
        return True
    try:
        audit = json.loads(friction_audit_path.read_text(encoding="utf-8"))
    except Exception as e:
        log(f"  auto: erro lendo {friction_audit_path}: {e} -> defaulting to True")
        return True

    count = 0
    for q in audit.get("questions", []):
        category = q.get("category", "")
        question = q.get("question", "").lower()
        if category == "alinhamento_puro" and "orpha" in question:
            count += 1
    log(f"  auto: {count} questoes da auditoria dependem de ORPHA")
    return count >= 1


def build_bridge(mim_ids: list[str], orpha_ids: list[str], include_orpha: bool) -> Graph:
    """Constroi o grafo Turtle do bridge ontology."""
    g = Graph()
    g.bind("owl", OWL)
    g.bind("rdfs", RDFS)
    g.bind("dcterms", DCTERMS)
    g.bind("xsd", XSD)
    g.bind("mim", MIM)
    g.bind("omim", OMIM)
    g.bind("orpha", ORPHA)
    g.bind("ordo", ORDO)
    g.bind("bsp", BSP)

    # Header
    g.add((BSP.Bridge, RDF.type, OWL.Ontology))
    g.add((BSP.Bridge, RDFS.label, Literal("BioSPARQL-NL Bridging Ontology", lang="en")))
    g.add((BSP.Bridge, OWL.versionInfo, Literal("0.1")))
    g.add((BSP.Bridge, DCTERMS.created, Literal(str(date.today()), datatype=XSD.date)))
    g.add((BSP.Bridge, RDFS.comment,
           Literal("Resolves identifier mismatches between DOID xrefs and HPOA source IDs "
                   "(MIM/OMIM, ORPHA/ORDO/Orphanet).", lang="en")))
    g.add((BSP.Bridge, OWL.imports, URIRef("http://purl.obolibrary.org/obo/doid.owl")))
    g.add((BSP.Bridge, OWL.imports, URIRef("http://purl.obolibrary.org/obo/hp.owl")))

    # MIM <-> OMIM (sempre)
    for mid in mim_ids:
        g.add((URIRef(f"{MIM}{mid}"), OWL.sameAs, URIRef(f"{OMIM}{mid}")))

    # ORPHA chain: orpha <-> ordo (condicional)
    if include_orpha:
        for oid in orpha_ids:
            orpha_uri = URIRef(f"{ORPHA}{oid}")
            ordo_uri = URIRef(f"{ORDO}{oid}")
            g.add((orpha_uri, OWL.sameAs, ordo_uri))

    return g


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Bridging Ontology for T2 F005")
    parser.add_argument("--doid", required=True, help="Path to doid.owl")
    parser.add_argument("--hpo", help="Path to hp.owl (currently unused; reserved for future)")
    parser.add_argument("--out", required=True, help="Output Turtle file")
    parser.add_argument("--include-orpha", choices=["auto", "yes", "no"], default="auto",
                        help="Include ORPHA sameAs pairs (default: auto = read friction_audit.json)")
    parser.add_argument("--friction-audit", default="data/friction_audit.json",
                        help="Path to friction_audit.json (used by --include-orpha=auto)")
    args = parser.parse_args()

    doid_path = Path(args.doid)
    out_path = Path(args.out)
    friction_path = Path(args.friction_audit)

    if not doid_path.exists():
        print(f"[FAIL] DOID file not found: {doid_path}", file=sys.stderr)
        return 1

    log(f"Loading DOID from {doid_path}...")
    doid = Graph()
    doid.parse(str(doid_path), format="application/rdf+xml")
    log(f"DOID loaded: {len(doid)} triples.")

    log("Extracting MIM xrefs...")
    mim_ids, mim_excluded = extract_mim_xrefs(doid)
    log(f"MIM xrefs distinct: {len(mim_ids)} (excluidos por conservatividade: {len(mim_excluded)})")

    log(f"Deciding ORPHA inclusion (mode={args.include_orpha})...")
    include_orpha = decide_include_orpha(args.include_orpha, friction_path)
    orpha_ids: list[str] = []
    if include_orpha:
        log("Extracting ORPHA xrefs...")
        orpha_ids = extract_orpha_xrefs(doid)
        log(f"ORPHA xrefs distinct: {len(orpha_ids)}")
    else:
        log("ORPHA inclusion: NO")

    log("Building bridge graph...")
    bridge = build_bridge(mim_ids, orpha_ids, include_orpha)
    log(f"Bridge built: {len(bridge)} triples.")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    bridge.serialize(destination=str(out_path), format="turtle")
    log(f"Written to {out_path} ({out_path.stat().st_size} bytes).")

    # Trilha de auditoria dos MIM excluidos por conservatividade na geracao (D-05).
    # Sem isso o filtro fica invisivel: bridge_exceptions.json (escrito por
    # validate_bridge) fica vazio porque o bridge ja sai limpo.
    excluded_path = out_path.parent / "bridge_excluded.json"
    excluded_path.write_text(json.dumps({
        "schema_version": 1,
        "policy": "MIM excluido da bridge quando compartilhado por >1 classe DOID (conservatividade local, D-05)",
        "doid": str(doid_path),
        "excluded_mim_count": len(mim_excluded),
        "excluded_mim_ids": mim_excluded,
    }, indent=2, ensure_ascii=True), encoding="utf-8")
    log(f"Excluded MIM trail -> {excluded_path} ({len(mim_excluded)} ids).")
    print("[OK] Bridge generated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
