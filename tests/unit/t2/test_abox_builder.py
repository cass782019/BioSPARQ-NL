"""Testes do abox_builder (T2 F007/F008): query SPARQL -> (abox, seed_terms).

Cobre extracao de seeds (algebra + regex), abox sintetico de rdf:type, exclusao de
meta-classes, property path, UNION, query malformada (sem raise) e ASCII (R-ENC-1).
"""
from __future__ import annotations

import rdflib

from src.t2.abox_builder import build_abox_and_seeds
from src.t2.checker import SemanticChecker

_OBO = "http://purl.obolibrary.org/obo/"
_PFX = (
    "PREFIX obo: <http://purl.obolibrary.org/obo/>\n"
    "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
    "PREFIX owl: <http://www.w3.org/2002/07/owl#>\n"
    "PREFIX hpoa: <https://github.com/cass78/biosparql-nl/ns/hpoa#>\n"
)


def test_seed_prefixed_class_expanded():
    abox, seeds = build_abox_and_seeds(
        _PFX + "SELECT ?s WHERE { ?s rdfs:subClassOf obo:DOID_1287 }")
    assert _OBO + "DOID_1287" in seeds
    assert abox is None  # so subClassOf -> nao afirma membership


def test_seed_full_iri_passthrough():
    abox, seeds = build_abox_and_seeds(
        _PFX + "SELECT ?s WHERE { ?s rdfs:subClassOf <%sHP_0000924> }" % _OBO)
    assert _OBO + "HP_0000924" in seeds


def test_seed_multiple_classes():
    abox, seeds = build_abox_and_seeds(
        _PFX + "SELECT ?s WHERE { ?s rdfs:subClassOf obo:DOID_2841 . "
        "?s rdfs:subClassOf obo:DOID_3083 }")
    assert _OBO + "DOID_2841" in seeds and _OBO + "DOID_3083" in seeds


def test_filter_only_query_empty():
    abox, seeds = build_abox_and_seeds(
        _PFX + 'SELECT ?d ?l WHERE { GRAPH <urn:doid> { ?d rdfs:label ?l . '
        'FILTER(CONTAINS(LCASE(?l), "marfan")) } }')
    assert seeds == [] and abox is None


def test_literal_join_query_empty():
    abox, seeds = build_abox_and_seeds(
        _PFX + 'SELECT ?ph WHERE { GRAPH <urn:hpoa> { '
        '?a hpoa:source_id "MIM:154700" ; hpoa:has_phenotype ?ph } }')
    assert seeds == [] and abox is None


def test_rdf_type_builds_typed_individual():
    abox, seeds = build_abox_and_seeds(
        _PFX + "SELECT ?d WHERE { ?d a obo:DOID_4 . ?d rdfs:label ?l }")
    assert _OBO + "DOID_4" in seeds
    assert abox is not None
    types = {str(o) for _, _, o in abox.triples((None, rdflib.RDF.type, None))}
    assert _OBO + "DOID_4" in types


def test_conjunction_two_types_one_var():
    abox, seeds = build_abox_and_seeds(
        _PFX + "SELECT ?x WHERE { ?x a obo:DOID_1 , obo:DOID_2 }")
    assert abox is not None
    subjects = {s for s, _, _ in abox}
    assert len(subjects) == 1  # um unico individuo carrega ambos os tipos
    types = {str(o) for _, _, o in abox.triples((None, rdflib.RDF.type, None))}
    assert {_OBO + "DOID_1", _OBO + "DOID_2"} <= types


def test_owl_class_meta_not_seeded_nor_typed():
    abox, seeds = build_abox_and_seeds(
        _PFX + "SELECT ?t WHERE { ?t a owl:Class }")
    assert seeds == [] and abox is None


def test_property_path_endpoint_seeded():
    abox, seeds = build_abox_and_seeds(
        _PFX + "SELECT ?s WHERE { ?s rdfs:subClassOf+ obo:HP_0000924 }")
    assert _OBO + "HP_0000924" in seeds


def test_union_collects_all_branches():
    abox, seeds = build_abox_and_seeds(
        _PFX + "SELECT ?s WHERE { { ?s rdfs:subClassOf obo:DOID_1 } "
        "UNION { ?s rdfs:subClassOf obo:DOID_2 } }")
    assert _OBO + "DOID_1" in seeds and _OBO + "DOID_2" in seeds


def test_malformed_query_no_raise_regex_fallback():
    # parse falha -> fallback regex ainda acha obo:DOID_1; nao levanta.
    abox, seeds = build_abox_and_seeds("SELECT ?s WHERE { ?s a obo:DOID_1 ")
    assert _OBO + "DOID_1" in seeds


def test_garbage_query_returns_empty_no_raise():
    abox, seeds = build_abox_and_seeds("?? not sparql at all ###")
    assert abox is None and seeds == []


def test_none_input_no_raise():
    abox, seeds = build_abox_and_seeds(None)
    assert abox is None and seeds == []


def test_abox_serializes_via_checker():
    """O abox gerado e um rdflib.Graph que o SemanticChecker consegue serializar."""
    abox, _ = build_abox_and_seeds(
        _PFX + "SELECT ?d WHERE { ?d a obo:DOID_4 }")
    c = SemanticChecker()
    inputs, tmp = c._resolve_inputs(abox, "data/doid.owl")
    try:
        assert inputs[0].endswith("abox.ttl")
        assert inputs[1] == "data/doid.owl"
    finally:
        if tmp is not None:
            tmp.cleanup()


def test_output_ascii():
    abox, seeds = build_abox_and_seeds(
        _PFX + "SELECT ?d WHERE { ?d a obo:DOID_4 , obo:DOID_2 }")
    for s in seeds:
        assert s.isascii()
    for s, _, o in abox:
        assert str(s).isascii() and str(o).isascii()
