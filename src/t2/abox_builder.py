"""abox_builder -- ponte query SPARQL -> (abox, seed_terms) para o Componente C (F007).

Um SELECT SPARQL retorna *bindings*, nao um abox RDF; SemanticChecker.check recusa
list/dict (checker.py:72-76). Este modulo extrai, da query gerada pelo LLM, o material
para chamar SemanticChecker.check_scoped no loop vivo:

  - seed_terms: IRIs de classe obo referenciadas (DOID_*, HP_*, MONDO_*, ...) em qualquer
    posicao da query. Semeiam o modulo STAR de check_scoped (HermiT so e tratavel sobre
    um modulo pequeno, nao sobre DOID+HP inteiro).
  - abox sintetico: um individuo por variavel que carrega TODOS os tipos rdf:type/`a` que
    a restringem. Isso expoe (a) classe insatisfativel (equivalente a owl:Nothing) e
    (b) conjuncao de classes disjuntas. None quando nenhuma variavel tem rdf:type
    explicito -> check vira TBox-only do modulo semeado.

Honestidade (v1 minima): so afirma membership onde a query usa `a`/rdf:type explicito.
Queries baseadas em rdfs:subClassOf NAO afirmam que um individuo e de uma classe, entao
fabricar instancias seria um sinal falso; nesses casos abox=None e so semeamos o modulo.
O que o parser nao extrair vira seed vazio -> o caller pula o check (sem falso-positivo).

Parse primario via rdflib.plugins.sparql (algebra); fallback regex se o parse falhar.
NUNCA levanta -- erro de parse degrada para extracao por regex e, no pior caso, para
(None, []). ASCII puro (R-ENC-1).
"""
from __future__ import annotations

import re

import rdflib
from rdflib.namespace import RDF

_OBO = "http://purl.obolibrary.org/obo/"
_ABOX_NS = "urn:abox:"

# Prefixos default = espelho de BioSPARQLPipeline.KNOWN_PREFIXES (fonte unica logica).
# Mantido aqui para o builder nao depender de carregar o pipeline (faiss/torch pesados).
DEFAULT_PREFIXES = {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "obo": _OBO,
    "oboInOwl": "http://www.geneontology.org/formats/oboInOwl#",
    "hpoa": "https://github.com/cass78/biosparql-nl/ns/hpoa#",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "dc": "http://purl.org/dc/elements/1.1/",
}

# Namespaces meta: nunca usados para tipar um individuo (owl:Class, rdfs:Class, etc.).
_META_NS = (
    "http://www.w3.org/2002/07/owl#",
    "http://www.w3.org/2000/01/rdf-schema#",
    "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
)

# Local name de entidade obo nomeada: PREFIXO_NNNN (DOID_1287, HP_0001250, MONDO_...).
_OBO_LOCAL = re.compile(r"^[A-Za-z]+_\d+$")
_RDF_TYPE = str(RDF.type)


# ----------------------------------------------------------------- prefixos / IRIs
def _prefix_map(query: str) -> dict:
    pm = dict(DEFAULT_PREFIXES)
    for alias, iri in re.findall(r"PREFIX\s+(\w+)\s*:\s*<([^>]+)>", query, re.IGNORECASE):
        pm[alias] = iri
    return pm


def _expand(term: str, pm: dict) -> str | None:
    """prefixed name / <iri> / 'a' -> IRI completa (str), ou None se nao resolver."""
    term = term.strip()
    if term in ("a", "rdf:type"):
        return _RDF_TYPE
    if term.startswith("<") and term.endswith(">"):
        return term[1:-1]
    if ":" in term:
        alias, local = term.split(":", 1)
        if alias in pm:
            return pm[alias] + local
    return None


def _is_obo_class(iri: str | None) -> bool:
    if not iri or not iri.startswith(_OBO):
        return False
    return bool(_OBO_LOCAL.match(iri[len(_OBO):]))


def _is_meta(iri: str) -> bool:
    return any(iri.startswith(ns) for ns in _META_NS)


