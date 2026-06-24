# Factibilidade das 12 sugestões de revisor — BioSPARQL-NL

> Relatório de **factibilidade × esforço × complexidade**, aterrado no estado real do
> repositório (`c:\BioSPARQ-NL\BioSPARQ-NL\`). Gerado para decidir o que entra na revisão IEEE/ACM.
>
> Escala de confiança: 🟢 confirmado no código · 🟡 inferido · 🔴 lacuna/depende de humano ou hardware.

## Resumo executivo

Achado central: **a maioria das 12 sugestões já tem artefato-base pronto** no repositório,
o que derruba o esforço. Em particular:

- As **queries gold validadas existem** em `data/gold_standard/questions.json` (campo `sparql` por
  questão + `expected_contains`) → dá para calcular P/R/F1 sem re-anotar.
- Os **`output/eval_*.json` já guardam os bindings gerados** por questão → métricas e taxonomia de
  erro computáveis **offline**, sem re-rodar modelo.
- `data/friction_audit.json` **já classifica as 9 falhas irredutíveis** (categoria + componente T2).
- Reprodutibilidade quase completa: `requirements.txt`, `scripts/`, `data/CHECKSUMS.t2`,
  `data/MANIFEST.json`, `src/utils/hpoa_to_rdf.py`, `CLAUDE.md`.

Distribuição das 12:

| Faixa | Sugestões | Característica |
|---|---|---|
| ✅ Código/texto barato (base pronta) | #3, #4, #6, #7, #9, #10, #12 | Alto ROI; entrego nesta rodada |
| 🟡 Compute/hardware-bound | #1 (medir T2), #5 (re-run controlado) | Factível; precisa Fuseki/ELK/LM Studio ligados |
| 🔴 Humano-bound | #2 (gold 100–150), #8 (ler literatura), #11 (estudo usuário) | Entrego andaime; resultado final = pessoa |

## Tabela mestre

Esforço: **baixo** (horas) · **médio** (1–3 dias) · **alto** (>3 dias / pessoas / máquina).
Complexidade técnica: 🟢 baixa · 🟡 média · 🔴 alta.

| # | Sugestão | Factível? | Esforço | Compl. | Base já existente | O que falta |
|---|---|---|---|---|---|---|
| 1 | Reposicionar **ou** avaliar T2 end-to-end | ✅ já feito (texto+medição) / 🔴 e2e c/ LLM | baixo / alto | 🟢 / 🔴 | `src/t2/`, `scripts/run_t2_eval.py`; **o `.tex` já reporta medição 0/6** | Wiring T2 no pipeline + componentes C/D (stubbed) p/ avaliar nas 52 |
| 2 | Gold 100–150 + sementes | 🔴 | alto | 🟡 | 52 questões com SPARQL+dificuldade | +50–100 SPARQL gold **anotadas por humano**; re-run compute-bound |
| 3 | Métricas P/R/F1 + executável + vazia indevida + erro sint./esquema/sem. | ✅ | baixo-médio | 🟡 | gold `sparql` + `eval_*.json` com bindings; tipos no validator | Conjuntos gold (executar gold no Fuseki) p/ P/R/F1 exato |
| 4 | Tabela de análise de erros | ✅ | médio | 🟡 | `friction_audit.json` + `validation.errors` nos eval | Agregador → taxonomia de 7 classes (entregue) |
| 5 | Comparação controlada de modelos | 🟡 | alto | 🟡 | `run_all_models.py`, `consolidate.py` | Re-rodar todos no set 52, mesmo hardware (térmico = físico) |
| 6 | Pacote de reprodutibilidade | ✅ | baixo | 🟢 | quase tudo existe | `README.md` (ausente), prompt externalizado, params de modelo |
| 7 | Suavizar claim "primeiro sistema" | ✅ | baixo | 🟢 | texto no `.tex` | Trocar por "um dos primeiros / até onde investigamos" |
| 8 | Ampliar estado da arte + tabela comparativa | 🟡 | médio-alto | 🟢 | `references/` (17 PDFs), `.bib` (22 refs) | Ler/curar trabalhos novos (humano); esqueleto entregue |
| 9 | Threats to Validity | ✅ | baixo | 🟢 | seção Limitações existente | Reorganizar em interna/externa/construto/conclusão |
| 10 | 4 exemplos qualitativos | ✅ | baixo-médio | 🟢 | `eval_*.json`, `corrections_report.md`, `friction_audit.json` | Extrair+formatar (entregue) |
| 11 | Avaliação XAI com usuários | 🔴 | alto | 🟡 | frontend React pronto | Recrutar 5–10 pessoas + sessões (instrumento entregue) |
| 12 | Narrativa central (tese única) | ✅ | baixo | 🟢 | intro/contribuições existentes | Reescrever em torno de uma tese |

## Detalhe por sugestão

### #1 — Separar T1 (consolidada) × T2 (preliminar)
- **Estado:** T1 maduro e integrado (`src/pipeline/sparql_validator.py`). T2: componentes A (bridge) e B
  (materializer ELK) implementados, mas **não ligados ao pipeline** e **C/D stubbed** (`src/t2/interfaces.py`,
  roadmap F007/F008).
- **⚠️ Já feito no artigo:** a seção "Resultados Preliminares da Camada T2" do `.tex` **já mede** a recuperação
  e reporta honestamente **0/6** (a projeção 6/9 do `friction_audit.json` foi superada). Conclusão medida:
  materialização dá *desempenho, não correção* (a clausura `subClassOf+` já é dinâmica no Fuseki; parte da
  "irredutibilidade" era artefato de prefixo `hpoa`); **o único ganho de correção é `owl:sameAs`** (componente A).
  Ou seja, o reposicionamento que o revisor pede **em grande parte já está no texto**.
- **O que ainda falta (caminho forte):** **wiring da T2 no pipeline** + componentes **C (HermiT)** e **D
  (verbalizer)**, hoje stubbed, para uma avaliação *end-to-end com o LLM* nas 52 questões. Isso é
  **alto esforço / 🔴 alta complexidade** (não é só compute — é implementar reasoner+verbalizer e integrar),
  não cabe num ciclo curto de revisão.
- **Recomendação:** manter o reposicionamento textual (suavizar a contribuição (6) na intro/abstract para
  "camada neurosimbólica **em avaliação**, com ganho medido restrito a `owl:sameAs`") e deixar o e2e como
  trabalho futuro explícito.

### #2 — Gold 100–150 + sementes
- **Gargalo é humano**, não código: cada questão nova precisa de SPARQL gold validada + dificuldade + resultado
  esperado. Posso **andaimar** geração de candidatos (`gen_gold_candidates.py`) e validar executabilidade,
  mas a curadoria final exige especialista. Re-run com sementes diferentes = `run_all_models.py` (compute-bound).
- **Recomendação realista p/ deadline:** subir de 52 para ~75–80 com lote curado + relatar concordância
  inter-anotador (`src/evaluation/inter_annotator.py` já existe). 100–150 é meta de versão estendida.

### #3 — Métricas mais robustas ✅
- **Por que é barato:** o gold tem a query de referência (`sparql`) e os `eval_*.json` guardam os bindings
  gerados. Logo P/R/F1 = comparar conjunto-resposta gerado × conjunto-resposta gold (normalizado por valores,
  ignorando nomes de variáveis). Taxa executável, **taxa vazia indevida** (válida+executou+0 linhas quando
  esperava >0) e taxas de erro por tipo saem **direto dos arquivos existentes**, sem re-rodar nada.
- **Entregue:** `src/evaluation/metrics_extended.py` (+ tabela LaTeX). P/R/F1 exato requer rodar
  `build_gold_sets.py` uma vez (precisa Fuseki); sem ele, usa `expected_contains` como proxy.

### #4 — Tabela de análise de erros ✅
- **Base:** `friction_audit.json` (9 irredutíveis já rotuladas) + `validation.errors`/`execution.error` em todos
  os `eval_*.json`. Mapeio para as 7 classes pedidas: entidade não reconhecida, propriedade inexistente, prefixo
  incorreto, junção cross-graph incorreta, ausência de inferência, resultado vazio, erro do LLM.
- **Entregue:** `src/evaluation/error_taxonomy.py` (tabela `.md` + fragmento `.tex`).

### #5 — Comparação controlada de modelos
- **Texto (barato):** separar explicitamente "resultado científico" de "limitação de infraestrutura"
  (Nemotron degradou por limite operacional; throttling térmico) — vai na revisão de texto.
- **Re-run real (caro):** rodar **todos** no set de 52 com hardware documentado. Harness existe; custo é
  **tempo de máquina** e o throttling é físico. Mitigação: registrar specs de hardware + condições por execução.

### #6 — Reprodutibilidade ✅ (melhor ROI)
- Quase tudo já existe. Faltam: `README.md` (ausente), prompt **externalizado** (hoje hardcoded em
  `src/pipeline/nl_to_sparql.py:build_prompt`), e tabela de **parâmetros dos modelos**.
- **Entregue:** `README.md`, `REPRODUCIBILITY.md`, `prompts/system_prompt.txt`, índice de artefatos
  (checksums, MANIFEST, gold queries, scripts HPOA→RDF).

### #7 — Suavizar claim ✅
- Edição pontual no `.tex`: "primeiro sistema NL→SPARQL para DOID+HPO+HPOA" → "**um dos primeiros**, até onde
  investigamos". Trecho exato em `output/relatorio/revisao_v5_sugestoes.md`.

### #8 — Ampliar estado da arte
- Técnica trivial; custo é **leitura de literatura** (semantic parsing, Text-to-SPARQL, KGQA, LLM+KG,
  RAG+ontologias, validação neurosimbólica). Entrego o **esqueleto da tabela comparativa** (colunas: domínio,
  gera SPARQL, ontologia biomédica, valida esquema, autocorreção, raciocínio DL, modelos locais, XAI) com a
  linha do nosso sistema preenchida; demais linhas marcadas 🔴 LACUNA p/ preenchimento humano.

### #9 — Threats to Validity ✅
- Reorganizar a seção Limitações existente nos 4 eixos (interna, externa, construto, conclusão). Texto pronto
  em `revisao_v5_sugestoes.md`.

### #10 — 4 exemplos qualitativos ✅
- Todo o material está nos outputs: sucesso simples (Q01 Marfan), acerto cross-graph (join DOID↔HPOA),
  falha corrigida pelo loop (`output2/corrections_report.md`), caso resolvido/projetado pela T2
  (`friction_audit.json` Q41/Q50, componente B). **Entregue:** `output/qualitative_examples.md`.

### #11 — Avaliação XAI com usuários
- Frontend pronto (`frontend/src/components/*.jsx`), mas estudo exige **pessoas**: recrutar 5–10, aplicar tarefas
  e questionário, analisar. Não automatizável. **Entrego o instrumento** (protocolo + questionário SUS-like +
  `analyze_study.py`); a coleta é humana.

### #12 — Narrativa central ✅
- Reescrever intro/contribuições em torno de **uma tese**: "BioSPARQL-NL reduz alucinações em NL→SPARQL
  biomédico por validação sintática (T1, consolidada) e caminha para validação semântica neurosimbólica (T2,
  em avaliação)". Trecho em `revisao_v5_sugestoes.md`.

## Sequência de execução recomendada (por ROI)

1. **Onda 1 (offline, alto ROI):** #3 métricas, #4 erros, #10 exemplos, #6 reprodutibilidade. *(entregue)*
2. **Onda 2 (texto, sem sobrescrever o `.tex`):** #1-reposicionar, #7, #9, #12, #8-esqueleto → `revisao_v5_sugestoes.md`. *(entregue)*
3. **Onda 3 (precisa runtime):** #3-P/R/F1 exato (`build_gold_sets.py`), #1-medir T2, #5-re-run set 52.
4. **Onda 4 (humano):** #2 gold 100–150, #8 preencher literatura, #11 estudo de usuário.

## Itens fora de alcance automático
- **#2, #8, #11** dependem de pessoa (anotação, leitura, recrutamento).
- **#5** limitado por hardware/throttling térmico (físico).
- **T2 C/D** (checker HermiT, verbalizador) seguem **stubbed** (F007/F008) — esta rodada mede só o ganho de A+B.
