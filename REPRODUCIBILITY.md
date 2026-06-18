# Pacote de Reprodutibilidade — BioSPARQL-NL

> Resposta à sugestão #6 do revisor. Reúne, num só lugar, tudo que outro pesquisador precisa para
> reproduzir o estudo: código, prompts, gold standard, queries esperadas, versões das ontologias,
> checksums, parâmetros dos modelos e scripts de conversão HPOA→RDF.

## 1. Índice de artefatos citáveis

| Artefato | Caminho | Conteúdo |
|---|---|---|
| Gold standard | `data/gold_standard/questions.json` | 52 questões: NL (PT/EN), **SPARQL de referência**, dificuldade, `expected_min_results`, `expected_contains`, padrões |
| Queries esperadas | idem (campo `sparql`) | Consulta validada por questão — base para P/R/F1 (#3) |
| Índice few-shot | `data/gold_standard/questions.index` | FAISS 384d (sentence-transformers) |
| Schema dos grafos | `data/schemas.json` | Introspecção SPARQL (classes/predicados por grafo) |
| Prompt de sistema | `prompts/system_prompt.txt` | Prompt EXATO (externalizado de `nl_to_sparql.py`) |
| Bridge T2 | `data/bridge.ttl` | 8.313 `owl:sameAs` (6.089 MIM/OMIM + 2.224 ORPHA/ORDO), filtrada por conservatividade local |
| MIM excluídos (conservatividade) | `data/bridge_excluded.json` | 13 MIM compartilhados por >1 classe DOID, filtrados na geração (D-05); `data/bridge_exceptions.json` confirma 0 violações remanescentes no bridge |
| Auditoria de fricção | `data/friction_audit.json` | 9 falhas irredutíveis classificadas (categoria + componente T2) |
| Conversão HPOA→RDF | `src/utils/hpoa_to_rdf.py` | `phenotype.hpoa` (TSV) → `data/annotations/hpoa.ttl` |
| Checksums ontologias | `data/MANIFEST.json`, `data/CHECKSUMS.t2` | SHA256 + datas de snapshot (ver §3) |
| Métricas estendidas | `output/metrics_extended.json` + `output/tables/metrics_extended.tex` | P/R/F1, executável, vazia indevida (#3) |
| Taxonomia de erros | `output/error_taxonomy.md` + `output/tables/error_taxonomy.tex` | 7 categorias agregadas (#4) |
| Resultados por modelo | `output/eval_*.json` | SPARQL gerado + bindings + métricas por questão |

## 2. Ambiente

- **Python:** dependências fixadas em `requirements.txt` (owlready2, rdflib, sentence-transformers, faiss, scispaCy, torch...). Recomenda-se venv: `.venv`.
- **Apache Jena Fuseki 6.0.0** em `http://localhost:3030/biomedical` (TDB2 persistente).
- **LM Studio** em `http://localhost:1234/v1` (modelos locais) e/ou **Anthropic API** (`ANTHROPIC_API_KEY`).
- **ROBOT** (T2): `scripts/setup_robot.sh`. Usa **ELK** (`materialize_elk.sh`, Componente B) e **HermiT** (`check_consistency.py`, Componente C, via módulo STAR). **Java 21+** para Fuseki/ROBOT.
- Detalhes operacionais completos: `CLAUDE.md` (seção "Serviços Necessários").

## 3. Versões das ontologias (pinagem) ⚠️

Os números reportados no artigo (T1) usam o snapshot de **2026-05-12** (`data/MANIFEST.json`):

| Ontologia | URL | SHA256 | Snapshot |
|---|---|---|---|
| DOID | DiseaseOntology/.../doid.owl | `d23d1a03…f35485` | 2026-05-12 |
| HPO | obolibrary/hp.owl | `a1460002…d01a94a` | 2026-05-12 |
| HPOA | obolibrary/hp/hpoa/phenotype.hpoa | `5d7aedee…7964fb` | 2026-05-12 |

> Nota de reprodutibilidade: `data/CHECKSUMS.t2` registra um snapshot **posterior** (2026-06-16,
> hashes diferentes) usado em experimentos T2. Para reproduzir os números T1 do artigo, **pine pelo
> MANIFEST de 2026-05-12**. A auditoria T2 (`friction_audit.json`) usou o DOID de 2026-05-12 (hash bate).

Baixar snapshots: `bash scripts/download_snapshots.sh` (verifica SHA256 contra o MANIFEST).

## 4. Parâmetros dos modelos

| Parâmetro | Valor | Onde |
|---|---|---|
| `temperature` | **0.1** (geração SPARQL); 0.0 (NER LLM) | `src/pipeline/llm_backends.py` |
| `max_tokens` | LM Studio: env `LLM_MAX_TOKENS` (padrão **3000**); Anthropic: 1000; HF: 512 | idem |
| `top_k_examples` (few-shot) | **3** | `config` em `run_evaluation.py` |
| `max_retries` (loop T1) | **2** (cenário A); 0 (cenário B/C) | idem |
| `llm_timeout` | 180 s | idem |
| `fuseki_timeout` | 30 s | idem |
| Embeddings | sentence-transformers, 384 dim, FAISS | `src/utils/gold_standard.py` |

Modelos avaliados e status: ver tabela em `CLAUDE.md` (Gemma 3 4B, Nemotron 4B, Qwen 9B, 4 modelos
biomédicos, Claude Sonnet 4). ⚠️ Atenção: nem todos rodaram no mesmo conjunto (30 vs 52) — ver
sugestão #5 (re-run controlado) no relatório `output/factibilidade_revisor.md`.

## 5. Passo a passo de reprodução

```bash
# 0. Ambiente
python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt

# 1. Dados (verifica checksums)
bash scripts/download_snapshots.sh
PYTHONPATH=. .venv/Scripts/python.exe -m src.utils.hpoa_to_rdf          # HPOA TSV -> hpoa.ttl

# 2. Subir Fuseki + carregar grafos urn:doid / urn:hpo / urn:hpoa  (ver CLAUDE.md)

# 3. Avaliar um modelo (gera output/eval_<modelo>.json)
PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.run_evaluation --model "nvidia/nemotron-3-nano-4b"

# 4. Métricas e tabelas do artigo
PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.consolidate
PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.latex_tables
PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.metrics_extended     # P/R/F1 + taxas (#3)
PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.error_taxonomy       # tabela de erros (#4)

# 5. (Opcional) P/R/F1 EXATO: precisa Fuseki para gerar os conjuntos-resposta gold
PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.build_gold_sets       # -> output/gold_sets.json
PYTHONPATH=. .venv/Scripts/python.exe -m src.evaluation.metrics_extended      # agora com precision/F1 reais

# 6. (Opcional) T2 end-to-end (#1): materialização ELK + medição de recuperação
bash scripts/materialize_elk.sh
bash scripts/load_inferred_to_fuseki.sh
PYTHONPATH=. .venv/Scripts/python.exe scripts/run_t2_eval.py
```

## 6. Verificação rápida (sanity check)
- `data/gold_standard/questions.json` deve ter 52 entradas.
- Reproduzindo Nemotron 4B no conjunto controlado, a correção deve ficar próxima de **80%**
  (resultado-chave do artigo).
- Q01 (Marfan, `OMIM:154700`) deve retornar ~71 fenótipos com o `BIND(REPLACE("MIM:"→"OMIM:"))`.
