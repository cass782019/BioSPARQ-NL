# Taxonomia de erros — BioSPARQL-NL

Classificacao automatica das questoes que NAO atingiram o esperado, agregada sobre
todos os `output/eval_*.json` (cenario com validacao). Categorias = sugestao #4 do revisor.

## Total por categoria (todos os modelos)

| Categoria de erro | Ocorrencias |
|---|---:|
| Entidade nao reconhecida | 0 |
| Propriedade inexistente | 0 |
| Prefixo incorreto | 21 |
| Juncao cross-graph incorreta | 50 |
| Ausencia de inferencia | 18 |
| Resultado vazio | 19 |
| Erro do LLM | 141 |
| Outro | 13 |
| **Acertos** | 244 |

## Por modelo

| Modelo | Entidade nao reconhecida | Propriedade inexistente | Prefixo incorreto | Juncao cross-graph incorreta | Ausencia de inferencia | Resultado vazio | Erro do LLM | Outro |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| microsoft/biogpt | 0 | 0 | 0 | 4 | 2 | 1 | 45 | 0 |
| stanford-crfm/BioMedLM | 0 | 0 | 0 | 4 | 2 | 1 | 45 | 0 |
| claude-sonnet-4-20250514 | 0 | 0 | 0 | 4 | 2 | 1 | 2 | 0 |
| google/gemma-3-4b | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| google/gemma-3n-e4b | 0 | 0 | 0 | 10 | 2 | 3 | 14 | 5 |
| llama3-med42-8b | 0 | 0 | 0 | 6 | 3 | 2 | 5 | 1 |
| nvidia/nemotron-3-nano-4b | 0 | 0 | 1 | 3 | 0 | 1 | 1 | 0 |
| openbiollm-llama3-8b | 0 | 0 | 10 | 3 | 2 | 1 | 6 | 0 |
| qwen/qwen3-vl-8b | 0 | 0 | 0 | 4 | 2 | 2 | 2 | 1 |
| qwen/qwen3.5-9b | 0 | 0 | 1 | 3 | 0 | 2 | 5 | 4 |

> Fonte: `data/friction_audit.json` (9 irredutiveis rotuladas) + sinais de `validation.errors`/`execution.error`. Categorias derivadas de strings de erro = 🟡 INFERIDO.