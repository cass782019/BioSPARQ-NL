"""FeedbackVerbalizer -- implementacao concreta de IFeedbackVerbalizer (F008).

Dois papeis:
  - verbalize(explanation): traduz axiomas OWL (Manchester) de uma inconsistencia
    DL em texto NL conciso (contrato do Protocol).
  - semantic_hint(...): produz o hint que entra no loop vivo do pipeline, dirigindo
    o LLM a usar a clausura materializada (urn:inferred) e owl:sameAs -- o motor
    real de recuperacao medido em T2.

Puro/deterministico, sem rede, ASCII puro (R-ENC-1).
Spec: espec_v0.2.md secao 3.4 (Componente D).
"""
from __future__ import annotations

import re

from src.t2.interfaces import IFeedbackVerbalizer  # noqa: F401 (documenta o contrato)

_MAX_HINT = 600


class FeedbackVerbalizer:
    """Implementa IFeedbackVerbalizer. Sem efeitos colaterais; saida ASCII."""

    def verbalize(self, explanation: list) -> str:
        """Traduz uma lista de axiomas (Manchester) em hint NL. '' se vazia.

        explanation vazia => consistente => sem feedback.
        """
        if not explanation:
            return ""
        parts = []
        for ax in explanation:
            # Defesa-em-profundidade: axiomas vem do ROBOT (confiavel), mas o hint
            # alimenta um LLM -> colapsa quebras de linha/espacos e limita o tamanho
            # de cada axioma para evitar injecao via conteudo malformado.
            s = " ".join(str(ax).split())[:200]
            if s:
                parts.append(self._axiom_to_nl(s))
        msg = " ".join(p for p in parts if p)
        if not msg:
            msg = "A consulta implica axiomas inconsistentes com a ontologia; revise as classes usadas."
        return msg[:_MAX_HINT]

    @staticmethod
    def _axiom_to_nl(ax: str) -> str:
        low = ax.lower()
        if "nothing" in low:
            m = re.match(r"\s*(\S+)", ax)
            term = m.group(1) if m else "um termo"
            return (f"o termo {term} ficou insatisfativel (equivalente a owl:Nothing); "
                    f"nao afirme instancias dele.")
        if "disjoint" in low:
            return f"violacao de disjuncao: {ax}."
        if "sameas" in low:
            return f"a equivalencia '{ax}' conflita com a ontologia."
        return f"axioma em conflito: {ax}."

    def semantic_hint(
        self,
        question: str,
        last_query: str = "",
        friction_category: str | None = None,
    ) -> str:
        """Hint de re-prompt do loop T2, em 0-resultados (substitui o estatico).

        DESIGN baseado em medicao (A/B): instruir navegacao geral por urn:inferred
        DEGRADA (desvia joins de urn:hpoa). Portanto o hint e ADITIVO e ESTREITO:
        preserva toda a estrutura T1 (urn:hpoa para anotacoes, urn:hpo/urn:doid para
        labels) e oferece owl:sameAs APENAS como alternativa ao BIND/REPLACE para
        cross-ref de identificador, sem mover nada mais para urn:inferred.
        """
        return (
            "Query anterior retornou 0 resultados. Mantenha a MESMA estrutura de grafos "
            "(<urn:hpoa> para anotacoes doenca->fenotipo; <urn:hpo>/<urn:doid> para labels) "
            "e revise:\n"
            "(1) Labels em INGLES nos FILTER (febre->fever, hipertensao->hypertension).\n"
            "(2) So se a query depende de cross-ref MIM/OMIM (ou ORPHA/ORDO), voce PODE "
            "trocar BIND(REPLACE(...)) por owl:sameAs materializado: "
            "GRAPH <urn:inferred> { ?mim owl:sameAs ?omim }. Nao mova outros padroes "
            "para <urn:inferred> (ele nao contem anotacoes hpoa).\n"
            "(3) Verifique se o termo do FILTER casa o rotulo real (CONTAINS/LCASE)."
        )
