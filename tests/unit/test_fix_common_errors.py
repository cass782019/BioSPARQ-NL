"""Rede de regressão para BioSPARQLPipeline._fix_common_errors.

Gerado por Reversa Feature 001 (rede de regressão para `_fix_common_errors`
e `_is_noise`). Cobre as 9 transformações lógicas distintas da função
em src/pipeline/nl_to_sparql.py:185-329, mais um cenário combinado e
verificação de idempotência. Espelha o estilo de tests/unit/test_postprocess.py
(legado, mantido por redundância de segurança conforme Q-DOUBT-02).
"""

from src.pipeline.nl_to_sparql import BioSPARQLPipeline


def _fix(q: str) -> str:
    return BioSPARQLPipeline._fix_common_errors(q)


def test_transform_1_declare_block_preserves_inner_prefix():
    """Bloco DECLARE { PREFIX X } deve preservar PREFIX interno e remover cabeçalho."""
    q = (
        "DECLARE { PREFIX foo: <http://example.com/foo/> } "
        "SELECT ?s WHERE { ?s ?p ?o }"
    )
    out = _fix(q)
    assert "PREFIX foo: <http://example.com/foo/>" in out
    assert "DECLARE" not in out


def test_transform_2_pseudo_keyword_lines_removed():
    """Linhas iniciando com DECLARE, IMPORT, USE, NAMESPACE são removidas."""
    q = (
        "DECLARE @x INT;\n"
        "IMPORT obo:DOID_4\n"
        "USE urn:doid\n"
        "NAMESPACE foo bar\n"
        "SELECT ?s WHERE { ?s ?p ?o }"
    )
    out = _fix(q)
    assert "DECLARE @x" not in out
    assert "IMPORT obo:DOID_4" not in out
    assert "USE urn:doid" not in out
    assert "NAMESPACE foo bar" not in out
    assert "SELECT ?s WHERE" in out


def test_transform_3_known_prefix_canonicalized():
    """PREFIX alias conhecido é canonicalizado para a URI de KNOWN_PREFIXES."""
    q = (
        "PREFIX obo: <http://wrong.example/wrong/>\n"
        "SELECT ?s WHERE { ?s a obo:Thing }"
    )
    out = _fix(q)
    assert "PREFIX obo: <http://wrong.example/wrong/>" not in out
    assert "PREFIX obo: <http://purl.obolibrary.org/obo/>" in out


def test_transform_4a_obo_in_owl_hash_to_colon():
    """oboInOwl#name fora de URI vira oboInOwl:name."""
    q = "SELECT ?x WHERE { ?x oboInOwl#hasDbXref ?xref }"
    out = _fix(q)
    assert "oboInOwl:hasDbXref" in out
    assert "oboInOwl#hasDbXref" not in out


def test_transform_4b_equals_removed_between_pred_and_var():
    """pred = ?var vira pred ?var para prefixos hpoa:, oboInOwl:, rdfs:."""
    out = _fix("SELECT ?s WHERE { ?s rdfs:label = ?label }")
    assert "rdfs:label ?label" in out
    assert "rdfs:label = ?label" not in out

    out = _fix("SELECT ?s WHERE { ?s hpoa:source_id = ?sid }")
    assert "hpoa:source_id ?sid" in out

    out = _fix("SELECT ?s WHERE { ?s oboInOwl:hasDbXref = ?xref }")
    assert "oboInOwl:hasDbXref ?xref" in out


def test_transform_5_urn_namespace_prefix_removed():
    """PREFIX (doid|hpo|hpoa): <urn:...> é removida (URN não é namespace válido)."""
    q = (
        "PREFIX doid: <urn:doid>\n"
        "PREFIX hpoa: <urn:hpoa>\n"
        "SELECT ?s WHERE { ?s ?p ?o }"
    )
    out = _fix(q)
    assert "PREFIX doid: <urn:doid>" not in out
    assert "PREFIX hpoa: <urn:hpoa>" not in out
    assert "SELECT ?s WHERE" in out


