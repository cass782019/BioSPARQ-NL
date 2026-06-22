"""Integracao C->D real (T2 F007+F008): HermiT acha inconsistencia e D verbaliza.

Constroi um abox auto-contido e inquestionavelmente inconsistente (um individuo em
duas classes declaradas owl:disjointWith), roda o Componente C real (SemanticChecker ->
ROBOT/HermiT) e confirma que o Componente D (FeedbackVerbalizer.verbalize) traduz a
justificativa em texto NL nao-vazio e ASCII. Isso exercita o handoff que os testes
unitarios mockam.

Marcado @pytest.mark.integration. PULA se lib/robot.jar ausente ou se o ambiente nao
consegue rodar ROBOT/Java (RuntimeError) -- assim CI offline-safe nao falha.
ASCII puro (R-ENC-1).
"""
from __future__ import annotations

from pathlib import Path

import pytest
import rdflib
from rdflib.namespace import OWL, RDF

from src.t2.checker import SemanticChecker
from src.t2.verbalizer import FeedbackVerbalizer

REPO = Path(__file__).resolve().parents[3]


def _inconsistent_abox() -> rdflib.Graph:
    """Individuo :x em duas classes disjuntas -> ontologia DL inconsistente."""
    g = rdflib.Graph()
    t = rdflib.Namespace("urn:test:")
    g.add((t.C, RDF.type, OWL.Class))
    g.add((t.D, RDF.type, OWL.Class))
    g.add((t.C, OWL.disjointWith, t.D))
    g.add((t.x, RDF.type, t.C))
    g.add((t.x, RDF.type, t.D))
    return g


@pytest.mark.integration
def test_c_to_d_handoff_on_real_inconsistency():
    if not (REPO / "lib" / "robot.jar").exists():
        pytest.skip("ROBOT/HermiT ausente (lib/robot.jar) -- rode scripts/setup_robot.sh")

    checker = SemanticChecker(reasoner="HermiT", timeout=120)
    try:
        consistent, explanation = checker.check(_inconsistent_abox(), None)
    except RuntimeError as e:
        pytest.skip(f"ROBOT/Java indisponivel no ambiente: {e}")

    assert consistent is False, "abox com conjuncao de disjuntos deveria ser inconsistente"
    assert explanation, "C deveria devolver ao menos um axioma de justificativa"

    feedback = FeedbackVerbalizer().verbalize(explanation)
    assert feedback and feedback.strip(), "D deveria produzir feedback NL nao-vazio"
    assert feedback.isascii(), "feedback do verbalizer deve ser ASCII (R-ENC-1)"


@pytest.mark.integration
def test_tbox_only_check_with_none_abox():
    """Refuta o achado adversarial: abox=None + seeds roda TBox-only (HermiT) sem crash.

    E o caso comum do gold (query so com subClassOf -> seeds, sem rdf:type). check_scoped
    com strip_imports=False propaga None para check(), que raciocina sobre o modulo STAR.
    """
    if not (REPO / "lib" / "robot.jar").exists() or not (REPO / "data" / "doid.owl").exists():
        pytest.skip("lib/robot.jar ou data/doid.owl ausentes")

    checker = SemanticChecker(reasoner="HermiT", timeout=120)
    try:
        consistent, expl = checker.check_scoped(
            None, [str(REPO / "data" / "doid.owl")],
            ["http://purl.obolibrary.org/obo/DOID_0001816"], strip_imports=False)
    except RuntimeError as e:
        pytest.skip(f"ROBOT/Java indisponivel no ambiente: {e}")

    assert consistent is True, f"modulo STAR do DOID deveria ser consistente: {expl}"
