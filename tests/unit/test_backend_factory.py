"""Testes unitarios para o parametro backend_factory de BioSPARQLPipeline.

Gerado por Reversa Feature 003 (RF-15). Cobre o contrato do parametro
backend_factory adicionado em src/pipeline/nl_to_sparql.py:__init__:
default usa src.pipeline.llm_backends.create_backend; factory custom
e invocado em vez do default; factory recebe (config) como argumento.

Usa unittest.mock direto (stdlib) em vez de pytest-mock para evitar
dependencia adicional em requirements.txt.
"""
from unittest.mock import MagicMock, patch

import pytest

from src.pipeline.nl_to_sparql import BioSPARQLPipeline


def _minimal_config():
    return {
        "endpoint": "http://localhost:3030/biomedical/sparql",
        "lm_studio_url": "http://localhost:1234/v1",
        "llm_model": "auto",
        "max_retries": 2,
        "top_k_examples": 3,
        "llm_timeout": 300,
        "fuseki_timeout": 30,
        "backend": "lm_studio",
    }


@pytest.fixture(autouse=True)
def _isolate_pipeline_io(monkeypatch):
    """Evita IO real (EntityLinker, FAISS, schema) durante o test."""
    monkeypatch.setattr(
        "src.pipeline.nl_to_sparql.EntityLinker",
        lambda *args, **kwargs: (_ for _ in ()).throw(Exception("isolated")),
        raising=True,
    )
    monkeypatch.setattr(
        "src.pipeline.nl_to_sparql.faiss.read_index",
        lambda *args, **kwargs: (_ for _ in ()).throw(Exception("isolated")),
        raising=True,
    )


def test_default_factory_uses_src_create_backend():
    """RF-15(1): sem backend_factory, usa src.pipeline.llm_backends.create_backend."""
    with patch("src.pipeline.nl_to_sparql.create_backend") as mock_default:
        mock_default.return_value = MagicMock(name="LMStudioBackend")
        mock_default.__module__ = "src.pipeline.llm_backends"
        mock_default.__name__ = "create_backend"
        config = _minimal_config()
        pipeline = BioSPARQLPipeline(config=config)
        mock_default.assert_called_once_with(config)
        assert pipeline.backend is mock_default.return_value


def test_custom_factory_replaces_default():
    """RF-15(2): backend_factory custom e invocado em vez do default."""
    custom_factory = MagicMock(name="custom_factory")
    custom_factory.return_value = MagicMock(name="CustomBackend")
    custom_factory.__module__ = "test_module"
    custom_factory.__name__ = "custom_factory"

    with patch("src.pipeline.nl_to_sparql.create_backend") as mock_default:
        config = _minimal_config()
        pipeline = BioSPARQLPipeline(config=config, backend_factory=custom_factory)
        custom_factory.assert_called_once_with(config)
        assert pipeline.backend is custom_factory.return_value
        mock_default.assert_not_called()


def test_custom_factory_receives_config_as_only_positional_arg():
    """RF-15(3): factory recebe (config) como unico argumento posicional."""
    received = {}

    def capturing_factory(cfg):
        received["config"] = cfg
        received["calls"] = received.get("calls", 0) + 1
        return MagicMock(name="CapturedBackend")

    capturing_factory.__module__ = "test_module"
    capturing_factory.__name__ = "capturing_factory"

    config = _minimal_config()
    config["backend"] = "claude_cli"
    BioSPARQLPipeline(config=config, backend_factory=capturing_factory)

    assert received["calls"] == 1
    assert received["config"] is config
    assert received["config"]["backend"] == "claude_cli"


def test_default_factory_raises_value_error_for_unknown_backend():
    """D1 (RN-02): backend desconhecido pelo factory default levanta ValueError.

    Pos-F004 (Registry unificado, commit pendente): codex_cli e gemini_cli
    sao backends CONHECIDOS pelo factory default. Usa-se aqui 'fake_backend_xyz'
    como string genuinamente desconhecida para validar o contrato intencional
    resolvido como opcao a na Sessao /reversa-doubt 2026-05-12: sem fallback
    silencioso, ValueError explicito.
    """
    config = _minimal_config()
    config["backend"] = "fake_backend_xyz"

    with pytest.raises(ValueError, match="fake_backend_xyz"):
        BioSPARQLPipeline(config=config)
