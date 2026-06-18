# Revisão multi-IA — BioSPARQL-NL (2026-06-18)

Revisores: **Gemini 2.5 Pro**, **GPT-5.5 (Codex)**, **DeepSeek-Reasoner**, **Claude (auditoria de dados + código)**.
Fonte revisada: `output/relatorio/biosparql-nl.tex` + dados em `output/` e `data/`.

## 1. Veredito de integridade dos dados (auditoria Claude)

**Correção (auditoria profunda do 4º revisor):** as **tabelas de resultados batem 100% célula a célula** (verificado abaixo), MAS **5 números em prosa NÃO têm artefato de apoio** — ver §1b. Minha 1ª passada checou só as tabelas; a auditoria de arquivos pegou os claims de texto.

### 1a. Tabelas — todas conferem exatamente:

| Claim | Paper | Fonte | OK |
|---|---|---|---|
| Tab. 30q (syn/exec/corr/tempo/tent.) — Gemma/Nemotron/Qwen | 96,7/70/46,7… | `evaluation_multi_model.json` | ✓ |
| Tab. impacto validação 30q (0,0 / −6,7 / +50 pp) | idem | idem | ✓ |
| Tab. 52q 7 modelos (overall + fácil/médio/difícil + syn) | todas | `eval_*_52q.json` `scenario_a` | ✓ |
| Impacto validação 52q (−21,2 / −36,5 pp) | idem | `scenario_b` | ✓ |
| Ablação Gemma (6 configs) | 50/63,3/46,7/46,7/50/66,7 | `ablation_google_gemma-3-4b.json` | ✓ |
| QALD-9+ (80% exec=24/30, F1 0,106, 3,3%=1/30) | idem | `eval_qald9plus_*.json` | ✓ |
| Bridge 8.313 (6.089 MIM + 2.224 ORPHA), 13 excluídos | idem | `bridge.ttl` / `bridge_excluded.json` | ✓ |
| Materialização 1.274.754 triplas | idem | `materialization_metrics.json` | ✓ |
| T2 A/B N=3 Δ=+1,3±1,8pp | idem | `t2_ab_aggregate.json` (1,27±1,79) | ✓ |
| HermiT módulo STAR 13s consistente | idem | `consistency_report.json` | ✓ |
| Marfan 71 fenótipos (via bind = via inferred) | idem | `materialization_metrics.json` | ✓ |
| Gold standard 52q (13 fácil/18 médio/21 difícil) | idem | `questions.json` | ✓ |

### 1b. Números em PROSA sem artefato de apoio (auditoria profunda — CRÍTICO)

A auditoria de arquivos recomputou os claims de texto. **5 não são reproduzíveis:**

| Claim (local) | Paper | O que o arquivo dá | Verdito |
|---|---|---|---|
| "86% das falhas locais são válidas-mas-vazias" (§Limitações) | 86% | recomputado: 20,5% (52q) / 45,9% (30q) / 100% (entre executadas) — **nenhum arquivo dá 86%** | **REFUTADO/sem fonte** |
| Prompt-injection "degradou 48/52→40/52, −15,4pp" (abstract, §T2res) | −15,4pp | **nenhum arquivo contém 40/52, −15,4 nem um experimento de "prompt injection"**; `t2ab_on/off` = 48/52 ambos | **REFUTADO/sem fonte** |
| Nemotron 52q "36,5% correção, 53,8% sintática (throttling)" (§Limitações) | 36,5%/53,8% | **não existe eval 52q do Nemotron** (só 30q). Throttling só qualitativo em `factibilidade_revisor.md` | **REFUTADO/sem fonte** |
| "hint disparou em 2 de 156 instâncias" (§T2res) | 2/156 | nenhum artefato registra contagem de disparo do hint | **sem fonte** |
| κ inter-anotador (abstract, §intro, §pipeline) | "validado por Cohen's κ" | `inter_annotator.py` existe mas exige `annotations_b.json` (ausente)+Fuseki; nunca rodou; `inter_annotator_agreement.json` não existe | **REFUTADO** (método nunca executado) |
| "gap 3,9pp" (×4: abstract, L280/297/347) | 3,9pp | 82,69−78,85 = **3,84 → 3,8pp** | erro de arredondamento |
| Taxonomia "7 categorias" (REPRO) | 7 | `error_taxonomy.tex` tem **8** linhas (c/ "Outro") e **a tabela nunca é `\input` no `.tex`** | inconsistente |

