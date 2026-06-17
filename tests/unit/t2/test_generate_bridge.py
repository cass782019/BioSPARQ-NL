"""Testes da exclusao de conservatividade local em generate_bridge (T2 F005, D-05).

Cobre extract_mim_xrefs: um MIM compartilhado por >1 CLASSE DOID e EXCLUIDO; um
MIM em 1 classe (+ eventuais nos owl:Axiom de anotacao) e MANTIDO; xref
nao-numerico ignorado. O caso owl:Axiom trava o fix do bug (revisao adversarial):
sem `?d a owl:Class`, nos de anotacao inflavam o COUNT e excluiam validos.

Encoding ASCII puro (R-ENC-1).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from rdflib import Graph, Literal, Namespace, BNode
from rdflib.namespace import RDF, OWL

OBOINOWL = Namespace("http://www.geneontology.org/formats/oboInOwl#")
OBO = Namespace("http://purl.obolibrary.org/obo/")

_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
_spec = importlib.util.spec_from_file_location("generate_bridge", _SCRIPTS / "generate_bridge.py")
gb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gb)


def _cls(g: Graph, uri, mim: str) -> None:
    """Adiciona uma owl:Class DOID com xref MIM."""
    g.add((uri, RDF.type, OWL.Class))
    g.add((uri, OBOINOWL.hasDbXref, Literal(mim)))


def _doid_graph() -> Graph:
    g = Graph()
    _cls(g, OBO.DOID_1, "MIM:100100")   # 1 classe -> mantido
    _cls(g, OBO.DOID_2, "MIM:200200")   # 2 classes -> excluido
    _cls(g, OBO.DOID_3, "MIM:200200")
    _cls(g, OBO.DOID_4, "MIM:300300")   # 1 classe -> mantido
    return g


def test_extract_mim_returns_tuple_of_lists():
    out = gb.extract_mim_xrefs(_doid_graph())
    assert isinstance(out, tuple) and len(out) == 2
    assert all(isinstance(x, list) for x in out)


def test_shared_mim_is_excluded_not_kept():
    kept, excluded = gb.extract_mim_xrefs(_doid_graph())
    assert kept == ["100100", "300300"]
    assert excluded == ["200200"]


def test_axiom_node_does_not_count_as_extra_class():
    """MIM em 1 owl:Class + 1 owl:Axiom (anotacao) -> MANTIDO, nao excluido."""
    g = Graph()
    _cls(g, OBO.DOID_9, "MIM:606640")
    ax = BNode()
    g.add((ax, RDF.type, OWL.Axiom))
    g.add((ax, OBOINOWL.hasDbXref, Literal("MIM:606640")))  # anotacao, nao classe
    kept, excluded = gb.extract_mim_xrefs(g)
    assert kept == ["606640"], f"606640 deveria ser mantido, veio {kept}/{excluded}"
    assert excluded == []


def test_no_shared_means_no_exclusion():
    g = Graph()
    _cls(g, OBO.DOID_1, "MIM:111111")
    kept, excluded = gb.extract_mim_xrefs(g)
    assert kept == ["111111"] and excluded == []


def test_excluded_not_in_built_bridge():
    kept, _ = gb.extract_mim_xrefs(_doid_graph())
    bridge = gb.build_bridge(kept, [], include_orpha=False)
    assert (gb.MIM["200200"], OWL.sameAs, None) not in bridge
    assert (gb.MIM["100100"], OWL.sameAs, gb.OMIM["100100"]) in bridge


def test_empty_doid():
    kept, excluded = gb.extract_mim_xrefs(Graph())
    assert kept == [] and excluded == []


def test_non_numeric_mim_ignored():
    g = Graph()
    _cls(g, OBO.DOID_1, "MIM:PS610370")   # nao-numerico -> ignorado
    _cls(g, OBO.DOID_2, "MIM:123456")     # valido
    kept, excluded = gb.extract_mim_xrefs(g)
    assert kept == ["123456"] and excluded == []
