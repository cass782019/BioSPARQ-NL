"""Smoke tests do registry unificado de backends LLM (Feature 004).

Cobre o contrato declarado pelo LLMBackend Protocol (typing.Protocol decorado
com @runtime_checkable) e a presenca das 6 classes consolidadas em
src/pipeline/llm_backends.py:
- LMStudioBackend (com _resolve_lm_studio_model, herdada de src/)
- AnthropicBackend (herdada de src/)
- ClaudeCLIBackend (herdada de src/)
- HuggingFaceBackend (herdada de src/)
- CodexCLIBackend (movida de src2/ pela F004)
- GeminiCLIBackend (movida de src2/ pela F004)

Estrategia de smoke:
- Backends com SDK leve ou subprocess (LM Studio, Claude CLI, Codex CLI, Gemini CLI):
  instanciar com mocks + chamar generate() para validar fluxo end-to-end.
- Backends com SDK pesado/lazy-loaded (Anthropic, HuggingFace): validar apenas
  presenca da classe + assinatura do metodo generate. Instanciacao envolve
  download de modelo / chave API e nao agrega ao smoke da registry.
- Protocol runtime_checkable: validar via classe fake duck-typed (estrutural).

Encoding ASCII (R-ENC-1, ADR-0013). Usa unittest.mock direto (stdlib).
"""
import inspect
from unittest.mock import MagicMock, patch

import pytest

from src.pipeline.llm_backends import (
    LLMBackend,
    LMStudioBackend,
    AnthropicBackend,
    OpenRouterBackend,
    ClaudeCLIBackend,
    HuggingFaceBackend,
    CodexCLIBackend,
    GeminiCLIBackend,
    _env_max_tokens,
)


@pytest.mark.parametrize("raw,expected", [
    (None, 3000),        # env ausente -> default
    ("4096", 4096),      # valido
    ("abc", 3000),       # nao-numerico -> default
    ("0", 3000),         # nao-positivo -> default
    ("-5", 3000),        # negativo -> default
])
def test_env_max_tokens_fallback(raw, expected):
    """_env_max_tokens nunca derruba o eval: valor invalido/<=0 cai no default."""
    env = {} if raw is None else {"LLM_MAX_TOKENS": raw}
    with patch.dict("os.environ", env, clear=True):
        assert _env_max_tokens() == expected


def _minimal_config(**overrides):
    base = {
        "lm_studio_url": "http://localhost:1234/v1",
        "llm_model": "explicit-model",  # nao-'auto' para curto-circuitar _resolve_lm_studio_model
        "llm_timeout": 120,
    }
    base.update(overrides)
    return base


def test_lm_studio_smoke():
    """LMStudioBackend instanciavel + generate retorna string (mock OpenAI)."""
    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock()]
    mock_resp.choices[0].message.content = "SELECT * WHERE { ?s ?p ?o } LIMIT 1"
    mock_resp.choices[0].message.model_extra = None

    fake_client = MagicMock()
    fake_client.chat.completions.create.return_value = mock_resp

    with patch("openai.OpenAI", return_value=fake_client):
        backend = LMStudioBackend(_minimal_config())
        out = backend.generate("system prompt", "user msg")
        assert isinstance(out, str)
        assert "SELECT" in out


def test_openrouter_smoke():
    """OpenRouterBackend instanciavel + generate retorna string (mock OpenAI).

    Requer OPENROUTER_API_KEY (mockada via env). Valida que a key ausente
    levanta ValueError explicito (sem fallback silencioso).
    """
    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock()]
    mock_resp.choices[0].message.content = "SELECT * WHERE { ?s ?p ?o } LIMIT 1"
    mock_resp.choices[0].message.model_extra = None

    fake_client = MagicMock()
    fake_client.chat.completions.create.return_value = mock_resp

    cfg = _minimal_config(llm_model="qwen/qwen3-235b-a22b")
    with patch("openai.OpenAI", return_value=fake_client), \
         patch.dict("os.environ", {"OPENROUTER_API_KEY": "sk-or-v1-test"}):
        backend = OpenRouterBackend(cfg)
        out = backend.generate("system prompt", "user msg")
        assert isinstance(out, str)
        assert "SELECT" in out