**Provenance:** `materialization_metrics.json` tem `timings_seconds` todos = 0.0 (rerun `--skip-materialize`) — checksums reais, mas a "regeneração" não é evidenciada por tempo.

**Confusão de modelo (clareza/correção):** rodada 30q usa **Qwen3.5-9B**; rodada 52q usa **Qwen3-VL-8B** — modelos DIFERENTES, nunca esclarecido. Leitor pode achar que o 9B subiu para 78,8%.

**Mismatch de snapshot (validade de construto):** T1 usa ontologias de **maio/12**; bridge/materialização/consistência usam **junho/16** (SHA-256 diferentes). As 9 falhas foram auditadas no DOID de maio, mas a recuperação T2 testada nos grafos de junho — alvo móvel.

**Drift em doc (re-confirmado):** `REPRODUCIBILITY.md` diz **8.311** sameAs e **15** MIM excluídos; real = **8.313** e **13**. Corrigir — é o pacote citável.

## 2. Consenso dos revisores (≥3 IAs concordam → alta confiança, prioridade máxima)

1. **[CRÍTICO] Valor do Cohen's κ ausente** (Gemini, GPT-5.5, DeepSeek). Paper afirma "validado por concordância inter-anotador (Cohen's κ)" mas nunca dá o número.
   - *Adjudicação Claude:* `src/evaluation/inter_annotator.py` **calcula** κ, mas `output/inter_annotator_agreement.json` **não existe** no repo — o valor nunca foi materializado. Ou rodar e reportar κ (por estrato + global), ou declarar que o gold é de autor único e justificar.
2. **[CRÍTICO/ALTO] Resultados single-run sem IC, com variabilidade ±3 questões (~10pp)** (Gemini, GPT-5.5, DeepSeek). Comparações como Nemotron 80% vs Qwen 50% podem ser ruído. Rodar N=3–5 com seeds e reportar média±desvio, ou rebaixar conclusões para "indícios".
3. **[ALTO] Sem testes de significância / IC** para diferenças pequenas (GPT-5.5, DeepSeek). Ex.: 78,8% vs 82,7% (gap 3,9pp), 52 questões. Usar McNemar (pareado) + IC binomial/bootstrap, ou evitar linguagem de "fechamento do gap".
4. **[ALTO] `expected_min_results` é proxy fraco de correção** (Gemini, GPT-5.5, DeepSeek). Mede recall, não precisão/equivalência semântica. Complementar com P/R/F1 amostral ou auditoria manual; assumir explicitamente em Limitações.
5. **[ALTO] Overclaim "arquitetura > tamanho"** a partir de 1 par (Nemotron 4B vs Qwen 9B) (Gemini, GPT-5.5, DeepSeek). Reformular: "neste conjunto, um 4B específico superou um 9B específico".
6. **[ALTO] Confound de thermal throttling** na rodada 52q do Nemotron (GPT-5.5, DeepSeek). Separar nitidamente "comparação controlada 30q" de "exploratória sob limite de hardware".
7. **[ALTO] zero-shot (66,7%) > full pipeline (50%) está subexplorado** (Gemini, GPT-5.5). Elevar a achado principal: complexidade ótima do pipeline pode ser inversa ao tamanho do modelo.
8. **[MÉDIO] Componentes C/D "em curso" apresentados como parte do sistema** (Gemini, GPT-5.5, DeepSeek). Mover para Trabalhos Futuros; na Tab. T2 marcar com asterisco "planejado, não avaliado".
9. **[MÉDIO] Ablação só Gemma/30q generalizada para "LLMs compactos"** (GPT-5.5, DeepSeek). Limitar ao Gemma ou rodar ablação em ≥1 modelo a mais.
10. **[MÉDIO] "Primeiro NL→SPARQL para DOID+HPO"** precisa de "até onde sabemos" + critério de busca (GPT-5.5, DeepSeek).
11. **[MÉDIO] Disponibilidade de artefatos** (código/prompts/seeds/quantização) não citada no paper (GPT-5.5, DeepSeek). Incluir link/DOI ou apêndice.
12. **[BAIXO/MÉDIO] Abstract denso demais** para paper curto (Gemini, GPT-5.5, DeepSeek). Narrar problema→T1/T2→achado-chave→conclusão; deixar T2-negativo numa frase final.
13. **[BAIXO] Figura `image.png`** — nome genérico, conferir empacotamento LaTeX (Gemini, GPT-5.5, DeepSeek).
14. **Enquadramento do resultado T2 negativo: é força, não falha** (Gemini, GPT-5.5, DeepSeek concordam). Vender como "lição empírica: materialização não substitui modelagem correta de junções"; dar espaço proporcional (não dominar a introdução).

