# BioSPARQL-NL

Pipeline **NL→SPARQL** sobre ontologias biomédicas (**DOID + HPO + HPOA**) com validação por esquema
ontológico, loop de autocorreção, avaliação multi-modelo e interface XAI (React + FastAPI).

- **Autor:** Cassiano Ricardo Neubauer Moralles
- **Orientador:** Sandro J. Rigo
- **Programa:** PPG Computação Aplicada — UNISINOS

## O que o sistema faz

Recebe uma pergunta em linguagem natural (PT/EN), faz NER biomédico (scispaCy), recupera exemplos
few-shot (FAISS), gera uma consulta SPARQL com um LLM, **valida sintaxe + esquema (camada T1)**,
corrige em loop quando falha, executa no Apache Jena Fuseki e explica o resultado na interface XAI
(consulta, entidades, status de validação, tabela de resultados e tempos).

```
Pergunta NL → NER → few-shot (FAISS) → LLM → [T1: valida + autocorrige] → Fuseki → XAI
```

Uma camada semântica neurosimbólica (**T2**, em avaliação) adiciona ponte `owl:sameAs` e
materialização DL (ELK) para falhas que a validação sintática não cobre.

## Arquitetura (resumo)

| Camada | Local | Estado |
|---|---|---|
| Pipeline NL→SPARQL | `src/pipeline/` | maduro |
| Validação T1 (sintaxe + esquema + loop) | `src/pipeline/sparql_validator.py` | maduro |
| Avaliação multi-modelo / ablação | `src/evaluation/` | maduro |
| Camada semântica T2 (bridge + ELK) | `src/t2/`, `scripts/` | A/B implementados; C/D em roadmap |
| Interface XAI | `frontend/`, `src/api/server.py` | funcional |

> `src2/` é uma revisão do pipeline que adiciona backend via Claude CLI (OAuth) e runner Playwright.

## Começando

1. **Reprodução do estudo:** ver [REPRODUCIBILITY.md](REPRODUCIBILITY.md) — código, prompts, gold
   standard, versões/checksums das ontologias, parâmetros e passo a passo.
2. **Desenvolvimento / serviços:** ver [CLAUDE.md](CLAUDE.md) — startup do Fuseki, LM Studio,
   backend e frontend, além de comandos rápidos.

## Estrutura

```
data/         ontologias, anotações, schemas.json, gold_standard/, bridge.ttl, friction_audit.json
src/          pipeline, evaluation, t2, utils, api
src2/         revisão do pipeline (Claude CLI + Playwright)
frontend/     React + Vite (interface XAI)
scripts/      T2: download de snapshots, ROBOT/ELK, geração/validação da bridge
output/       eval_*.json, métricas, tabelas .tex, relatório LaTeX
prompts/      system_prompt.txt (prompt externalizado)
tests/        unit + integration + regression (pytest)
```

## Avaliação (destaques)

- Gold standard de **52 questões** (fácil/médio/difícil) com SPARQL de referência.
- Resultado-chave: **Nemotron 4B (80%) > Qwen 9B (50%) > Gemma 3 4B (46,7%)** — arquitetura pesa mais
  que tamanho. Claude Sonnet 4 como limite superior comercial.
- Métricas estendidas (precision/recall/F1, taxa executável, vazia indevida) e taxonomia de erros:
  `output/metrics_extended.json`, `output/error_taxonomy.md`.

## Licença / dados

DOID, HPO e HPOA seguem suas licenças originais (ver `data/MANIFEST.json` para URLs e versões).
