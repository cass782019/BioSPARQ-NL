# BioSPARQL-NL: Recuperacao das falhas irredutiveis via camada T2

Gerado em: 2026-06-16T13:27:04.157533+00:00
Fuseki: http://localhost:3030/biomedical

## Resumo

- Falhas irredutiveis avaliadas: **9** (prefixo hpoa normalizado em ambos os variantes)
- Enderecaveis por T2 (A/A+B/B): **6**
  - recuperadas por T2: **0** (--)
  - ja-ok no baseline (sem T2): 2 (Q48, Q50)
  - nao recuperadas: 2 (Q16, Q30)
  - nao avaliaveis (truncada/timeout): 2 (Q41, Q51)
- Projecao no paper: auditoria projetava 6/9 enderecaveis (A/A+B/B)

> graph-redirect e LIMITE INFERIOR. 'nao_avaliavel' = SPARQL truncada na fonte (friction_audit) ou timeout, nao falha de T2. 'ja_ok_no_baseline' = retorna sem T2 (apos normalizar prefixo hpoa). Recuperacao real exige SPARQL curado em data/t2_eval_queries.json (comp. C/D).

## Por questao

| ID | Comp. | Enderec. | Exp>= | Baseline | T2 | Desfecho | Fonte T2 |
|----|-------|----------|-------|----------|----|----------|----------|
| Q16 | A | sim | 2 | 0 | 0 | nao_recuperada | graph-redirect |
| Q26 | fora_escopo | fora | 1 | 0 | 0 | nao_recuperada | graph-redirect |
| Q30 | A+B | sim | 1 | 0 | 0 | nao_recuperada | graph-redirect |
| Q41 | B | sim | 3 | ERR | ERR | nao_avaliavel | graph-redirect |
| Q48 | A+B | sim | 1 | 3442 | 3722 | ja_ok_no_baseline | graph-redirect |
| Q49 | fora_escopo | fora | 1 | 1349 | 1750 | ja_ok_no_baseline | graph-redirect |
| Q50 | B | sim | 3 | 18 | 16 | ja_ok_no_baseline | graph-redirect |
| Q51 | A+B | sim | 1 | ERR | ERR | nao_avaliavel | graph-redirect |
| Q52 | fora_escopo | fora | 1 | ERR | ERR | nao_avaliavel | graph-redirect |

## Erros de consulta

- Q41 baseline: HTTP 400: Parse error: Encountered "<EOF>" at line 30, column 3.

- Q41 t2: HTTP 400: Parse error: Encountered "<EOF>" at line 30, column 3.

- Q51 baseline: HTTP 400: Parse error: Encountered "<EOF>" at line 26, column 35.

- Q51 t2: HTTP 400: Parse error: Encountered "<EOF>" at line 26, column 35.

- Q52 baseline: HTTPConnectionPool(host='localhost', port=3030): Read timed out. (read timeout=180)
- Q52 t2: HTTPConnectionPool(host='localhost', port=3030): Read timed out. (read timeout=180)