def test_openrouter_requires_api_key():
    """OpenRouterBackend sem OPENROUTER_API_KEY levanta ValueError (sem fallback)."""
    with patch.dict("os.environ", {}, clear=True):
        with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
            OpenRouterBackend(_minimal_config(llm_model="qwen/qwen3-235b-a22b"))


def _or_message(content="", reasoning=None, reasoning_content=None):
    """Monta um message mock controlado (MagicMock auto-cria attrs truthy; aqui
    fixamos os campos lidos pelo fallback de reasoning)."""
    msg = MagicMock()
    msg.content = content
    msg.reasoning_content = reasoning_content
    msg.reasoning = reasoning
    msg.model_extra = {}
    resp = MagicMock()
    resp.choices = [MagicMock()]
    resp.choices[0].message = msg
    resp.choices[0].finish_reason = "stop"
    return resp


def _or_backend(fake_client):
    cfg = _minimal_config(llm_model="z-ai/glm-5.2")
    with patch("openai.OpenAI", return_value=fake_client), \
         patch.dict("os.environ", {"OPENROUTER_API_KEY": "sk-or-v1-test"}):
        return OpenRouterBackend(cfg)


def test_openrouter_reasoning_fallback():
    """content vazio + reasoning presente -> generate devolve o reasoning (glm/qwen 'thinking')."""
    fake_client = MagicMock()
    fake_client.chat.completions.create.return_value = _or_message(
        content="", reasoning="SELECT * WHERE { ?s ?p ?o }"
    )
    out = _or_backend(fake_client).generate("sys", "user")
    assert "SELECT" in out


def test_openrouter_empty_payload_returns_empty_and_warns(caplog):
    """content E reasoning vazios -> retorna '' e LOGA warning (nao silencioso)."""
    fake_client = MagicMock()
    fake_client.chat.completions.create.return_value = _or_message(content="")
    import logging
    with caplog.at_level(logging.WARNING):
        out = _or_backend(fake_client).generate("sys", "user")
    assert out == ""
    assert any("vazios" in r.message or "empty" in r.message.lower()
               for r in caplog.records)


def test_openrouter_retries_on_connection_error_then_succeeds():
    """APIConnectionError no 1o attempt -> retry -> sucesso (backoff mockado)."""
    from openai import APIConnectionError

    fake_client = MagicMock()
    good = _or_message(content="SELECT 1")
    fake_client.chat.completions.create.side_effect = [
        APIConnectionError(request=MagicMock()),
        good,
    ]
    with patch("src.pipeline.llm_backends.time.sleep"):
        out = _or_backend(fake_client).generate("sys", "user")
    assert "SELECT" in out
    assert fake_client.chat.completions.create.call_count == 2


def test_anthropic_class_exists_and_has_generate():
    """AnthropicBackend classe presente com metodo generate(self, system, user_msg)->str.

    Smoke estrutural: nao instancia (anthropic SDK pode nao estar instalado e
    ANTHROPIC_API_KEY pode nao estar setado). Valida que F004 manteve a classe
    no registry consolidado com a assinatura esperada.
    """
    assert callable(getattr(AnthropicBackend, "generate", None))
    sig = inspect.signature(AnthropicBackend.generate)
    params = list(sig.parameters.keys())
    assert params == ["self", "system", "user_msg"], (
        f"AnthropicBackend.generate signature inesperada: {params}"
    )


def test_claude_cli_smoke():
    """ClaudeCLIBackend instanciavel + generate retorna string (mock subprocess)."""
    fake_run = MagicMock(
        stdout="SELECT * WHERE { ?s ?p ?o }",
        stderr="",
        returncode=0,
    )
    with patch("src.pipeline.llm_backends.shutil.which", return_value="/fake/claude"), \
         patch("src.pipeline.llm_backends.subprocess.run", return_value=fake_run):
        backend = ClaudeCLIBackend(_minimal_config())
        out = backend.generate("system", "user")
        assert isinstance(out, str)
        assert "SELECT" in out


