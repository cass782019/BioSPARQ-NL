"""BridgeOntology -- implementacao concreta de IBridgingOntology (F005).

Carrega data/bridge.ttl como rdflib.Graph e expoe validacao basica.

Spec: espec_v0.2.md secao 4 (Componente A).
Roadmap: _reversa_forward/005-t2-audit-and-bridge/roadmap.md D-08.

Encoding ASCII puro (R-ENC-1).
"""
from __future__ import annotations

from pathlib import Path

import rdflib

from src.t2.interfaces import IBridgingOntology  # noqa: F401  (documentacao do contrato)


DEFAULT_BRIDGE_PATH = "data/bridge.ttl"


class BridgeOntology:
    """Implementa IBridgingOntology lendo data/bridge.ttl."""

    def __init__(self, bridge_path: str = DEFAULT_BRIDGE_PATH) -> None:
        self.bridge_path = Path(bridge_path)
        self._graph: rdflib.Graph | None = None

    def load(self) -> rdflib.Graph:
        """Carrega bridge.ttl como rdflib.Graph. Cacheia."""
        if self._graph is None:
            if not self.bridge_path.exists():
                raise FileNotFoundError(
                    f"Bridge not found: {self.bridge_path}. "
                    "Run scripts/generate_bridge.py to produce it."
                )
            g = rdflib.Graph()
            g.parse(str(self.bridge_path), format="turtle")
            self._graph = g
        return self._graph

    def validate_consistency(self) -> bool:
        """Validacao basica: parse OK + grafo nao-vazio.

        Consistencia DL global (RF-13) e responsabilidade externa via
        ROBOT+ELK; este metodo cobre apenas o smoke checking.
        """
        try:
            g = self.load()
            return len(g) > 0
        except Exception:
            return False