## 3. Achados solo + adjudicação Claude

- **[GPT-5.5 solo, ALTO→rebaixado MÉDIO] Vazamento few-shot (índice = gold avaliado).**
  *Adjudicação:* `run_evaluation.py:25` passa `question_id=q["id"]` e `retrieve_examples(..., exclude_id)` exclui a própria questão — **leave-one-out ativo, sem vazamento**. Mas o paper **não menciona** isso. Fix editorial: declarar explicitamente "leave-one-out retrieval" (um revisor levantará exatamente essa dúvida).
- **[DeepSeek solo, MÉDIO] Quantização do LM Studio não reportada** (Q4_K_M? Q8?). Afeta reprodutibilidade — incluir.
- **[GPT-5.5 solo, MÉDIO] Denominador das "9 falhas irredutíveis" é confuso** ("recupera 0 das 6"; 3 deixam de ser irredutíveis após corrigir prefixo). Tabela curta: causa final por questão (erro de dados / de consulta / limite de raciocínio).
- **[DeepSeek solo, BAIXO] Discussão ética/supervisão humana** (falhas silenciosas enganam clínico) — 1 frase em Limitações.
- **[Gemini solo, ALTO] Efeito negativo da validação no Nemotron (−6,7pp) sem hipótese.** Adicionar análise qualitativa breve.

## 4. Falsos positivos (descartar)

- **DeepSeek #16 — "datas maio/2026 e junho/2026 são typo"**: data atual do sistema é 2026-06-18; são reais.
- **DeepSeek #13 — "figura image.png ausente"**: existe (`output/relatorio/arquitetura.png` / `fig1.jpg`); era só a cópia de revisão sem imagem.

## 5. Recomendação agregada

| Revisor | Veredito |
|---|---|
| Gemini 2.5 Pro | **Accept** (condicional a κ + multi-run) |
| GPT-5.5 (Codex) | **Accept com revisões obrigatórias** |
| DeepSeek-Reasoner | **Major revision** |
| Claude (auditoria dados+código) | **Tabelas sólidas, mas 5 números em prosa sem fonte** → integridade afetada, não só reporte |

**Síntese:** o núcleo (T1 + avaliação multi-modelo + ablação + QALD) é defensável e as tabelas conferem 100%. Mas a auditoria profunda eleva o risco: parte da narrativa (86%, −15,4pp, 36,5%/53,8%, 2/156, κ) cita números precisos sem artefato — ironicamente, o mesmo problema (saída confiante não-verificável) que o paper critica nos LLMs.

**Mínimo inegociável antes de submeter:**
1. **κ:** rodar e reportar valor, OU remover o claim/citação e assumir gold de autor único.
2. **86% falhas silenciosas:** definir denominador exato e recomputar (nenhuma interpretação dá 86% hoje).
3. **Deltas negativos sem fonte (−15,4pp; Nemotron 52q 36,5%/53,8%; hint 2/156):** anexar o JSON da corrida OU rebaixar para "observado informalmente" sem pp exato.
4. **Incerteza estatística:** multi-run média±desvio nas comparações-chave + IC/McNemar; deltas <~10pp(30q)/~6pp(52q) são ruído.
5. **`expected_min_results`:** complementar com P/R/F1 real (infra existe: `build_gold_sets.py`) ou assumir viés pra cima em Ameaças à Validade.
6. **Suavizar** "arquitetura>tamanho" (1 par, e o desempate Nemotron-52q é justo a corrida descartada) e corrigir "3,9pp"→3,8pp.
7. **Esclarecer** que Qwen3.5-9B (30q) ≠ Qwen3-VL-8B (52q).
8. **C/D** → Trabalhos Futuros (tirar de contribuições e da Tab. 2).
9. **Corrigir** `REPRODUCIBILITY.md` (8.313/13) e o snapshot mismatch maio/junho.

Detalhe por achado: PART A (25 linhas de verificação) + PART B (14 achados rankeados) do revisor Claude, mais os 24 do GPT-5.5, 20 do DeepSeek, 10 do Gemini — todos refletidos acima.