def test_huggingface_class_exists_and_has_generate():
    """HuggingFaceBackend classe presente com metodo generate(self, system, user_msg)->str.

    Smoke estrutural: nao instancia (transformers.pipeline tenta baixar modelo
    e o mocking de modulos lazy-loaded e fragil). Valida que F004 manteve a classe
    no registry consolidado com a assinatura esperada.
    """
    assert callable(getattr(HuggingFaceBackend, "generate", None))
    sig = inspect.signature(HuggingFaceBackend.generate)
    params = list(sig.parameters.keys())
    assert params == ["self", "system", "user_msg"], (
        f"HuggingFaceBackend.generate signature inesperada: {params}"
    )


def test_codex_cli_smoke():
    """CodexCLIBackend instanciavel + generate retorna string (mock subprocess + tempfile)."""
    fake_run = MagicMock(stdout="", stderr="", returncode=0)
    captured_output = "SELECT * WHERE { ?s ?p ?o }"

    with patch("src.pipeline.llm_backends.shutil.which", return_value="/fake/codex"), \
         patch("src.pipeline.llm_backends.subprocess.run", return_value=fake_run), \
         patch("builtins.open", create=True) as mock_open, \
         patch("os.unlink"):
        mock_open.return_value.__enter__.return_value.read.return_value = captured_output
        mock_open.return_value.__enter__.return_value.write.return_value = None
        mock_open.return_value.name = "/tmp/fake.txt"

        backend = CodexCLIBackend(_minimal_config(llm_model="gpt-5.5"))
        out = backend.generate("system", "user")
        assert isinstance(out, str)
        assert "SELECT" in out


def test_gemini_cli_smoke():
    """GeminiCLIBackend instanciavel + generate retorna string (mock subprocess)."""
    fake_run = MagicMock(
        stdout="SELECT * WHERE { ?s ?p ?o }",
        stderr="",
        returncode=0,
    )
    with patch("src.pipeline.llm_backends.shutil.which", return_value="/fake/gemini"), \
         patch("src.pipeline.llm_backends.subprocess.run", return_value=fake_run):
        backend = GeminiCLIBackend(_minimal_config(llm_model="gemini-2.0-flash"))
        out = backend.generate("system", "user")
        assert isinstance(out, str)
        assert "SELECT" in out


def test_all_backend_classes_have_generate_method():
    """As 6 classes do registry tem o metodo `generate` com assinatura compativel
    com o LLMBackend Protocol (self, system: str, user_msg: str) -> str."""
    classes = [
        LMStudioBackend,
        AnthropicBackend,
        OpenRouterBackend,
        ClaudeCLIBackend,
        HuggingFaceBackend,
        CodexCLIBackend,
        GeminiCLIBackend,
    ]
    for cls in classes:
        assert callable(getattr(cls, "generate", None)), f"{cls.__name__} sem generate"
        sig = inspect.signature(cls.generate)
        params = list(sig.parameters.keys())
        assert params == ["self", "system", "user_msg"], (
            f"{cls.__name__}.generate: {params} != [self, system, user_msg]"
        )


def test_protocol_runtime_checkable_works():
    """LLMBackend decorado com @runtime_checkable aceita isinstance() via tipagem estrutural.

    Valida o decorator (RF-01/D-01) usando uma classe duck-typed que apenas declara
    o metodo generate. Tambem valida que uma classe SEM generate falha o isinstance.
    Este teste e essencial: se runtime_checkable for removido acidentalmente, esta
    suite quebra.
    """

    class FakeBackend:
        def generate(self, system: str, user_msg: str) -> str:
            return "fake response"

    class NotABackend:
        def some_other_method(self):
            pass

    assert isinstance(FakeBackend(), LLMBackend), (
        "FakeBackend com .generate() deveria satisfazer LLMBackend Protocol"
    )
    assert not isinstance(NotABackend(), LLMBackend), (
        "NotABackend sem .generate() NAO deveria satisfazer LLMBackend Protocol"
    )
