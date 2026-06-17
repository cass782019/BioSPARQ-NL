"""Testes de fiacao da camada T2 no pipeline (flag enable_t2).

Verifica que enable_t2=False e byte-equivalente ao comportamento atual (sem
urn:inferred, sem verbalizer) e que enable_t2=True liga: urn:inferred na
whitelist do validador, instancia o verbalizer (Componente D) e injeta
urn:inferred + owl:sameAs no prompt do sistema.

Usa backend_factory stub (o backend nao e chamado em __init__ nem build_prompt)
e disable_ner para nao exigir Fuseki/scispaCy. ASCII puro (R-ENC-1).
"""
from __future__ import annotations

import pytest

from src.pipeline.nl_to_sparql import BioSPARQLPipeline


def _stub_factory(config):
    """Backend dummy: __init__ apenas o armazena; build_prompt nao o usa."""
    return object()


def _make(enable_t2: bool) -> BioSPARQLPipeline:
    cfg = {
        "endpoint": "http://localhost:3030/biomedical/sparql",
        "lm_studio_url": "http://localhost:1234/v1",
        "llm_model": "stub",
        "max_retries": 2,
        "top_k_examples": 3,
        "llm_timeout": 30.0,
        "fuseki_timeout": 30,
        "disable_ner": True,
        "enable_t2": enable_t2,
    }
    return BioSPARQLPipeline(cfg, backend_factory=_stub_factory)


@pytest.fixture(scope="module")
def pipe_off():
    return _make(False)


@pytest.fixture(scope="module")
def pipe_on():
    return _make(True)


def test_off_does_not_whitelist_inferred(pipe_off):
    assert "urn:inferred" not in pipe_off.validator.valid_graphs
    assert {"urn:doid", "urn:hpo", "urn:hpoa"} <= pipe_off.validator.valid_graphs


def test_on_whitelists_inferred(pipe_on):
    assert "urn:inferred" in pipe_on.validator.valid_graphs


def test_off_has_no_verbalizer(pipe_off):
    assert pipe_off.verbalizer is None


def test_on_has_verbalizer(pipe_on):
    from src.t2.verbalizer import FeedbackVerbalizer
    assert isinstance(pipe_on.verbalizer, FeedbackVerbalizer)


def test_prompt_identical_off_and_on(pipe_off, pipe_on):
    """T2 (medido) NAO altera o prompt inicial: injetar urn:inferred degradava
    o upper bound. ON age so via retry hint -> 1a tentativa identica a OFF."""
    q = "What phenotypes for Marfan syndrome?"
    sys_off, _ = pipe_off.build_prompt(q, [])
    sys_on, _ = pipe_on.build_prompt(q, [])
    assert sys_off == sys_on
    assert "urn:inferred" not in sys_on


def test_t2_acts_via_retry_hint(pipe_on):
    """A acao do T2-ON e o hint do verbalizer (urn:inferred/owl:sameAs), nao o prompt."""
    hint = pipe_on.verbalizer.semantic_hint("q?", "SELECT ...")
    assert "urn:inferred" in hint and "owl:sameAs" in hint
