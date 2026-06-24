"""Pipeline completo: Pergunta NL -> SPARQL -> Validacao -> Execucao -> Resposta."""
import json
import logging
import os
import time

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from SPARQLWrapper import SPARQLWrapper, JSON

from src.exceptions import LLMConnectionError, FusekiConnectionError
from src.pipeline.entity_linker import EntityLinker
from src.pipeline.llm_backends import create_backend
from src.pipeline.sparql_validator import SchemaValidator
from src.t2.verbalizer import FeedbackVerbalizer

logger = logging.getLogger(__name__)

# Limite do cache de explicacoes semanticas (evita crescimento ilimitado em API/batch).
_SEMANTIC_CACHE_MAX = 1024
# Sentinela de cache-miss: distingue "ausente" de um valor cacheado None (curto-circuito).
_CACHE_MISS = object()


class BioSPARQLPipeline:
    def __init__(self, config=None, backend_factory=None):
        """Pipeline NL -> SPARQL consolidado (Feature 003 + Feature 004 - registry unificado).

        Args:
            config: dict de configuracao do pipeline (endpoint, llm_model, etc.).
            backend_factory: callable compativel com create_backend(config) -> backend.
                Default: src.pipeline.llm_backends.create_backend, que pos-F004 cobre
                os 6 backends do registry unificado (lm_studio, anthropic, claude_cli,
                huggingface, codex_cli, gemini_cli).

        Pos-F004, `backend_factory` deixa de ser necessario para acessar CLI backends
        (Codex/Gemini agora estao em src/pipeline/llm_backends.py). O parametro fica
        como ponto de injecao para testes (cf. tests/unit/test_backend_factory.py) ou
        ponto de extensao para usuarios externos que queiram registrar backends customizados.

        Contrato D1 (RN-02, resolucao Sessao /reversa-doubt 2026-05-12, opcao a):
        quando config['backend'] e um backend desconhecido pelo factory passado,
        ValueError("Unknown backend: ...") e levantado intencionalmente. Documentado
        na docstring de `src.pipeline.llm_backends.create_backend`.
        """
        # Permite sobrescrever via env var (util para trocar sem editar codigo)
        default_model = os.getenv("LLM_MODEL", "auto")
        try:
            default_llm_timeout = float(os.getenv("LLM_TIMEOUT", "300"))
        except ValueError:
            logger.warning("LLM_TIMEOUT invalido, usando 300s")
            default_llm_timeout = 300.0
        self.config = config or {
            "endpoint": "http://localhost:3030/biomedical/sparql",
            "lm_studio_url": "http://localhost:1234/v1",
            "llm_model": default_model,
            "max_retries": 2,
            "top_k_examples": 3,
            "llm_timeout": default_llm_timeout,
            "fuseki_timeout": 30,
        }
        logger.info(
            f"Pipeline: modelo={self.config['llm_model']} "
            f"timeout={self.config['llm_timeout']}s"
        )

        # LLM backend via Dependency Injection: usa backend_factory ou default de src.
        # Pos-F004 (registry unificado), o factory default cobre os 6 backends conhecidos
        # (lm_studio, anthropic, claude_cli, huggingface, codex_cli, gemini_cli). Para
        # backend desconhecido, ValueError e propagado intencionalmente (contrato D1).
        factory = backend_factory or create_backend
        logger.info(
            f"BioSPARQLPipeline using backend_factory={factory.__module__}.{factory.__name__}"
        )
        self.backend = factory(self.config)

        # Entity linker (graceful fallback se scispaCy falhar)
        try:
            self.entity_linker = EntityLinker(self.config["endpoint"])
        except Exception as e:
            logger.warning(f"Entity linker disabled: {e}")
            self.entity_linker = None

        # FAISS index (graceful fallback se corrompido)
        try:
            self.index = faiss.read_index("data/gold_standard/questions.index")
            with open("data/gold_standard/questions.json", encoding="utf-8") as f:
                self.examples = json.load(f)
        except Exception as e:
            logger.warning(f"FAISS index unavailable, using zero-shot: {e}")
            self.index = None
            self.examples = []

        # Schema (graceful fallback se ausente)
        try:
            with open("data/schemas.json", encoding="utf-8") as f:
                self.schemas = json.load(f)
        except Exception as e:
            logger.warning(f"Schemas unavailable: {e}")
            self.schemas = {}

        # Validator (T2: urn:inferred entra na whitelist quando enable_t2)
        _extra_graphs = {"urn:inferred"} if self.config.get("enable_t2") else None
        self.validator = SchemaValidator(extra_graphs=_extra_graphs)

        # T2: verbalizer do loop semantico (Componente D); None quando T2 off
        self.verbalizer = FeedbackVerbalizer() if self.config.get("enable_t2") else None

        # T2 (F007): checker DL HermiT (Componente C) no loop vivo. Gate SEPARADO de
        # enable_t2 -> default off mantem o comportamento medido (so retry hint)
        # byte-identico. So liga se snapshots de ontologia + lib/robot.jar existem.
        self.checker = None
        self._semantic_cache = {}
        self._semantic_tbox = []
        # Telemetria auditavel do checker no laco (substancia o claim "0 inconsistencias"):
        # quantas checagens DL efetivamente rodaram e quantas acusaram inconsistencia.
        self._semantic_stats = {"ran": 0, "inconsistent": 0}
        if self.config.get("enable_t2") and self.config.get("enable_semantic_check"):
            self._init_semantic_checker()

        # Embedder (carregado lazy)
        self._embedder = None

    @property
    def embedder(self):
        if self._embedder is None:
            self._embedder = SentenceTransformer("all-MiniLM-L6-v2")
        return self._embedder

    def retrieve_examples(self, question: str, top_k: int = 3, exclude_id: str = None) -> list:
        """Busca exemplos similares via FAISS. Fallback: lista vazia.

        exclude_id: filtra a propria questao do retrieval (anti data-leak na avaliacao).
        """
        if self.index is None or not self.examples:
            return []
        # Buscar top_k+1 para sobrar caso exclude_id remova um
        k_search = top_k + (1 if exclude_id else 0)
        q_emb = self.embedder.encode([question], normalize_embeddings=True)
        D, I = self.index.search(q_emb.astype(np.float32), k=k_search)
        results = [self.examples[i] for i in I[0] if i < len(self.examples)]
        if exclude_id:
            results = [r for r in results if r.get("id") != exclude_id]
        return results[:top_k]

    def build_prompt(self, question: str, examples: list, feedback: str = None):
        """Monta prompt com entidades resolvidas + exemplos + schema."""
        # Entity linking (desabilitavel via ablacao)
        entity_context = ""
        if self.entity_linker and not self.config.get("disable_ner"):
            entities = self.entity_linker.extract_entities(question)
            entity_context = self.entity_linker.format_for_prompt(entities)

        # Schema resumido (desabilitavel via ablacao)
        schema_text = ""
        if not self.config.get("disable_schema"):
            schema_text = "## Schemas dos grafos disponiveis:\n\n"
            for name, schema in self.schemas.items():
                # Feature 002 (AD-08, Q-MASTER-09): formato B exclusivo
                # cada item tem 'class.value' (ou 'pred.value') + 'count.value'.
                raw_classes = schema.get("classes", [])[:10]
                classes = [c["class"]["value"].split("/")[-1] for c in raw_classes]
                raw_preds = schema.get("predicates", [])[:15]
                preds = [p["pred"]["value"].split("/")[-1] for p in raw_preds]
                schema_text += f"### {name}\n"
                schema_text += f"Classes principais: {', '.join(classes)}\n"
                schema_text += f"Predicados: {', '.join(preds)}\n\n"

        # Exemplos few-shot
        examples_text = "## Exemplos de perguntas e queries SPARQL:\n\n"
        for ex in examples:
            examples_text += f"Pergunta: {ex['question_en']}\n"
            examples_text += f"```sparql\n{ex['sparql'].strip()}\n```\n\n"

        # T2 (medido): injetar urn:inferred no system prompt degradou o upper bound
        # (-15,4pp, 9 regressoes vs 1 recuperacao) porque desviava joins de urn:hpoa.
        # Decisao baseada em evidencia: T2 NAO altera o prompt inicial; atua apenas
        # como retry em 0-resultados (semantic_hint), onde so pode recuperar.
        system = f"""Especialista SPARQL em ontologias biomedicas. Gere UMA query SPARQL valida.

GRAFOS: <urn:doid>=Disease Ontology | <urn:hpo>=HPO fenotipos | <urn:hpoa>=anotacoes doenca->fenotipo
PREFIXOS: PREFIX rdfs:<http://www.w3.org/2000/01/rdf-schema#> PREFIX obo:<http://purl.obolibrary.org/obo/> PREFIX oboInOwl:<http://www.geneontology.org/formats/oboInOwl#> PREFIX hpoa:<https://github.com/cass78/biosparql-nl/ns/hpoa#>
IDIOMA: Labels em INGLES. Traduza termos PT->EN nos FILTER (febre->fever, dor->pain, hipertensao->hypertension).

REGRAS:
1. Use GRAPH <urn:...> em todo triple pattern.
2. Para filtrar por nome use rdfs:label e FILTER(CONTAINS(LCASE(?label), <termo da pergunta em ingles>)). Substitua pelo termo real da pergunta - nunca use o nome de um placeholder literalmente.
3. DOID<->HPOA join DIRETO (hpoa:source_id ja usa a convencao do DOID, MIM:/ORDO:): GRAPH <urn:doid> {{ ?d oboInOwl:hasDbXref ?x . FILTER(STRSTARTS(STR(?x),"MIM:")) }} GRAPH <urn:hpoa> {{ ?a hpoa:source_id ?x }} -- sem BIND/REPLACE.
4. has_phenotype/source_id/rdfs:label de doencas so em <urn:hpoa>; rdfs:label de fenotipos em <urn:hpo>.
5. GROUP BY inclui todas variaveis nao-agregadas.
6. Retorne APENAS a query SPARQL.

{entity_context}

{schema_text}

{examples_text}"""

        user_msg = f"Pergunta: {question}"
        if feedback:
            user_msg += f"\n\n{feedback}"
        return system, user_msg

    # Prefixos conhecidos injetados automaticamente se usados mas nao declarados.
    KNOWN_PREFIXES = {
        "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
        "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
        "xsd": "http://www.w3.org/2001/XMLSchema#",
        "owl": "http://www.w3.org/2002/07/owl#",
        "obo": "http://purl.obolibrary.org/obo/",
        "oboInOwl": "http://www.geneontology.org/formats/oboInOwl#",
        "hpoa": "https://github.com/cass78/biosparql-nl/ns/hpoa#",
        "skos": "http://www.w3.org/2004/02/skos/core#",
        "dc": "http://purl.org/dc/elements/1.1/",
    }

    @staticmethod
    def _extract_sparql(raw: str) -> str:
        """Extrai SPARQL de resposta markdown ou texto puro."""
        if "```sparql" in raw:
            return raw.split("```sparql")[1].split("```")[0].strip()
        elif "```" in raw:
            return raw.split("```")[1].split("```")[0].strip()
        return raw.strip()

    @classmethod
    def _fix_common_errors(cls, query: str) -> str:
        """Canonicaliza declaracoes PREFIX e remove pseudo-keywords alucinadas.

        Seguro e reversivel:
        1. Remove blocos DECLARE { ... } (mantendo linhas PREFIX de dentro)
        2. Remove linhas soltas com pseudo-keywords (DECLARE, IMPORT, USE, NAMESPACE)
        3. Substitui qualquer URI declarada para prefixo conhecido pela canonical
        """
        import re

        # 1. Remover blocos "DECLARE { ... }" mas preservar as linhas PREFIX internas.
        #    Padrao: "DECLARE" [opcional { ou (] ... ate' o } ou ) de fechamento.
        pseudo_block_re = re.compile(
            r"DECLARE\s*[\{\(]([^\}\)]*)[\}\)]",
            flags=re.IGNORECASE | re.DOTALL,
        )
        def _block_replacer(m):
            inner = m.group(1)
            # Extrair linhas PREFIX do interior, limpar ; finais
            prefixes = []
            for line in inner.splitlines():
                line = line.strip().rstrip(";").strip()
                if line.upper().startswith("PREFIX "):
                    prefixes.append(line)
            return "\n".join(prefixes)
        query = pseudo_block_re.sub(_block_replacer, query)

        # 2. Remover linhas soltas com pseudo-keywords (nao em blocos)
        pseudo_keywords = ["DECLARE", "IMPORT", "USE ", "NAMESPACE"]
        cleaned_lines = []
        for line in query.splitlines():
            stripped = line.strip()
            if any(stripped.upper().startswith(kw) for kw in pseudo_keywords):
                continue
            cleaned_lines.append(line)
        query = "\n".join(cleaned_lines)

        # 3. Canonicalizar URIs de prefixos conhecidos
        for alias, canonical in cls.KNOWN_PREFIXES.items():
            pattern = rf"PREFIX\s+{re.escape(alias)}\s*:\s*<[^>]+>"
            replacement = f"PREFIX {alias}: <{canonical}>"
            query = re.sub(pattern, replacement, query, flags=re.IGNORECASE)

        # 4a. Corrigir "oboInOwl#localname" -> "oboInOwl:localname" no corpo da query
        #    (NAO aplica dentro de URIs <...>, pois oboInOwl# e' parte valida da URI base)
        query = re.sub(r"oboInOwl#([A-Za-z]\w*)", r"oboInOwl:\1", query)

        # 4b. Corrigir "pred = ?var" -> "pred ?var" (= nao e operador de tripla em SPARQL)
        query = re.sub(r"(hpoa:\w+|oboInOwl:\w+|rdfs:\w+)\s*=\s*(\?\w+)", r"\1 \2", query)

        # 4. Remover declaracoes PREFIX erroneas usando URNs de grafo como namespace
        #    ex: "PREFIX doid: <urn:doid>" ou "PREFIX hpoa: <urn:hpoa>"
        query = re.sub(
            r"PREFIX\s+(?:doid|hpo|hpoa)\s*:\s*<urn:[^>]+>\s*\n?",
            "",
            query,
            flags=re.IGNORECASE,
        )

        # 5. Corrigir URIs de grafo abreviadas geradas pelo modelo
        #    GRAPH <doid> -> GRAPH <urn:doid>  etc.
        graph_fixes = {
            r"GRAPH\s+<doid>":  "GRAPH <urn:doid>",
            r"GRAPH\s+<hpo>":   "GRAPH <urn:hpo>",
            r"GRAPH\s+<hpoa>":  "GRAPH <urn:hpoa>",
            # prefixo com alias: GRAPH doid: -> GRAPH <urn:doid>
            r"GRAPH\s+doid:":   "GRAPH <urn:doid>",
            r"GRAPH\s+hpo:":    "GRAPH <urn:hpo>",
            r"GRAPH\s+hpoa:":   "GRAPH <urn:hpoa>",
        }
        for pattern, replacement in graph_fixes.items():
            query = re.sub(pattern, replacement, query, flags=re.IGNORECASE)

        # 6. Remover asserções de tipo hallucinated: "?x a doid:Disease" / "?x a hpo:*"
        #    No triplestore desse projeto, doid: e hpo: nao sao prefixos validos.
        #    Remove a linha inteira que usa esses prefixos como tipo rdf:type.
        query = re.sub(
            r"[ \t]*\?[\w]+ a (?:doid|hpo):[A-Za-z]+\s*[;.]\s*\n?",
            "",
            query,
        )
        # Substitui referencias restantes a doid:Disease pelo URI raiz correto
        query = re.sub(r"\bdoid:Disease\b", "obo:DOID_4", query)
        # Substitui hpo:HumanPhenotype pelo URI raiz de fenotipos
        query = re.sub(r"\bhpo:HumanPhenotype\b", "obo:HP_0000118", query)

        # 7. Mover FILTERs que aparecem APOS o fechamento do WHERE para dentro dele
        #    Nemotron coloca FILTERs depois de "}" causando parse error "Expected end of text"
        #    Estrategia: percorrer o query para encontrar o ultimo "}" do WHERE e mover FILTERs
        lines = query.splitlines()
        # Encontrar linhas que sao apenas FILTER e aparecem apos todo GRAPH { }
        # Abordagem simplificada: se a ultima linha nao-branca antes de um FILTER fecha um bloco
        # e nao e um GRAPH/subquery aberto, e o FILTER esta solto, move para dentro.
        # Implementacao: reconstruir query inserindo FILTERs soltos antes do ultimo "}"
        result_lines = []
        pending_filters = []
        brace_depth = 0
        last_close_idx = -1  # index onde o ultimo "}" aparece

        for i, line in enumerate(lines):
            stripped = line.strip()
            brace_depth += stripped.count("{") - stripped.count("}")
            if brace_depth == 0 and stripped == "}":
                last_close_idx = i
            result_lines.append(line)

        if last_close_idx >= 0:
            # Coletar FILTERs que aparecem depois do ultimo "}"
            after = result_lines[last_close_idx + 1:]
            before_and_close = result_lines[:last_close_idx + 1]
            filters_to_move = [l for l in after if l.strip().upper().startswith("FILTER")]
            remaining_after = [l for l in after if not l.strip().upper().startswith("FILTER")]
            if filters_to_move:
                # Inserir FILTERs antes do ultimo "}"
                new_lines = (
                    before_and_close[:-1]        # tudo exceto o ultimo "}"
                    + ["  " + f.strip() for f in filters_to_move]
                    + [before_and_close[-1]]     # o ultimo "}"
                    + remaining_after
                )
                query = "\n".join(new_lines)

        # 8. Corrigir BIND com auto-referencia: BIND(REPLACE(STR(?x),...) AS ?x)
        #    Jena rejeita: "Variable used when already in-scope in BIND"
        #    Fix: renomeia ocorrencias de ?x somente ANTES do BIND para ?x_mim
        bind_self_re = re.compile(
            r"BIND\s*\(\s*REPLACE\s*\(\s*STR\s*\(\s*\?(\w+)\s*\)(.*?)\)\s+AS\s+\?(\w+)\s*\)",
            flags=re.IGNORECASE | re.DOTALL,
        )
        m = bind_self_re.search(query)
        if m:
            src, tgt = m.group(1), m.group(3)
            if src == tgt:
                new_src = src + "_mim"
                bind_start = m.start()
                # Rename ?src -> ?new_src only in the portion BEFORE the BIND
                before = re.sub(rf"\?{src}\b", f"?{new_src}", query[:bind_start])
                # Update the BIND itself: src inside REPLACE becomes new_src
                bind_fixed = m.group(0).replace(f"?{src}", f"?{new_src}", 1)
                # After BIND: keep ?src as-is (it now refers to the BIND output)
                after = query[m.end():]
                query = before + bind_fixed + after

        return query

    @classmethod
    def _inject_missing_prefixes(cls, query: str) -> str:
        """Auto-declara prefixos conhecidos usados mas nao declarados na query."""
        import re

        # Prefixos ja declarados na query
        declared = set(re.findall(r"PREFIX\s+(\w+)\s*:", query, flags=re.IGNORECASE))

        # Prefixos usados no corpo (forma: alias:name)
        used = set(re.findall(r"(?<![:/\w])(\w+):\w+", query))
        # Tambem detecta literais tipados como "..."^^xsd:string
        used |= set(re.findall(r"\^\^(\w+):", query))

        missing = [p for p in used if p in cls.KNOWN_PREFIXES and p not in declared]
        if not missing:
            return query

        header = "\n".join(
            f"PREFIX {p}: <{cls.KNOWN_PREFIXES[p]}>" for p in missing
        )
        return header + "\n" + query

    def generate_sparql(self, system: str, user_msg: str) -> str:
        """Chama o backend LLM, extrai SPARQL, canonicaliza prefixos e injeta faltantes."""
        try:
            raw = self.backend.generate(system, user_msg)
            query = self._extract_sparql(raw)
            query = self._fix_common_errors(query)      # canonicaliza URIs alucinadas
            query = self._inject_missing_prefixes(query) # declara faltantes
            return query
        except Exception as e:
            raise LLMConnectionError(f"LLM backend error: {e}")

    def execute_sparql(self, query: str) -> dict:
        """Executa query no Fuseki com timeout SERVER-SIDE real e retry.

        Manda `timeout=<ms>` no POST: o Fuseki ABORTA a query server-side ao estourar.
        Sem isso, o timeout do SPARQLWrapper desistia no cliente mas o Fuseki seguia
        executando, contendendo as queries seguintes -> cascata de timeouts espurios
        (numeros de execucao instaveis; ver memoria fuseki-client-timeout-cascade).
        No timeout o Fuseki devolve resultado PARCIAL com HTTP 200 e SEM flag
        distinguivel (nem header nem campo JSON); detectamos via wall-time >= ~budget
        e classificamos como FALHA de execucao (parcial nao conta).
        """
        import requests

        endpoint = self.config["endpoint"]
        timeout_s = float(self.config["fuseki_timeout"])
        params = {"query": query, "timeout": str(int(timeout_s * 1000))}
        headers = {"Accept": "application/sparql-results+json"}
        client_timeout = timeout_s + 20  # rede de seguranca; cobre flush do parcial
        # Coeficiente de deteccao de timeout (override via config se o perfil do
        # Fuseki mudar). Default 0.9: ver comentario no branch de deteccao abaixo.
        ratio = float(self.config.get("fuseki_timeout_ratio", 0.9))

        for attempt in range(2):
            start = time.time()
            try:
                resp = requests.post(
                    endpoint, data=params, headers=headers, timeout=client_timeout
                )
                elapsed = time.time() - start
                resp.raise_for_status()
                # Fuseki aborta no budget e devolve parcial+200 SEM flag distinguivel
                # -> wall-time ~= budget e o unico sinal de timeout. O coeficiente 0.9
                # e margem p/ jitter de rede/serializacao: um timeout real retorna em
                # ~budget+flush, entao 0.9 garante que ele NUNCA escape (sem falso
                # negativo). A banda de falso-positivo (0.9-1.0xbudget) fica vazia dado
                # que os tempos de execucao Fuseki sao bimodais (verificado no run
                # glm-5.2 52q: <10s vs >=budget, sem zona cinzenta). O score
                # "timeout=falha" e conservador por escolha (subestima, nunca
                # superestima, a correcao). Logamos p/ auditabilidade (nao silencioso) e
                # expomos timed_out/elapsed_s para o relatorio contar.
                if elapsed >= timeout_s * ratio:
                    logger.warning(
                        "Fuseki timeout: query rodou %.1fs (budget %.0fs); parcial "
                        "descartado, classificado como falha de execucao.",
                        elapsed, timeout_s,
                    )
                    return {
                        "success": False,
                        "error": f"fuseki server-side timeout (~{timeout_s:.0f}s; parcial descartado)",
                        "results": [],
                        "count": 0,
                        "timed_out": True,
                        "elapsed_s": round(elapsed, 1),
                    }
                bindings = resp.json()["results"]["bindings"]
                return {"success": True, "results": bindings, "count": len(bindings)}
            except requests.exceptions.RequestException as e:
                if attempt == 0 and "connection" in str(e).lower():
                    time.sleep(2)
                    continue
                return {"success": False, "error": str(e), "results": [], "count": 0}
            except (ValueError, KeyError) as e:
                return {
                    "success": False,
                    "error": f"resposta invalida do Fuseki: {e}",
                    "results": [],
                    "count": 0,
                }
            except Exception as e:  # noqa: BLE001 - rede de seguranca: qualquer erro
                # inesperado (TypeError de JSON nao-dict, AttributeError, etc.) vira
                # dict de erro em vez de derrubar a avaliacao inteira (contrato do
                # codigo antigo com SPARQLWrapper, preservado).
                return {
                    "success": False,
                    "error": f"{type(e).__name__}: {e}",
                    "results": [],
                    "count": 0,
                }

    SEMANTIC_RETRY_FEEDBACK = (
        "Query anterior retornou 0 resultados. Reescreva:\n"
        "(1) Labels em INGLES nos FILTER (febre->fever, hipertensao->hypertension, etc)\n"
        "(2) Para fenotipo: GRAPH <urn:hpo> {?ph rdfs:label ?pl . FILTER(CONTAINS(LCASE(?pl),\"termo\"))} "
        "GRAPH <urn:hpoa> {?d hpoa:has_phenotype ?ph ; rdfs:label ?dn .}\n"
        "(3) DOID<->HPOA join direto: GRAPH <urn:doid> {?d oboInOwl:hasDbXref ?x . "
        "FILTER(STRSTARTS(STR(?x),\"MIM:\"))} "
        "GRAPH <urn:hpoa> {?a hpoa:source_id ?x ; hpoa:has_phenotype ?ph}\n"
        "(4) NAO use doid:, hpo: como prefixos."
    )

    def _init_semantic_checker(self) -> None:
        """Instancia o Componente C (SemanticChecker) se as dependencias existirem.

        Degrada honesto: faltando snapshots de ontologia ou lib/robot.jar, deixa
        self.checker = None + um WARNING, e o loop usa apenas o retry hint (comportamento
        atual). Import local de SemanticChecker -> a base do pipeline nao depende de ROBOT.
        """
        from pathlib import Path

        # Idempotente: parte sempre de estado limpo. Se chamado de novo apos um init
        # bem-sucedido com deps agora ausentes, degrada honesto para checker=None
        # (nao mantem checker/tbox antigos). Limpa o cache: vereditos dependem do tbox,
        # que pode ter mudado entre reinits.
        self.checker = None
        self._semantic_tbox = []
        self._semantic_cache.clear()
        tbox = self.config.get("semantic_check_tbox", ["data/doid.owl", "data/hp.owl"])
        # Exige TODAS as ontologias configuradas: raciocinar sobre um tbox parcial
        # (so doid ou so hp) daria veredito sobre ontologia incompleta -> degrada honesto.
        missing = [p for p in tbox if not Path(p).exists()]
        # ROBOT ok se um wrapper customizado foi configurado OU o jar padrao existe.
        robot_ok = bool(self.config.get("robot_script")) or Path("lib/robot.jar").exists()
        if missing or not robot_ok:
            # Separa os dois motivos para a mensagem nao ficar ambigua quando so um falha.
            # str(p): semantic_check_tbox pode vir com pathlib.Path -> join exige strings.
            reasons = []
            if missing:
                reasons.append("ontologia(s): " + ", ".join(str(p) for p in missing))
            if not robot_ok:
                reasons.append("ROBOT (lib/robot.jar)")
            logger.warning("T2 semantic check desligado: faltam %s; usando apenas o "
                           "retry hint.", "; ".join(reasons))
            return
        try:
            from src.t2.checker import SemanticChecker
            self.checker = SemanticChecker(
                robot_script=self.config.get("robot_script"),
                reasoner="HermiT",
                timeout=self.config.get("semantic_check_timeout", 20),
            )
            self._semantic_tbox = tbox
            logger.info("T2 semantic check ON: tbox=%s", tbox)
        except Exception as e:  # noqa: BLE001 - degradacao honesta, nunca quebra o init
            logger.warning("Falha ao instanciar SemanticChecker (%s: %s); usando hint.",
                           type(e).__name__, e)
            self.checker = None

    def _semantic_explanation(self, sparql_query: str, bindings: list):
        """Componente C (F007) no loop: roda HermiT sobre um modulo STAR semeado pela
        query e devolve a lista de axiomas de inconsistencia (para o Componente D
        verbalizar), [] se consistente, ou None se o check nao pode rodar/falhou.

        Cache por sha256(sparql) -- VALIDO apenas no ramo de 0-resultados (bindings
        vazios). Se este metodo for reusado com bindings nao-vazios, incluir os bindings
        na chave do cache.

        Honestidade (espelha scripts/check_consistency.py): qualquer timeout/OOM/erro de
        ROBOT -> WARNING + None (fallback p/ semantic_hint), nunca derruba o pipeline.
        """
        import hashlib

        # Cache valido apenas quando bindings esta vazio (ramo 0-resultados). Com
        # bindings nao-vazios o resultado dependeria das linhas -> nao usa nem grava.
        cacheable = not bindings
        key = hashlib.sha256((sparql_query or "").encode("utf-8")).hexdigest()
        if cacheable:
            # dict.get e atomico (GIL) -> evita o race check-then-index ('in' seguido de
            # '[]') que outra thread poderia furar com uma evicção, gerando KeyError.
            cached = self._semantic_cache.get(key, _CACHE_MISS)
            if cached is not _CACHE_MISS:
                return cached

        result = None
        definitive = False  # True so quando o checker realmente rodou e deu veredito
        try:
            from src.t2.abox_builder import build_abox_and_seeds
            abox, seeds = build_abox_and_seeds(sparql_query, bindings)
            if abox is None and not seeds:
                result = None  # nada a checar -> sem chamada ROBOT (curto-circuito barato)
            else:
                # strip_imports so faz sentido com abox concreto. Com abox=None (caso
                # comum: query so com subClassOf -> seeds, sem rdf:type) o check e
                # TBox-only sobre o modulo STAR semeado; passar strip_imports=True faria
                # check_scoped tentar parsear None como arquivo e quebrar.
                consistent, explanation = self.checker.check_scoped(
                    abox, self._semantic_tbox, seeds,
                    strip_imports=abox is not None)
                result = [] if consistent else explanation
                definitive = True
                self._semantic_stats["ran"] += 1
                # Inconsistencia e sinalizada por `not consistent` -- NAO por explanation
                # nao-vazia: o checker pode achar inconsistente mas falhar em extrair os
                # axiomas (False, []), e isso ainda conta como inconsistencia.
                if not consistent:
                    self._semantic_stats["inconsistent"] += 1
        except Exception as e:  # noqa: BLE001 - garantia: o check NUNCA quebra o pipeline
            logger.warning("Semantic check falhou (%s: %s); fallback p/ hint.",
                           type(e).__name__, e)
            result = None  # falha transitoria (timeout/OOM) -> NAO cacheia -> re-tenta

        # So cacheia veredito definitivo (ROBOT rodou): falha transitoria e curto-circuito
        # barato ficam de fora. Evicção defensiva: corrida benigna de cache (API/batch
        # multi-thread) nunca deve quebrar o pipeline.
        if cacheable and definitive:
            # Bookkeeping de cache: sob corrida (len/next/pop entre threads) pode levantar
            # StopIteration/RuntimeError/KeyError. Cache e otimizacao, nunca essencial ->
            # qualquer falha aqui e engolida; jamais quebra o pipeline.
            try:
                if len(self._semantic_cache) >= _SEMANTIC_CACHE_MAX:
                    self._semantic_cache.popitem()  # atomico (1 op); sem race de 2 passos
                self._semantic_cache[key] = result
            except Exception:  # noqa: BLE001 - cache e otimizacao, nunca derruba o pipeline
                pass
        return result

    def run(self, question: str, question_id: str = None) -> dict:
        """Pipeline completo com loop de validacao/correcao + semantic retry.

        question_id: opcional, exclui a propria questao do few-shot (anti data-leak).
        Retorna: {question, sparql, validation, execution, attempts, success}
        """
        examples = self.retrieve_examples(question, exclude_id=question_id)

        feedback = None
        semantic_retry_used = False
        max_attempts = self.config["max_retries"] + 2  # total incluindo inicial
        attempt = 0
        last_result = None
        last_query = None
        last_validation = None

        while attempt < max_attempts:
            attempt += 1
            # Gerar SPARQL via LLM
            try:
                system, user_msg = self.build_prompt(question, examples, feedback)
                sparql_query = self.generate_sparql(system, user_msg)
            except LLMConnectionError as e:
                return {
                    "question": question,
                    "sparql": "",
                    "validation": {
                        "valid": False,
                        "errors": [str(e)],
                        "warnings": [],
                    },
                    "execution": {
                        "success": False,
                        "error": str(e),
                        "results": [],
                        "count": 0,
                    },
                    "attempts": attempt,
                    "success": False,
                }

            # Validar
            validation = self.validator.validate(sparql_query)

            if validation["valid"]:
                # Executar no Fuseki
                result = self.execute_sparql(sparql_query)

                # Semantic retry: query valida + execucao OK + 0 resultados + primeira vez
                if (
                    self.config.get("semantic_retry", True)
                    and not semantic_retry_used
                    and result["success"]
                    and result["count"] == 0
                    and attempt < max_attempts
                ):
                    logger.info(
                        f"Tentativa {attempt}: query valida mas 0 resultados, semantic retry..."
                    )
                    semantic_retry_used = True
                    # T2 F007+F008: se o checker DL (C) achar inconsistencia, o feedback
                    # passa a ser a verbalizacao da justificativa (D.verbalize); senao cai
                    # no hint estreito comprovado-seguro (semantic_hint). Checker
                    # ausente/consistente/erro -> explanation vazia/None -> comportamento
                    # byte-identico ao atual (so hint). NUNCA toca o system prompt.
                    explanation = None
                    if self.checker is not None and self.verbalizer is not None:
                        explanation = self._semantic_explanation(
                            sparql_query, result.get("results") or [])
                    if explanation:
                        logger.info(
                            "T2 semantic check: inconsistente (%d axiomas) -> verbalize",
                            len(explanation))
                        feedback = self.verbalizer.verbalize(explanation)
                    elif self.verbalizer is not None:
                        feedback = self.verbalizer.semantic_hint(question, sparql_query)
                    else:
                        feedback = self.SEMANTIC_RETRY_FEEDBACK
                    last_result = result
                    last_query = sparql_query
                    last_validation = validation
                    continue  # re-prompt com feedback semantico

                return {
                    "question": question,
                    "sparql": sparql_query,
                    "validation": validation,
                    "execution": result,
                    "attempts": attempt,
                    "success": result["success"] and result["count"] > 0,
                }

            # Se invalido e ainda tem tentativas -> gerar feedback para re-prompt
            if attempt < max_attempts:
                feedback = self.validator.format_feedback(validation, sparql_query)
                logger.info(f"Tentativa {attempt} falhou, re-prompting...")
            else:
                # Ultima tentativa falhou -> tentar executar mesmo assim
                result = self.execute_sparql(sparql_query)
                return {
                    "question": question,
                    "sparql": sparql_query,
                    "validation": validation,
                    "execution": result,
                    "attempts": attempt,
                    "success": result["success"] and result["count"] > 0,
                }

        # Fallback: se saiu do loop sem return (ex: semantic retry esgotou sem resultado melhor)
        return {
            "question": question,
            "sparql": last_query or "",
            "validation": last_validation or {"valid": False, "errors": ["no result"], "warnings": []},
            "execution": last_result or {"success": False, "error": "no result", "results": [], "count": 0},
            "attempts": attempt,
            "success": False,
        }
