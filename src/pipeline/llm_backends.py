"""Backends de LLM: registry unificado pos-Feature 004.

Contem o Protocol LLMBackend (formaliza contrato comum) + 7 backends concretos:
LM Studio, Anthropic, Claude CLI, HuggingFace (originais de src/), Codex CLI, Gemini CLI
(movidos de src2/ pela F004) e OpenRouter (cloud OpenAI-compatible).
A factory `create_backend(config, name=None)` consolida
o acesso e levanta ValueError para backends desconhecidos (contrato D1 da F003).
"""
import logging
import os
import shutil
import subprocess
import time
from typing import Protocol, runtime_checkable

logger = logging.getLogger(__name__)


def _env_max_tokens(default=3000):
    """Le LLM_MAX_TOKENS do ambiente com fallback se malformado.

    Env var nao-numerica OU nao-positiva nao deve derrubar uma avaliacao inteira:
    loga e usa o default (int literal, nunca re-parseado). Centraliza o parse
    usado por LMStudio/OpenRouter/HuggingFace.
    """
    raw = os.getenv("LLM_MAX_TOKENS")
    if raw is None:
        return default
    try:
        val = int(raw)
        if val <= 0:
            raise ValueError("nao-positivo")
        return val
    except (ValueError, TypeError):
        logger.warning("LLM_MAX_TOKENS invalido (%r); usando %s.", raw, default)
        return default


@runtime_checkable
class LLMBackend(Protocol):
    """Contrato comum dos backends LLM (Feature 004, AD-02 do target_architecture).

    Toda classe de backend implementa este Protocol implicitamente via tipagem
    estrutural (PEP 544). O decorator @runtime_checkable habilita
    `isinstance(backend, LLMBackend)` em testes e checagens defensivas.

    Falhas durante `generate` (timeout, erro de rede, CLI ausente) propagam como
    excecao qualquer; o caller (pipeline.generate_sparql) converte em LLMConnectionError.
    """

    def generate(self, system: str, user_msg: str) -> str:
        """Gera texto livre dado prompt de sistema + mensagem do usuario."""
        ...


def _resolve_lm_studio_model(base_url: str, requested: str) -> str:
    """If requested is 'auto' or empty, return the first non-embedding model
    currently loaded in LM Studio. Otherwise return requested as-is."""
    if requested and requested.lower() != "auto":
        return requested
    try:
        import requests as _req
        resp = _req.get(f"{base_url}/models", timeout=5)
        resp.raise_for_status()
        models = resp.json().get("data", [])
        for m in models:
            mid = m.get("id", "")
            if "embed" not in mid.lower():
                logger.info("LM Studio auto-selected model: %s", mid)
                return mid
    except Exception as e:
        logger.warning("Could not auto-detect LM Studio model: %s", e)
    return requested or "auto"


class LMStudioBackend:
    """Backend para LM Studio via API OpenAI-compatible."""

    def __init__(self, config):
        from openai import OpenAI

        base_url = config["lm_studio_url"]
        self.client = OpenAI(
            base_url=base_url,
            api_key="lm-studio",
            timeout=config.get("llm_timeout", 120.0),
        )
        self.model = _resolve_lm_studio_model(base_url, config["llm_model"])

    def generate(self, system: str, user_msg: str) -> str:
        from openai import APITimeoutError, APIConnectionError

        # Modelos de raciocinio (Nemotron, o1-like) consomem tokens em reasoning_content
        # antes de emitir content. Permite override via env var.
        max_tokens = _env_max_tokens()

        for attempt in range(3):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user_msg},
                    ],
                    temperature=0.1,
                    max_tokens=max_tokens,
                    extra_body={"thinking": {"type": "disabled"}},
                )
                msg = response.choices[0].message
                content = msg.content or ""
                # Modelos de raciocinio (Nemotron, o1-like) retornam content vazio
                # e colocam o output em reasoning_content. O SDK OpenAI v2 guarda
                # campos extras em model_extra, nao como atributos diretos.
                if not content.strip():
                    reasoning = (
                        getattr(msg, "reasoning_content", None)
                        or (getattr(msg, "model_extra", None) or {}).get("reasoning_content", "")
                    ) or ""
                    if reasoning:
                        content = reasoning
                return content
            except APIConnectionError:
                if attempt < 2:
                    time.sleep(2 ** (attempt + 1))
                    continue
                raise
            except APITimeoutError:
                if attempt < 2:
                    time.sleep(2 ** (attempt + 1))
                    continue
                raise