def test_transform_6_graph_alias_normalized():
    """GRAPH <doid>, GRAPH doid:, e variantes hpo/hpoa viram GRAPH <urn:X>."""
    # GRAPH <X> form
    out = _fix("SELECT * WHERE { GRAPH <doid> { ?s ?p ?o } }")
    assert "GRAPH <urn:doid>" in out

    out = _fix("SELECT * WHERE { GRAPH <hpo> { ?s ?p ?o } }")
    assert "GRAPH <urn:hpo>" in out

    out = _fix("SELECT * WHERE { GRAPH <hpoa> { ?s ?p ?o } }")
    assert "GRAPH <urn:hpoa>" in out

    # GRAPH alias: form
    out = _fix("SELECT * WHERE { GRAPH doid: { ?s ?p ?o } }")
    assert "GRAPH <urn:doid>" in out

    out = _fix("SELECT * WHERE { GRAPH hpo: { ?s ?p ?o } }")
    assert "GRAPH <urn:hpo>" in out

    out = _fix("SELECT * WHERE { GRAPH hpoa: { ?s ?p ?o } }")
    assert "GRAPH <urn:hpoa>" in out


def test_transform_7_hallucinated_type_assertions_removed_and_substituted():
    """?x a doid:X com . é removida; doid:Disease e hpo:HumanPhenotype são substituídos."""
    # (a) Linha "?x a doid:Foo ." é removida inteira
    q = "SELECT ?x WHERE {\n  ?x a doid:Foo .\n  ?x rdfs:label ?l .\n}"
    out = _fix(q)
    assert "?x a doid:Foo" not in out
    assert "rdfs:label" in out

    # (b) doid:Disease isolado vira obo:DOID_4
    q = "SELECT ?x WHERE { FILTER(?type = doid:Disease) }"
    out = _fix(q)
    assert "obo:DOID_4" in out
    assert "doid:Disease" not in out

    # (c) hpo:HumanPhenotype isolado vira obo:HP_0000118
    q = "SELECT ?x WHERE { FILTER(?type = hpo:HumanPhenotype) }"
    out = _fix(q)
    assert "obo:HP_0000118" in out
    assert "hpo:HumanPhenotype" not in out


def test_transform_8_filter_orphan_moved_inside_where():
    """FILTER após o último } é movido para dentro do WHERE."""
    q = "SELECT ?x WHERE {\n  ?x a obo:DOID_4 .\n}\nFILTER(?x != <bad>)"
    out = _fix(q)
    assert "FILTER" in out
    assert out.index("FILTER") < out.rindex("}")


def test_transform_9_bind_self_reference_renamed():
    """BIND(REPLACE(STR(?x),..) AS ?x) renomeia ?x para ?x_mim antes do BIND."""
    # (a) Auto-referência: src == tgt -> renomeia
    q = (
        "SELECT ?x WHERE {\n"
        "  ?x <p> ?val .\n"
        "  BIND(REPLACE(STR(?x), 'MIM:', 'OMIM:') AS ?x)\n"
        "}"
    )
    out = _fix(q)
    assert "?x_mim" in out
    assert "BIND(REPLACE(STR(?x_mim)" in out

    # (b) Negativo: src != tgt -> NÃO renomeia (BIND para variável distinta é legítimo)
    q = (
        "SELECT ?y WHERE {\n"
        "  ?x <p> ?val .\n"
        "  BIND(REPLACE(STR(?x), 'MIM:', 'OMIM:') AS ?y)\n"
        "}"
    )
    out = _fix(q)
    assert "?x_mim" not in out
    assert "BIND(REPLACE(STR(?x)" in out


def test_transforms_combined():
    """Pseudo-keyword + FILTER órfão + BIND auto-ref aplicam juntos sem conflito."""
    q = (
        "DECLARE @x INT;\n"
        "SELECT ?x WHERE {\n"
        "  ?x <p> ?val .\n"
        "  BIND(REPLACE(STR(?x), 'MIM:', 'OMIM:') AS ?x)\n"
        "}\n"
        "FILTER(?x != <bad>)"
    )
    out = _fix(q)
    # Pseudo-keyword removido
    assert "DECLARE" not in out
    # BIND auto-ref renomeado
    assert "?x_mim" in out
    # FILTER movido para dentro do WHERE
    assert out.index("FILTER") < out.rindex("}")


def test_idempotent():
    """Aplicar _fix duas vezes produz o mesmo resultado da primeira aplicação."""
    inputs = [
        # Trivial: nada a transformar
        "SELECT ?s WHERE { ?s ?p ?o }",
        # FILTER órfão
        "SELECT ?x WHERE {\n  ?x a obo:DOID_4 .\n}\nFILTER(?x != <bad>)",
        # PREFIX a canonicalizar + GRAPH alias
        "PREFIX obo: <http://wrong/>\nSELECT * WHERE { GRAPH <doid> { ?s ?p ?o } }",
    ]
    for q in inputs:
        once = _fix(q)
        twice = _fix(once)
        assert once == twice, f"Not idempotent for input: {q!r}"
