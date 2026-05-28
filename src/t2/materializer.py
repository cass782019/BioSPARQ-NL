"""ELKMaterializer -- implementacao concreta de IMaterializer (F006).

Wraps o pipeline ROBOT (merge -> reason ELK -> reduce -> convert) via
subprocess e fornece API Python para uso programatico em F007/F008.

Spec: espec_v0.2.md secao 5 (Componente B).
Roadmap: _reversa_forward/006-t2-elk-materialization/roadmap.md D-06.

Encoding ASCII puro (R-ENC-1).
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import requests

from src.t2.interfaces import IMaterializer  # noqa: F401 (documentacao do contrato)


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MATERIALIZE_SCRIPT = REPO_ROOT / "scripts" / "materialize_elk.sh"
DEFAULT_OUTPUT_PATH = REPO_ROOT / "data" / "inferred.ttl"
DEFAULT_FUSEKI_URL = "http://localhost:3030/biomedical"
DEFAULT_GRAPH_IRI = "urn:inferred"


class ELKMaterializer:
    """Implementa IMaterializer invocando ROBOT pipeline + carga no Fuseki.

    Uso programatico (F007/F008):
        m = ELKMaterializer()
        path = m.materialize(["data/doid.owl", "data/hp.owl", "data/bridge.ttl"],
                             "data/inferred.nt")
        ok = m.load_into_fuseki(path, "http://localhost:3030/biomedical")
    """

    def __init__(self, script_path: str | None = None) -> None:
        self.script_path = Path(script_path) if script_path else DEFAULT_MATERIALIZE_SCRIPT

    def materialize(
        self,
        onto_paths: list[str],
        output_path: str = str(DEFAULT_OUTPUT_PATH),
    ) -> Path:
        """Invoca scripts/materialize_elk.sh via subprocess.

        Convencao: onto_paths[0]=doid, [1]=hpo, [2]=bridge (assume a ordem
        estabelecida em F005).

        Retorna Path do output produzido. Levanta RuntimeError se ROBOT falhar.
        """
        if len(onto_paths) < 3:
            raise ValueError(
                f"onto_paths needs >=3 entries (doid, hpo, bridge); got {len(onto_paths)}"
            )
        env = os.environ.copy()
        env["DOID_PATH"] = str(onto_paths[0])
        env["HPO_PATH"] = str(onto_paths[1])
        env["BRIDGE_PATH"] = str(onto_paths[2])
        env["OUTPUT_PATH"] = str(output_path)

        result = subprocess.run(
            ["bash", str(self.script_path)],
            env=env,
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            raise RuntimeError(
                f"ROBOT pipeline failed (exit {result.returncode}):\n{result.stderr}"
            )

        out = Path(output_path)
        if not out.exists():
            raise RuntimeError(f"Materialization claimed success but {out} missing.")
        return out

    def load_into_fuseki(
        self,
        inferred_path: str,
        fuseki_url: str = DEFAULT_FUSEKI_URL,
        graph_iri: str = DEFAULT_GRAPH_IRI,
    ) -> bool:
        """POST inferred.nt para Fuseki como named graph.

        Retorna True em HTTP 200/201/204; False caso contrario.
        Levanta RuntimeError em erros de rede.
        """
        path = Path(inferred_path)
        if not path.exists():
            raise FileNotFoundError(f"Inferred file not found: {path}")

        url = f"{fuseki_url}/data?graph={graph_iri}"
        with open(path, "rb") as f:
            response = requests.post(
                url,
                data=f,
                headers={"Content-Type": "text/turtle"},
                timeout=600,
            )

        return response.status_code in (200, 201, 204)