class OpenRouterBackend:
    """Backend para modelos via OpenRouter (endpoint OpenAI-compatible).

    OpenRouter (https://openrouter.ai) expoe um unico endpoint OpenAI-compatible
    para centenas de modelos hospedados (Qwen, Llama, Mistral, etc.). Difere do
    LMStudioBackend (local, api_key fixo 'lm-studio'): exige chave real em
    OPENROUTER_API_KEY. A chave de OpenRouter tem prefixo 'sk-or-v1-'.

    ATENCAO REPRODUTIBILIDADE: modelo servido pela OpenRouter pode trocar de
    versao/provider sem aviso (nao ha snapshot fixo como nas ontologias). Para o
    paper, registrar o id exato (ex. 'z-ai/glm-5.2') + data da rodada em
    env_capture. Modelo cloud = custo por chamada + dependencia de rede.
    """

    def __init__(self, config):
        from openai import OpenAI

        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError(
                "OPENROUTER_API_KEY not set. Export it or add to .env file. "
                "Nunca commitar a chave."
            )
        base_url = config.get("openrouter_url", "https://openrouter.ai/api/v1")
        # Headers de atribuicao opcionais recomendados pela OpenRouter (rankings).
        default_headers = {
            "HTTP-Referer": config.get(
                "openrouter_referer", "https://github.com/biosparql-nl"
            ),
            "X-Title": config.get("openrouter_title", "BioSPARQL-NL"),
        }
        self.client = OpenAI(
            base_url=base_url,
            api_key=api_key,
            timeout=config.get("llm_timeout", 120.0),
            default_headers=default_headers,
        )
        self.model = config["llm_model"]

    def generate(self, system: str, user_msg: str) -> str:
        from openai import APITimeoutError, APIConnectionError, RateLimitError

        max_tokens = _env_max_tokens()

        for attempt in range(3):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user_msg},
                    ],
                    temperature=0.1,
                    max_tokens=max_tokens,
                )
                msg = response.choices[0].message
                content = msg.content or ""
                # Modelos de raciocinio (qwen3/glm 'thinking') podem emitir o output
                # em reasoning/reasoning_content quando content vem vazio.
                if not content.strip():
                    extra = getattr(msg, "model_extra", None) or {}
                    reasoning = (
                        getattr(msg, "reasoning_content", None)
                        or getattr(msg, "reasoning", None)
                        or extra.get("reasoning_content", "")
                        or extra.get("reasoning", "")
                    ) or ""
                    if reasoning:
                        content = reasoning
                # Sinaliza payload vazio: senao o parser SPARQL falha com erro opaco,
                # mascarando que a chamada cloud devolveu nada (cota/filtro/erro do provedor).
                if not content.strip():
                    logger.warning(
                        "OpenRouter (%s) devolveu content E reasoning vazios "
                        "(finish_reason=%s); downstream vai falhar no parse.",
                        self.model,
                        getattr(response.choices[0], "finish_reason", "?"),
                    )
                return content
            # RateLimitError (429): OpenRouter limita sob carga sustentada (visto no
            # eval). Backoff maior que erros de conexao/timeout. Erros estruturais
            # (Authentication/BadRequest por id de modelo errado) propagam crus de
            # proposito -> nao mascarar como connection error com retry inutil.
            except (APIConnectionError, APITimeoutError, RateLimitError) as e:
                if attempt < 2:
                    base = 5 if isinstance(e, RateLimitError) else 2
                    time.sleep(base ** (attempt + 1))
                    continue
                raise


class AnthropicBackend:
    """Backend para Claude via Anthropic SDK."""

    def __init__(self, config):
        import anthropic

        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY not set. Export it or add to .env file."
            )
        self.client = anthropic.Anthropic(
            api_key=api_key,
            timeout=config.get("llm_timeout", 120.0),
        )
        self.model = config["llm_model"]

    def generate(self, system: str, user_msg: str) -> str:
        for attempt in range(3):
            try:
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=1000,
                    temperature=0.1,
                    system=system,
                    messages=[{"role": "user", "content": user_msg}],
                )
                return response.content[0].text
            except Exception as e:
                if attempt < 2 and "overloaded" in str(e).lower():
                    time.sleep(2 ** (attempt + 1))
                    continue
                raise


