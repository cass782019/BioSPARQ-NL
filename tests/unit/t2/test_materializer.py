"""Testes unitarios da F006 (T2 - Materializacao ELK - Componente B).

RF-08 do requirements: >=4 casos mockados validando ELKMaterializer.

Encoding ASCII puro (R-ENC-1).
"""
from unittest.mock import MagicMock, patch

import pytest

from src.t2.interfaces import IMaterializer
from src.t2.materializer import ELKMaterializer


def test_materializer_instantiable():
    """ELKMaterializer cria sem erro."""
    m = ELKMaterializer()
    assert m is not None
    assert m.script_path.name == "materialize_elk.sh"


def test_satisfies_imaterializer_protocol():
    """ELKMaterializer satisfaz IMaterializer Protocol via runtime_checkable."""
    m = ELKMaterializer()
    assert isinstance(m, IMaterializer), "ELKMaterializer nao satisfaz IMaterializer"


def test_materialize_invokes_subprocess_with_correct_env(tmp_path):
    """materialize() invoca subprocess.run com env vars apropriadas e retorna Path."""
    fake_output = tmp_path / "fake_inferred.nt"
    fake_output.write_text("# fake triples\n")  # placeholder para verificacao de existencia

    mock_result = MagicMock(returncode=0, stdout="[OK]", stderr="")

    with patch("src.t2.materializer.subprocess.run", return_value=mock_result) as mock_run:
        m = ELKMaterializer()
        result_path = m.materialize(
            ["data/doid.owl", "data/hp.owl", "data/bridge.ttl"],
            str(fake_output),
        )

    assert result_path == fake_output
    mock_run.assert_called_once()
    call_args = mock_run.call_args
    env = call_args.kwargs["env"]
    assert env["DOID_PATH"] == "data/doid.owl"
    assert env["HPO_PATH"] == "data/hp.owl"
    assert env["BRIDGE_PATH"] == "data/bridge.ttl"
    assert env["OUTPUT_PATH"] == str(fake_output)


def test_materialize_raises_on_subprocess_failure(tmp_path):
    """materialize() levanta RuntimeError se subprocess.run retorna != 0."""
    mock_result = MagicMock(returncode=1, stdout="", stderr="ROBOT error")
    with patch("src.t2.materializer.subprocess.run", return_value=mock_result):
        m = ELKMaterializer()
        with pytest.raises(RuntimeError, match="ROBOT pipeline failed"):
            m.materialize(
                ["data/doid.owl", "data/hp.owl", "data/bridge.ttl"],
                str(tmp_path / "out.nt"),
            )


def test_materialize_raises_on_too_few_paths(tmp_path):
    """materialize() valida que onto_paths tem >=3 entries."""
    m = ELKMaterializer()
    with pytest.raises(ValueError, match="needs >=3 entries"):
        m.materialize(["only_one.owl"], str(tmp_path / "out.nt"))


def test_load_into_fuseki_posts_correctly(tmp_path):
    """load_into_fuseki faz POST com Content-Type correto para graph URI esperado."""
    fake_inferred = tmp_path / "inferred.nt"
    fake_inferred.write_text("<http://a> <http://b> <http://c> .\n")

    mock_response = MagicMock(status_code=201)
    with patch("src.t2.materializer.requests.post", return_value=mock_response) as mock_post:
        m = ELKMaterializer()
        ok = m.load_into_fuseki(
            str(fake_inferred),
            fuseki_url="http://localhost:3030/biomedical",
            graph_iri="urn:inferred",
        )

    assert ok is True
    mock_post.assert_called_once()
    call_args = mock_post.call_args
    url = call_args.args[0]
    assert "data?graph=urn:inferred" in url
    headers = call_args.kwargs["headers"]
    assert headers["Content-Type"] == "text/turtle"


def test_load_into_fuseki_returns_false_on_http_error(tmp_path):
    """load_into_fuseki retorna False em HTTP != 2xx."""
    fake_inferred = tmp_path / "inferred.nt"
    fake_inferred.write_text("<a> <b> <c> .\n")

    mock_response = MagicMock(status_code=500)
    with patch("src.t2.materializer.requests.post", return_value=mock_response):
        m = ELKMaterializer()
        ok = m.load_into_fuseki(str(fake_inferred))

    assert ok is False


def test_load_into_fuseki_raises_on_missing_file():
    """load_into_fuseki levanta FileNotFoundError se inferred_path nao existe."""
    m = ELKMaterializer()
    with pytest.raises(FileNotFoundError, match="Inferred file not found"):
        m.load_into_fuseki("data/nonexistent_inferred.nt")