# ----------------------------------------------------------------- extracao regex
def _regex_seeds(query: str, pm: dict) -> set:
    seeds = set()
    for alias, local in re.findall(r"\b(\w+):([A-Za-z]+_\d+)\b", query):
        iri = _expand(f"{alias}:{local}", pm)
        if _is_obo_class(iri):
            seeds.add(iri)
    for full in re.findall(r"<(http://purl\.obolibrary\.org/obo/[A-Za-z]+_\d+)>", query):
        if _is_obo_class(full):
            seeds.add(full)
    return seeds


def _regex_types(query: str, pm: dict) -> dict:
    """var -> set(IRIs de tipo) de padroes '?v a OBJ[, OBJ2]' e '?v rdf:type OBJ'.

    v1: cobre tipo unico e lista de objetos com virgula. Predicado repetido com ';'
    no mesmo sujeito ('?v a C1 ; a C2') so e capturado pela via algebra.
    """
    var_types: dict = {}
    for m in re.finditer(r"\?(\w+)\s+(?:a|rdf:type)\s+([^;.{}\n]+)", query):
        var = m.group(1)
        for obj in m.group(2).split(","):
            iri = _expand(obj, pm)
            if iri and not _is_meta(iri):
                var_types.setdefault(var, set()).add(iri)
    return var_types


# ----------------------------------------------------------------- extracao algebra
def _walk_triples(node, out, CompValue) -> None:
    if isinstance(node, CompValue):
        if node.name == "BGP":
            for t in node.get("triples", []):
                out.append(t)
        for v in node.values():
            _walk_triples(v, out, CompValue)
    elif isinstance(node, (list, tuple)):
        for v in node:
            _walk_triples(v, out, CompValue)


def _algebra_collect(query: str, seeds: set, var_types: dict) -> bool:
    """Tenta extrair via algebra rdflib. Retorna True se parseou; False se falhou."""
    try:
        from rdflib.plugins.sparql.parser import parseQuery
        from rdflib.plugins.sparql.algebra import translateQuery
        from rdflib.plugins.sparql.parserutils import CompValue
        algebra = translateQuery(parseQuery(query)).algebra
        triples: list = []
        _walk_triples(algebra, triples, CompValue)
    except Exception:
        return False
    for s, p, o in triples:
        for term in (s, p, o):
            if isinstance(term, rdflib.URIRef) and _is_obo_class(str(term)):
                seeds.add(str(term))
        if isinstance(p, rdflib.URIRef) and str(p) == _RDF_TYPE \
                and isinstance(s, rdflib.term.Variable) and isinstance(o, rdflib.URIRef):
            o_iri = str(o)
            if not _is_meta(o_iri):
                var_types.setdefault(str(s), set()).add(o_iri)
                seeds.add(o_iri)
    return True


# ----------------------------------------------------------------- API publica
def build_abox_and_seeds(sparql: str, bindings: list | None = None):
    """Retorna (abox: rdflib.Graph | None, seed_terms: list[str]). NUNCA levanta.

    bindings: aceito por simetria com o caller; nao usado na v1 (o sinal vem da query,
    nao das linhas -- no ramo de 0-resultados bindings esta vazio de qualquer modo).
    """
    seeds: set = set()
    var_types: dict = {}
    pm = _prefix_map(sparql or "")

    parsed = _algebra_collect(sparql or "", seeds, var_types)
    if not parsed:
        seeds |= _regex_seeds(sparql or "", pm)
        for var, types in _regex_types(sparql or "", pm).items():
            var_types.setdefault(var, set()).update(types)
            seeds |= types
    else:
        # Uniao com regex: a algebra pode nao expor endpoints de property path como
        # URIRef simples; o regex pega obo:LOCAL textualmente. Mais seeds = modulo maior,
        # ainda correto.
        seeds |= _regex_seeds(sparql or "", pm)

    abox = None
    if var_types:
        abox = rdflib.Graph()
        for var, types in var_types.items():
            ind = rdflib.URIRef(_ABOX_NS + re.sub(r"\W", "_", var))
            for t in sorted(types):
                abox.add((ind, RDF.type, rdflib.URIRef(t)))

    return abox, sorted(seeds)
