# A/B controlado da camada T2 (live, Claude CLI)

Gerado: 2026-06-18T00:24:49.487796+00:00 | N=52 | backend=claude_cli

- T2 OFF: **45/52** (86.5%)
- T2 ON:  **47/52** (90.4%)
- Delta: **+3.8pp**
- Recuperadas (off falha -> on passa): Q09, Q47, Q48
- Regredidas (off passa -> on falha): Q46

> t2_off byte-identico ao pipeline atual; delta atribuivel so a T2. Claude CLI e nao-deterministico; acompanhar com run_t2_eval.py (LLM-independente).

| ID | Dif | off_n | on_n | off | on | off_tent | on_tent |
|----|-----|-------|------|-----|----|----------|---------|
| Q01 | easy | 71 | 71 | True | True | 1 | 1 |
| Q02 | easy | 1 | 1 | True | True | 1 | 1 |
| Q03 | easy | 20 | 20 | True | True | 1 | 1 |
| Q04 | easy | 1 | 1 | True | True | 1 | 1 |
| Q05 | easy | 80 | 80 | True | True | 1 | 1 |
| Q06 | easy | 550 | 550 | True | True | 2 | 1 |
| Q07 | easy | 1 | 1 | True | True | 1 | 1 |
| Q08 | easy | 1 | 1 | True | True | 1 | 1 |
| Q09 | easy | 0 | 3 | False | True | 2 | 2 |
| Q10 | easy | 20 | 20 | True | True | 1 | 1 |
| Q11 | medium | 100 | 20 | True | True | 1 | 1 |
| Q12 | medium | 8 | 8 | True | True | 1 | 1 |
| Q13 | medium | 20 | 20 | True | True | 1 | 1 |
| Q14 | medium | 71 | 50 | True | True | 1 | 1 |
| Q15 | medium | 50 | 253 | True | True | 1 | 1 |
| Q16 | medium | 20 | 20 | True | True | 1 | 1 |
| Q17 | medium | 34 | 34 | True | True | 1 | 1 |
| Q18 | medium | 3276 | 3521 | True | True | 1 | 1 |
| Q19 | medium | 56 | 20 | True | True | 1 | 1 |
| Q20 | medium | 1 | 10 | True | True | 1 | 1 |
| Q21 | hard | 50 | 3249 | True | True | 1 | 1 |
| Q22 | hard | 10 | 10 | True | True | 1 | 1 |
| Q23 | hard | 2200 | 2200 | True | True | 1 | 1 |
| Q24 | hard | 4 | 226 | True | True | 1 | 1 |
| Q25 | hard | 63 | 63 | True | True | 1 | 1 |
| Q26 | hard | 20 | 100 | True | True | 1 | 1 |
| Q27 | hard | 316 | 100 | True | True | 1 | 1 |
| Q28 | hard | 4 | 4 | True | True | 1 | 1 |
| Q29 | hard | 23 | 23 | True | True | 1 | 1 |
| Q30 | hard | 7 | 7 | True | True | 1 | 1 |
| Q31 | easy | 100 | 100 | True | True | 1 | 1 |
| Q32 | medium | 18 | 18 | True | True | 1 | 1 |
| Q33 | medium | 20 | 50 | True | True | 1 | 1 |
| Q34 | hard | 50 | 30 | True | True | 1 | 1 |
| Q35 | easy | 41 | 41 | True | True | 1 | 1 |
| Q36 | medium | 118 | 118 | True | True | 1 | 1 |
| Q37 | medium | 69 | 4 | True | True | 1 | 1 |
| Q38 | hard | 9483 | 9483 | True | True | 1 | 1 |
| Q39 | medium | 5062 | 5062 | True | True | 1 | 1 |
| Q40 | hard | 1 | 1 | True | True | 1 | 1 |
| Q41 | hard | 36 | 36 | True | True | 1 | 1 |
| Q42 | medium | 247 | 247 | True | True | 1 | 1 |
| Q43 | easy | 100 | 100 | True | True | 1 | 1 |
| Q44 | medium | 50 | 50 | True | True | 1 | 1 |
| Q45 | hard | 10 | 10 | True | True | 1 | 1 |
| Q46 | hard | 100 | 0 | True | False | 1 | 1 |
| Q47 | hard | 0 | 980 | False | True | 1 | 1 |
| Q48 | hard | 0 | 3519 | False | True | 1 | 1 |
| Q49 | hard | 0 | 0 | False | False | 1 | 1 |
| Q50 | medium | 0 | 0 | False | False | 1 | 1 |
| Q51 | hard | 0 | 0 | False | False | 1 | 1 |
| Q52 | hard | 0 | 0 | False | False | 1 | 1 |