class ClaudeCLIBackend:
    """Backend para Claude via `claude` CLI em modo --print.

    Reutiliza a sessao OAuth do Claude Code ja autenticada no browser — nao
    precisa de ANTHROPIC_API_KEY. Isolamos o benchmark assim:
    - cwd: diretorio temporario fora de proj1 (evita auto-discovery de CLAUDE.md)
    - --system-prompt: substitui o prompt padrao do Claude Code
    - --disable-slash-commands: desabilita skills
    - stdin: user_msg passado via input (evita limites de arg no Windows)
    """

    def __init__(self, config):
        # No Windows o npm gera claude.cmd; resolver para o executavel real
        self.cli_path = shutil.which("claude.cmd") or shutil.which("claude")
        if self.cli_path is None:
            raise RuntimeError("claude CLI not found in PATH")
        self.model = config.get("llm_model", "sonnet")
        self.timeout = int(config.get("llm_timeout", 300))
        self.max_budget = config.get("max_budget_usd")
        self.workdir = os.path.expanduser("~/.biosparql-bench-workdir")
        os.makedirs(self.workdir, exist_ok=True)

    def generate(self, system: str, user_msg: str) -> str:
        cmd = [
            self.cli_path,
            "--print",
            "--model", self.model,
            "--system-prompt", system,
            "--output-format", "text",
            "--input-format", "text",
            "--disable-slash-commands",
        ]
        if self.max_budget is not None:
            cmd += ["--max-budget-usd", str(self.max_budget)]

        try:
            result = subprocess.run(
                cmd,
                input=user_msg,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout,
                check=False,
                cwd=self.workdir,
            )
        except subprocess.TimeoutExpired as e:
            raise RuntimeError(f"claude CLI timeout after {self.timeout}s") from e

        if result.returncode != 0:
            err = (result.stderr or "").strip()[:500]
            raise RuntimeError(f"claude CLI failed (code {result.returncode}): {err}")
        return result.stdout


