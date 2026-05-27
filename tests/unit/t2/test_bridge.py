"""Testes unitarios da F005 (T2 - Bridging Ontology - Componente A).

RF-15 do requirements: >=4 casos validando bridge.ttl + BridgeOntology class.

Encoding ASCII puro (R-ENC-1).
"""
from pathlib import Path

import pytest

import rdflib

from src.t2.bridge import BridgeOntology
from src.t2.interfaces import IBridgingOntology


BRIDGE_PATH = Path("data/bridge.ttl")


def _require_bridge():
    if not BRIDGE_PATH.exists():
        pytest.skip(
            "data/bridge.ttl not generated yet "
            "(run: python scripts/generate_bridge.py --doid data/doid.owl --hpo data/hp.owl --out data/bridge.ttl)"
        )


def test_bridge_ttl_parses():
    """Bridge .ttl deve parsear sem erro via rdflib (nivel 1 da validacao)."""
    _require_bridge()
    g = rdflib.Graph()
    g.parse(str(BRIDGE_PATH), format="turtle")
    assert len(g) > 0, "Bridge graph empty"


def test_bridge_has_sameAs_triples():
    """Bridge deve conter >=100 triplas owl:sameAs (real esperado ~6000 MIM + ORPHA)."""
    _require_bridge()
    g = rdflib.Graph()
    g.parse(str(BRIDGE_PATH), format="turtle")
    sameas_count = sum(1 for _ in g.triples((None, rdflib.OWL.sameAs, None)))
    assert sameas_count >= 100, f"Bridge has only {sameas_count} sameAs triples"


def test_bridge_has_ontology_header():
    """Bridge deve declarar bsp:Bridge como owl:Ontology (RF-08)."""
    _require_bridge()
    g = rdflib.Graph()
    g.parse(str(BRIDGE_PATH), format="turtle")
    BSP = rdflib.Namespace("http://biosparql.unisinos.br/bridge#")
    has_ontology = any(g.triples((BSP.Bridge, rdflib.RDF.type, rdflib.OWL.Ontology)))
    assert has_ontology, "Bridge missing bsp:Bridge a owl:Ontology declaration"


def test_bridge_ontology_class_load():
    """BridgeOntology().load() retorna rdflib.Graph nao-vazio."""
    _require_bridge()
    bo = BridgeOntology()
    g = bo.load()
    assert isinstance(g, rdflib.Graph)
    assert len(g) > 0


def test_bridge_ontology_validate_consistency_returns_true():
    """BridgeOntology().validate_consistency() retorna True para bridge valida."""
    _require_bridge()
    bo = BridgeOntology()
    assert bo.validate_consistency() is True


def test_bridge_ontology_satisfies_protocol():
    """BridgeOntology instanciada satisfaz IBridgingOntology Protocol via runtime_checkable."""
    _require_bridge()
    bo = BridgeOntology()
    assert isinstance(bo, IBridgingOntology), (
        "BridgeOntology nao satisfaz IBridgingOntology Protocol"
    )
