"""Testes do filtro owl:Class em validate_bridge.validate_conservativity (T2 F005).

Trava o fix do bug pego em revisao: nos owl:Axiom (anotacoes reificadas com
oboInOwl:hasDbXref) NAO devem contar como classes compartilhando o xref, senao
geram exclusao falsa. Monkeypatcha EXCEPTIONS_PATH para nao tocar o artefato real.

validate_conservativity parseia bridge como turtle e doid como application/rdf+xml
-> o doid de teste e construido via rdflib e serializado em XML (.owl).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from rdflib import Graph, Literal, Namespace, BNode
from rdflib.namespace import RDF, OWL

_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
_spec = importlib.util.spec_from_file_location("validate_bridge", _SCRIPTS / "validate_bridge.py")
vb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vb)

OBOINOWL = Namespace("http://www.geneontology.org/formats/oboInOwl#")
OBO = Namespace("http://purl.obolibrary.org/obo/")
_BRIDGE_PREFIX = (
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix mim: <http://identifiers.org/mim/> .\n"
    "@prefix omim: <http://identifiers.org/omim/> .\n"
)


def _write_bridge(tmp_path, body: str) -> Path:
    p = tmp_path / "bridge.ttl"
    p.write_text(_BRIDGE_PREFIX + body, encoding="utf-8")
    return p


def _write_doid_xml(tmp_path, triples) -> Path:
    """Constroi um DOID minimo e serializa em RDF/XML (.owl), como o real."""
    g = Graph()
    for s, p, o in triples:
        g.add((s, p, o))
    out = tmp_path / "doid.owl"
    g.serialize(destination=str(out), format="xml")
    return out


def test_axiom_node_not_counted_as_class(tmp_path, monkeypatch):
    """MIM em 1 owl:Class + 1 owl:Axiom -> 0 excecoes (axiom ignorado)."""
    monkeypatch.setattr(vb, "EXCEPTIONS_PATH", tmp_path / "exc.json")
    bridge = _write_bridge(tmp_path, "mim:606640 owl:sameAs omim:606640 .\n")
    ax = BNode()
    doid = _write_doid_xml(tmp_path, [
        (OBO.DOID_9, RDF.type, OWL.Class),
        (OBO.DOID_9, OBOINOWL.hasDbXref, Literal("MIM:606640")),
        (ax, RDF.type, OWL.Axiom),
        (ax, OBOINOWL.hasDbXref, Literal("MIM:606640")),
    ])
    ok, n_exc = vb.validate_conservativity(bridge, doid)
    assert ok is True
    assert n_exc == 0, "axiom node nao deveria gerar excecao"


def test_two_classes_sharing_mim_is_exception(tmp_path, monkeypatch):
    """MIM em 2 owl:Class -> 1 excecao (conservatividade real)."""
    monkeypatch.setattr(vb, "EXCEPTIONS_PATH", tmp_path / "exc.json")
    bridge = _write_bridge(tmp_path, "mim:200200 owl:sameAs omim:200200 .\n")
    doid = _write_doid_xml(tmp_path, [
        (OBO.DOID_2, RDF.type, OWL.Class),
        (OBO.DOID_2, OBOINOWL.hasDbXref, Literal("MIM:200200")),
        (OBO.DOID_3, RDF.type, OWL.Class),
        (OBO.DOID_3, OBOINOWL.hasDbXref, Literal("MIM:200200")),
    ])
    ok, n_exc = vb.validate_conservativity(bridge, doid)
    assert n_exc == 1