class CodexCLIBackend:
    """Backend para ChatGPT/Codex via `codex exec` CLI.

    Usa --output-last-message para extrair apenas a resposta (sem metadados).
    Reutiliza a sessao OAuth do ChatGPT ja autenticada via `codex login`.
    """

    def __init__(self, config):
        # No Windows o npm gera codex.cmd; resolver para o executavel real
        self.cli_path = shutil.which("codex.cmd") or shutil.which("codex")
        if self.cli_path is None:
            raise RuntimeError("codex CLI not found in PATH")
        self.model = config.get("llm_model", "gpt-5.5")
        self.timeout = int(config.get("llm_timeout", 180))
        self.workdir = os.path.expanduser("~/.biosparql-bench-workdir")
        os.makedirs(self.workdir, exist_ok=True)

    def generate(self, system: str, user_msg: str) -> str:
        import tempfile
        import re

        # Codex (gpt-5.5) tende a ser conversacional - usar role-play forte
        combined = (
            "You are a SPARQL query generator. You MUST respond with ONLY the SPARQL query "
            "and nothing else. Start with PREFIX or SELECT. End with the closing }. "
            "Do not add explanations, do not greet, do not ask questions, do not use markdown. "
            "If you write any non-SPARQL text the system will reject your output.\n\n"
            f"--- CONTEXT ---\n{system}\n\n--- TASK ---\n{user_msg}\n\n"
            "Output the complete SPARQL query now:"
        )

        with tempfile.NamedTemporaryFile(
            mode="w", delete=False, suffix=".txt", encoding="utf-8"
        ) as tf:
            output_file = tf.name

        try:
            cmd = [
                self.cli_path, "exec",
                "--skip-git-repo-check",
                "--ephemeral",
                "--sandbox", "read-only",
                "--color", "never",
                "--output-last-message", output_file,
                "-C", self.workdir,
                "-m", self.model,
                combined,
            ]
            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=self.timeout,
                    check=False,
                )
            except subprocess.TimeoutExpired as e:
                raise RuntimeError(f"codex CLI timeout after {self.timeout}s") from e

            if result.returncode != 0:
                err = (result.stderr or "").strip()[:500]
                raise RuntimeError(
                    f"codex CLI failed (code {result.returncode}): {err}"
                )

            with open(output_file, encoding="utf-8") as f:
                raw = f.read()
        finally:
            try:
                os.unlink(output_file)
            except OSError:
                pass

        return self._extract_sparql_aggressive(raw)

    @staticmethod
    def _extract_sparql_aggressive(raw: str) -> str:
        """Extrai SPARQL de resposta conversacional do Codex.

        Estrategia:
        1. Markdown fence (```sparql ou ```)
        2. Bloco contiguo iniciando com PREFIX/SELECT/CONSTRUCT/DESCRIBE/ASK
           ate ultima '}' equilibrada
        """
        import re

        # 1. Markdown fences
        if "```sparql" in raw:
            inner = raw.split("```sparql", 1)[1].split("```", 1)[0]
            if inner.strip():
                return inner.strip()
        if "```" in raw:
            inner = raw.split("```", 1)[1].split("```", 1)[0]
            if inner.strip() and re.search(r"\b(SELECT|ASK|CONSTRUCT|DESCRIBE|PREFIX)\b", inner, re.IGNORECASE):
                return inner.strip()

        # 2. Localizar inicio do SPARQL
        m = re.search(r"\b(PREFIX\s+\w+\s*:|SELECT\s|ASK\s|CONSTRUCT\s|DESCRIBE\s)", raw, re.IGNORECASE)
        if not m:
            return raw.strip()
        start = m.start()

        # 3. Coletar linhas que parecem SPARQL ate detectar texto conversacional
        sparql_keywords = re.compile(
            r"^\s*(PREFIX|SELECT|ASK|CONSTRUCT|DESCRIBE|WHERE|FILTER|OPTIONAL|GRAPH|"
            r"BIND|UNION|MINUS|GROUP|HAVING|ORDER|LIMIT|OFFSET|VALUES|SERVICE|"
            r"\?|\}|\{|\#|\<|\".*?\"|\.|\;)",
            re.IGNORECASE,
        )
        lines = raw[start:].splitlines()
        out_lines = []
        depth = 0
        for ln in lines:
            stripped = ln.strip()
            # Linha em branco e ok
            if not stripped:
                out_lines.append(ln)
                continue
            # Detecta linha conversacional (frase em pt/en sem sintaxe SPARQL)
            if depth == 0 and not sparql_keywords.match(stripped) and re.match(r"^[A-Za-zÀ-ÿ]+\s+[A-Za-zÀ-ÿ]", stripped):
                # Provavel texto conversacional - parar
                break
            out_lines.append(ln)
            depth += stripped.count("{") - stripped.count("}")
            # Se equilibrou e ja teve abertura, encerra
            if depth == 0 and "}" in stripped and any("{" in l for l in out_lines):
                break
        return "\n".join(out_lines).strip()


class GeminiCLIBackend:
    """Backend para Gemini via `gemini -p` CLI em modo headless."""

    def __init__(self, config):
        self.cli_path = shutil.which("gemini.cmd") or shutil.which("gemini")
        if self.cli_path is None:
            raise RuntimeError("gemini CLI not found in PATH")
        self.model = config.get("llm_model")  # opcional - usa default do CLI se None
        self.timeout = int(config.get("llm_timeout", 180))
        self.workdir = os.path.expanduser("~/.biosparql-bench-workdir")
        os.makedirs(self.workdir, exist_ok=True)

    def generate(self, system: str, user_msg: str) -> str:
        # Gemini nao tem --system-prompt: combina em um unico prompt
        combined = f"{system}\n\n{user_msg}"

        cmd = [self.cli_path, "-p", combined, "--skip-trust", "--approval-mode", "plan"]
        if self.model:
            cmd += ["-m", self.model]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout,
                check=False,
                cwd=self.workdir,
            )
        except subprocess.TimeoutExpired as e:
            raise RuntimeError(f"gemini CLI timeout after {self.timeout}s") from e

        if result.returncode != 0:
            err = (result.stderr or "").strip()[:500]
            raise RuntimeError(
                f"gemini CLI failed (code {result.returncode}): {err}"
            )
        return result.stdout


