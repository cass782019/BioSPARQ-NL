"""Garante que toda consulta SPARQL do gold standard (questions.json) e
sintaticamente valida -- guarda de regressao apos a canonicalizacao (#1/#3:
OMIM:->MIM:, ORPHA:->ORDO:, remocao de BIND/REPLACE identity).

Nao executa contra Fuseki (sem servico): valida apenas a sintaxe via parser
SPARQL do rdflib. Pega braces malformados, BIND quebrado, prefixos ausentes.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from rdflib.plugins.sparql import prepareQuery

REPO = Path(__file__).resolve().parents[2]
QUESTIONS = json.loads((REPO / "data" / "gold_standard" / "questions.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("q", QUESTIONS, ids=[q["id"] for q in QUESTIONS])
def test_gold_query_is_syntactically_valid(q):
    """Cada gold sparql deve compilar no parser SPARQL (sem erro de sintaxe)."""
    prepareQuery(q["sparql"])


def test_no_residual_bind_replace_identity():
    """Apos #1, nenhuma gold query deve conter BIND/REPLACE (join e direto)."""
    offenders = [q["id"] for q in QUESTIONS if "REPLACE" in q["sparql"]]
    assert not offenders, f"BIND/REPLACE remanescente em: {offenders}"


def test_no_stale_omim_orpha_prefix_in_joins():
    """source_id usa convencao canonica do DOID; sem literais OMIM:/ORPHA: stale."""
    offenders = [q["id"] for q in QUESTIONS
                 if '"OMIM:' in q["sparql"] or '"ORPHA:' in q["sparql"]]
    assert not offenders, f"prefixo stale OMIM:/ORPHA: em: {offenders}"
