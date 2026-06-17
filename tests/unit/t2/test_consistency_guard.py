"""Guarda de regressao: consistencia DL da bridge via modulo STAR (T2 F007).

Usa SemanticChecker.check_scoped (HermiT sobre modulo STAR + strip imports, ~13s)
para garantir que a ontologia de pontes nao introduz inconsistencia com o DOID.
Marcado @pytest.mark.regression e PULADO se ROBOT (lib/robot.jar) ou os snapshots
nao estiverem presentes -- assim o CI offline-safe nao falha.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.t2.checker import SemanticChecker

REPO = Path(__file__).resolve().parents[3]
_SEEDS = [
    "http://purl.obolibrary.org/obo/DOID_0001816",
    "http://purl.obolibrary.org/obo/DOID_0014667",
]


@pytest.mark.regression
def test_bridge_consistent_via_star_module():
    robot = REPO / "lib" / "robot.jar"
    bridge = REPO / "data" / "bridge.ttl"
    doid = REPO / "data" / "doid.owl"
    if not robot.exists():
        pytest.skip("ROBOT/HermiT ausente (lib/robot.jar) -- rode scripts/setup_robot.sh")
    if not bridge.exists() or not doid.exists():
        pytest.skip("data/bridge.ttl ou data/doid.owl ausentes")

    checker = SemanticChecker(reasoner="HermiT", timeout=300)
    consistent, explanation = checker.check_scoped(
        str(bridge), [str(doid)], _SEEDS, strip_imports=True
    )
    assert consistent, f"bridge + modulo STAR inconsistente (HermiT): {explanation}"