class HuggingFaceBackend:
    """Backend para modelos HuggingFace locais via transformers pipeline.

    Suporta dois modos:
    - GPT-2 style (BioMedLM, BioGPT): text continuation, sem chat template
    - Instruct (config["hf_instruct"]=True): usa apply_chat_template
    """

    def __init__(self, config):
        from transformers import pipeline as hf_pipeline

        model_id = config["llm_model"]
        self.is_instruct = config.get("hf_instruct", False)
        self.max_tokens = _env_max_tokens(512)
        offload_folder = config.get(
            "hf_offload_folder",
            os.path.expanduser("~/.biosparql-hf-offload"),
        )
        os.makedirs(offload_folder, exist_ok=True)
        logger.info("Carregando modelo HuggingFace: %s", model_id)
        self.pipe = hf_pipeline(
            "text-generation",
            model=model_id,
            device_map="auto",
            dtype="auto",
            model_kwargs={"offload_folder": offload_folder},
        )
        self.tokenizer = self.pipe.tokenizer

    def generate(self, system: str, user_msg: str) -> str:
        if self.is_instruct and hasattr(self.tokenizer, "apply_chat_template"):
            messages = [
                {"role": "system", "content": system},
                {"role": "user", "content": user_msg},
            ]
            prompt = self.tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
        else:
            # GPT-2 style: text continuation sem roles
            prompt = f"{system}\n\nQuestion: {user_msg}\n\nSPARQL query:"

        result = self.pipe(
            prompt,
            max_new_tokens=self.max_tokens,
            temperature=0.1,
            do_sample=True,
            return_full_text=False,
        )
        return result[0]["generated_text"]


class FallbackLLMBackend:
    """Wrapper: tenta o primario; em caso de qualquer excecao, delega ao fallback.

    Util para combinar API remota (rapida, ocasionalmente offline) com modelo local
    (sempre disponivel). Ex.: BACKEND=anthropic FALLBACK_BACKEND=lm_studio.
    """

    def __init__(self, primary, fallback):
        self.primary = primary
        self.fallback = fallback

    def generate(self, system: str, user_msg: str) -> str:
        try:
            return self.primary.generate(system, user_msg)
        except Exception as e:
            logger.warning(
                "Primary backend %s failed (%s: %s); falling back to %s",
                type(self.primary).__name__,
                type(e).__name__,
                str(e)[:200],
                type(self.fallback).__name__,
            )
            return self.fallback.generate(system, user_msg)


def create_backend(config, name=None):
    """Factory consolidada: cria o backend apropriado (Feature 004 - registry unificado).

    Precedencia para resolver qual backend instanciar:
        1. parametro `name` (se fornecido, vence sobre config["backend"])
        2. config["backend"]
        3. env var BACKEND
        4. default "lm_studio"

    Os backends conhecidos: lm_studio, anthropic, openrouter, claude_cli,
    huggingface, codex_cli, gemini_cli. Qualquer outro valor levanta ValueError
    (contrato D1 da F003, preservado).

    Suporte a fallback: se config["fallback_backend"] ou env FALLBACK_BACKEND
    estiver presente E diferente do primario, o retorno e um FallbackLLMBackend
    embrulhando primario + fallback (recursivo via `name=fallback_name`).

    Assinatura: F004 adota (config, name=None) em vez de (name, config) sugerida
    pelo AD-02 do target_architecture.md. A inversao preserva compatibilidade
    com os call-sites posicionais existentes (create_backend(my_config)) sem
    refactor. Documentada como divergencia consciente no requirements RN-05.
    """
    backend_type = name or config.get("backend") or os.getenv("BACKEND", "lm_studio")

    def _instantiate(bt):
        if bt == "lm_studio":
            return LMStudioBackend(config)
        if bt == "claude_cli":
            return ClaudeCLIBackend(config)
        if bt == "anthropic":
            return AnthropicBackend(config)
        if bt == "openrouter":
            return OpenRouterBackend(config)
        if bt == "huggingface":
            return HuggingFaceBackend(config)
        if bt == "codex_cli":
            return CodexCLIBackend(config)
        if bt == "gemini_cli":
            return GeminiCLIBackend(config)
        raise ValueError(f"Unknown backend: {bt}")

    primary = _instantiate(backend_type)

    # Fallback opcional: so quando `name` nao foi explicitado (evita loop em sub-create)
    if name is None:
        fb_name = config.get("fallback_backend") or os.getenv("FALLBACK_BACKEND")
        if fb_name and fb_name != backend_type:
            fallback = _instantiate(fb_name)
            return FallbackLLMBackend(primary, fallback)

    return primary


