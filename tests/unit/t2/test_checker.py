"""Testes do SemanticChecker (T2 F007, Componente C). Mocka ROBOT/HermiT."""
from __future__ import annotations

from unittest.mock import patch

import pytest
import rdflib

from src.t2.interfaces import ISemanticChecker
from src.t2.checker import SemanticChecker


def test_instantiable_and_satisfies_protocol():
    c = SemanticChecker()
    assert isinstance(c, ISemanticChecker)


def test_select_bindings_abox_raises_typeerror():
    """Contrato honesto: bindings de SELECT nao sao abox RDF."""
    c = SemanticChecker()
    with pytest.raises(TypeError):
        c.check([{"s": "x"}], "data/doid.owl")
    with pytest.raises(TypeError):
        c.check({"results": []}, "data/doid.owl")


def test_consistent_returns_true_empty():
    c = SemanticChecker()
    with patch.object(c, "_run_reason", return_value=(True, "ok")), \
         patch.object(c, "_explain", return_value=[]):
        consistent, explanation = c.check("data/bridge.ttl", ["data/doid.owl"])
    assert consistent is True
    assert explanation == []


def test_inconsistent_returns_explanation():
    c = SemanticChecker()
    with patch.object(c, "_run_reason", return_value=(False, "ontology is inconsistent")), \
         patch.object(c, "_explain", return_value=["A SubClassOf owl:Nothing"]):
        consistent, explanation = c.check("data/bridge.ttl", ["data/doid.owl"])
    assert consistent is False
    assert explanation == ["A SubClassOf owl:Nothing"]


def test_resolve_inputs_tbox_only_and_list():
    c = SemanticChecker()
    inputs, tmp = c._resolve_inputs(None, ["data/doid.owl", "data/hp.owl"])
    assert inputs == ["data/doid.owl", "data/hp.owl"]
    assert tmp is None


def test_resolve_inputs_graph_serialized(tmp_path):
    c = SemanticChecker()
    g = rdflib.Graph()
    g.add((rdflib.URIRef("urn:a"), rdflib.RDFS.label, rdflib.Literal("x")))
    inputs, tmp = c._resolve_inputs(g, "data/doid.owl")
    try:
        assert inputs[0].endswith("abox.ttl")
        assert inputs[1] == "data/doid.owl"
        assert tmp is not None
    finally:
        if tmp is not None:
            tmp.cleanup()


def test_resolve_inputs_empty_raises():
    c = SemanticChecker()
    with pytest.raises(ValueError):
        c._resolve_inputs(None, None)


def test_check_scoped_extracts_module_then_checks(tmp_path):
    """check_scoped extrai modulo STAR por tbox e roda check sobre abox+modulos."""
    c = SemanticChecker()
    fake_mod = tmp_path / "m.owl"
    fake_mod.write_text("<owl/>", encoding="utf-8")
    with patch.object(c, "_extract_star_module", return_value=fake_mod) as ext, \
         patch.object(c, "_maybe_strip_imports", return_value="abox.ttl"), \
         patch.object(c, "check", return_value=(True, [])) as chk:
        consistent, expl = c.check_scoped(
            "data/bridge.ttl", ["data/doid.owl"],
            ["http://purl.obolibrary.org/obo/DOID_0001816"])
    assert consistent is True and expl == []
    assert ext.called and chk.called


def test_check_scoped_rejects_select_bindings():
    c = SemanticChecker()
    with pytest.raises(TypeError):
        c.check_scoped([{"s": "x"}], ["data/doid.owl"], ["urn:x"])
