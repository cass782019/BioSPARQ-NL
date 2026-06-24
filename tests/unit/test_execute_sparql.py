"""Testes do execute_sparql reescrito (timeout SERVER-SIDE via requests).

Cobre o gap apontado em review: o metodo agora usa requests.post com param de
timeout server-side do Fuseki + deteccao de timeout por wall-time (Fuseki devolve
parcial+HTTP200 sem flag distinguivel; ver memoria fuseki-client-timeout-cascade).

Estrategia: chama execute_sparql como metodo nao-ligado num stub leve (so usa
self.config), evitando o __init__ pesado da pipeline. Mocka requests.post.
Encoding ASCII (ADR-0013), unittest.mock direto (stdlib).
"""
from unittest.mock import MagicMock, patch

import pytest
import requests

from src.pipeline.nl_to_sparql import BioSPARQLPipeline


class _Stub:
    pass


def _stub(timeout=30):
    s = _Stub()
    s.config = {
        "endpoint": "http://localhost:3030/biomedical/sparql",
        "fuseki_timeout": timeout,
    }
    return s


def _resp(bindings):
    r = MagicMock()
    r.raise_for_status.return_value = None
    r.json.return_value = {"results": {"bindings": bindings}}
    return r


def test_success_returns_bindings_and_count():
    """Resposta rapida (elapsed << budget) -> success com count correto."""
    rows = [{"x": {"value": "1"}}, {"x": {"value": "2"}}]
    with patch("requests.post", return_value=_resp(rows)) as mock_post, \
         patch("src.pipeline.nl_to_sparql.time.time", side_effect=[100.0, 100.4]):
        out = BioSPARQLPipeline.execute_sparql(_stub(30), "SELECT * WHERE {?s ?p ?o}")
    assert out["success"] is True
    assert out["count"] == 2
    assert out["results"] == rows
    # timeout server-side foi enviado no POST (em ms)
    _, kwargs = mock_post.call_args
    assert kwargs["data"]["timeout"] == "30000"


def test_server_side_timeout_detected_as_failure():
    """Wall-time >= 0.9*budget -> classifica como timeout (parcial descartado).

    Usa budget minusculo + post lento (tempo real) em vez de mockar time.time:
    o logger.warning do branch de timeout faz o modulo logging chamar time.time
    internamente, o que furaria um side_effect fixo.
    """
    import time as _time
    partial = [{"x": {"value": "partial"}}]

    def slow_post(*a, **k):
        _time.sleep(0.12)
        return _resp(partial)

    with patch("requests.post", side_effect=slow_post):
        out = BioSPARQLPipeline.execute_sparql(_stub(0.1), "SELECT * WHERE {?s ?p ?o}")
    assert out["success"] is False
    assert "timeout" in out["error"].lower()
    assert out["count"] == 0
    assert out["results"] == []  # parcial NAO conta
    assert out.get("timed_out") is True


def test_connection_error_retries_then_succeeds():
    """Erro de conexao no 1o attempt -> retry -> sucesso no 2o."""
    rows = [{"x": {"value": "ok"}}]
    side = [requests.exceptions.ConnectionError("Connection refused"), _resp(rows)]
    with patch("requests.post", side_effect=side) as mock_post, \
         patch("src.pipeline.nl_to_sparql.time.sleep"):
        out = BioSPARQLPipeline.execute_sparql(_stub(30), "SELECT * WHERE {?s ?p ?o}")
    assert out["success"] is True
    assert out["count"] == 1
    assert mock_post.call_count == 2


def test_non_connection_request_error_fails_without_retry():
    """RequestException sem 'connection' na msg -> falha imediata (sem retry)."""
    with patch("requests.post",
               side_effect=requests.exceptions.RequestException("boom")) as mock_post:
        out = BioSPARQLPipeline.execute_sparql(_stub(30), "SELECT * WHERE {?s ?p ?o}")
    assert out["success"] is False
    assert mock_post.call_count == 1


def test_invalid_json_response_fails_gracefully():
    """Corpo nao-JSON (ValueError no .json()) -> falha controlada, nao excecao."""
    bad = MagicMock()
    bad.raise_for_status.return_value = None
    bad.json.side_effect = ValueError("no json")
    with patch("requests.post", return_value=bad), \
         patch("src.pipeline.nl_to_sparql.time.time", side_effect=[100.0, 100.2]):
        out = BioSPARQLPipeline.execute_sparql(_stub(30), "SELECT * WHERE {?s ?p ?o}")
    assert out["success"] is False
    assert out["count"] == 0


def test_malformed_json_shape_does_not_crash():
    """JSON valido mas formato inesperado (nao-dict) -> TypeError cai na rede de
    seguranca (except Exception) e vira dict de erro, nao derruba a avaliacao."""
    weird = MagicMock()
    weird.raise_for_status.return_value = None
    weird.json.return_value = "isto nao e um dict"  # ["results"] -> TypeError
    with patch("requests.post", return_value=weird), \
         patch("src.pipeline.nl_to_sparql.time.time", side_effect=[100.0, 100.2]):
        out = BioSPARQLPipeline.execute_sparql(_stub(30), "SELECT * WHERE {?s ?p ?o}")
    assert out["success"] is False
    assert out["count"] == 0
    assert "TypeError" in out["error"]
