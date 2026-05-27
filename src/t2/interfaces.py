"""Protocols formais do Trabalho II (T2 - Validacao Semantica Neurosimbolica).

Define os 4 contratos da camada semantica espec_v0.2.md secao 3.4:

- IBridgingOntology  (Componente A, F005) -- bridge MIM/OMIM/ORPHA
- IMaterializer      (Componente B, F006) -- closure ELK materializada
- ISemanticChecker   (Componente C, F007) -- validador DL HermiT
- IFeedbackVerbalizer(Componente D, F008) -- loop refinamento semantico

Apenas IBridgingOntology e implementada em F005 (src/t2/bridge.py).
As outras 3 ficam declaradas para F006-F008 implementarem.

Padrao Protocol + @runtime_checkable consistente com LLMBackend da F004
(src/pipeline/llm_backends.py). Permite isinstance() em testes.

Encoding ASCII puro (R-ENC-1 / ADR-0013).
"""
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class IBridgingOntology(Protocol):
    """Contrato do Componente A (F005) -- Bridging Ontology.

    Resolve mismatches de identificadores entre vocabularios biomedicos
    (MIM/OMIM, ORPHA/ORDO/Orphanet) via owl:sameAs.
    """

    def load(self) -> Any:
        """Carrega bridge.ttl como rdflib.Graph. Retorna o grafo."""
        ...

    def validate_consistency(self) -> bool:
        """Valida consistencia basica (parse OK + triplas presentes).

        Consistencia DL global e responsabilidade de validate_bridge.py
        nivel 3 (ROBOT+ELK), nao deste metodo.
        """
        ...


@runtime_checkable
class IMaterializer(Protocol):
    """Contrato do Componente B (F006) -- Materializacao ELK.

    Computa closure inferencial offline via ELK reasoner sobre
    doid.owl + hpo.owl + bridge.ttl e produz inferred.nt para
    carga no Fuseki como named graph urn:inferred.

    NAO IMPLEMENTADO em F005; declarado aqui para F006.
    """

    def materialize(self, onto_paths: list) -> Any:
        """Roda reasoner sobre as ontologias e retorna closure como rdflib.Graph."""
        ...


@runtime_checkable
class ISemanticChecker(Protocol):
    """Contrato do Componente C (F007) -- Validador Semantico HermiT.

    Verifica consistencia DL de um conjunto de triplas + modulo
    extraido via ROBOT STAR.

    NAO IMPLEMENTADO em F005; declarado aqui para F007.
    """

    def check(self, abox: Any, tbox_module: Any) -> tuple:
        """Retorna (consistent: bool, explanation: list[axiom_str])."""
        ...


@runtime_checkable
class IFeedbackVerbalizer(Protocol):
    """Contrato do Componente D (F008) -- Verbalizer do Loop Semantico.

    Traduz OWL explanation (lista de axiomas em Manchester Syntax)
    em texto NL para realimentar o LLM no loop de refinamento.

    NAO IMPLEMENTADO em F005; declarado aqui para F008.
    """

    def verbalize(self, explanation: list) -> str:
        """Traduz axiomas OWL em explicacao NL para o LLM."""
        ...
