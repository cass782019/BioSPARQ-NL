# Exemplos qualitativos — BioSPARQL-NL (sugestão #10 do revisor)

> Quatro casos extraídos **diretamente** dos artefatos de avaliação (`output/eval_*.json`,
> `output2/corrections_report.md`, `data/friction_audit.json`). Nada inventado.
> Pronto para virar uma subseção do artigo (1 figura/listagem por caso).

---

## Caso 1 — Acerto simples (consulta intra-grafo)

**Questão (Q02):** *How many subclasses of cardiovascular disease exist in DOID?*
**Modelo:** claude-sonnet-4 · **Tentativas:** 1 · **Resultado:** `6` ✅

```sparql
SELECT (COUNT(DISTINCT ?subclass) AS ?total) WHERE {
  GRAPH <urn:doid> {
    ?cardiovascular_disease rdfs:label ?label .
    FILTER(CONTAINS(LCASE(?label), "cardiovascular disease"))
    ?subclass rdfs:subClassOf+ ?cardiovascular_disease .
  }
}
```
Caso de baixa fricção: um único grafo (`urn:doid`), ancoragem por `rdfs:label` + caminho de
propriedade `rdfs:subClassOf+`. Ilustra o pipeline acertando de primeira, sem necessidade de loop.

---

## Caso 2 — Acerto cross-graph (a ponte MIM↔OMIM em ação)

**Questão (Q17):** *What are the phenotypes of cystic fibrosis via OMIM source_id?*
**Modelo:** claude-sonnet-4 · **Tentativas:** 1 · **Resultado:** 34 fenótipos ✅

```sparql
SELECT ?phenotype_label WHERE {
  GRAPH <urn:doid> {
    obo:DOID_1485 oboInOwl:hasDbXref ?mim .
    FILTER(STRSTARTS(?mim, "MIM:"))
  }
  BIND(REPLACE(STR(?mim), "^MIM:", "OMIM:") AS ?omim)   # <- ponte MIM -> OMIM
  GRAPH <urn:hpoa> {
    ?disease hpoa:source_id ?omim ;
             hpoa:has_phenotype ?pheno .
  }
  GRAPH <urn:hpo> {
    ?pheno rdfs:label ?phenotype_label .
  }
}
```
Amostra de resultados: *Childhood onset, Infantile onset, Autosomal recessive inheritance, ...*

Demonstra a junção **DOID → HPOA → HPO** atravessando três grafos. O ponto crítico é o
`BIND(REPLACE(..., "^MIM:", "OMIM:"))`: o DOID anota xrefs como `MIM:` e o HPOA usa `OMIM:`.
Sem essa conversão sintática (regra T1) a consulta retorna vazio (ver Caso 4).

---

## Caso 3 — Falha corrigida pelo loop de autocorreção

**Questão (Q11):** *Which diseases are associated with the phenotype arachnodactyly?*
**Modelo:** nvidia/nemotron-3-nano-4b · **Tentativas:** 2 · **Resultado final:** 171 doenças ✅

O loop de autocorreção (validação T1 → feedback → re-geração) recuperou esta questão. No agregado
(`output2/corrections_report.md`), Q11 saiu de `zero_results` (baseline) para acerto após correção
— parte do salto **46,2% → 57,7%** (+11,5 pp) atribuído ao loop.

Consulta final aceita (após correção, com prefixos e predicados saneados):
```sparql
SELECT DISTINCT ?disease_name WHERE {
  GRAPH <urn:hpoa> {
    ?disease hpoa:has_phenotype obo:HP_0001166 ;   # arachnodactyly = HP:0001166
             rdfs:label ?disease_name .
  }
}
```

**Erro silencioso típico que o loop/validador intercepta** (exemplo real, qwen3.5-9b em Q01):
o modelo gerou `?disease oboInOwl:id "DOID_14323"` — predicado/forma inexistente. A validação T1
emitiu `UNDEFINED_PREFIX: oboInOwl` e a execução falhou com
`Unresolved prefixed name: oboInOwl:id` (QueryBadFormed). É exatamente o tipo de alucinação de
esquema que a camada sintática expõe em vez de deixar passar como resposta vazia plausível.

---

## Caso 4 — Falha que só a camada semântica (T2) resolve: `owl:sameAs`

**Questão (Q16):** *Which diseases in DOID have both OMIM and ORPHA cross-references?*
**Categoria de fricção:** `alinhamento_puro` · **Componente T2:** A (ponte `owl:sameAs`)
**Resultado em Fuseki cru:** `0` ❌ (fonte: `data/friction_audit.json`)

A consulta é sintaticamente válida, mas o xref ORPHA não está alinhado no grafo cru; a ponte
(`data/bridge.ttl`) resolve a equivalência via `owl:sameAs` — relação que o *triplestore*
**não infere dinamicamente**.

> ⚠️ Status honesto e já medido no artigo (Seção "Resultados Preliminares da Camada T2"): a verificação
> controlada das 9 irredutíveis mostrou que a **materialização ELK isolada recupera 0 das 6** projetadas.
> Motivos: (i) Q48–Q50 já voltam nos grafos crus ao corrigir o prefixo `hpoa` — a "irredutibilidade"
> era artefato de *namespace*; (ii) Q41/Q51/Q52 não eram avaliáveis (consulta truncada/timeout);
> (iii) a clausura `rdfs:subClassOf+` já é computada dinamicamente pelo Fuseki → materialização dá
> **desempenho, não correção**. O **único ganho de correção atribuível à T2 é a resolução de
> `owl:sameAs`** (componente A), exatamente o caso Q16 acima. É por isso que o artigo reposiciona a
> T2 como extensão **em avaliação** (sugestão #1): o trabalho imediato é integrar os componentes
> C (HermiT) e D (*verbalizer*) e re-avaliar *end-to-end* com o LLM.

---

### Procedência dos exemplos
| Caso | Fonte | Verificável em |
|---|---|---|
| 1 | `output/eval_claude-sonnet-4-20250514.json` | Q02, scenario A |
| 2 | `output/eval_claude-sonnet-4-20250514.json` | Q17, scenario A |
| 3 | `output/eval_nvidia_nemotron-3-nano-4b.json` + `output2/corrections_report.md` | Q11 |
| 3 (erro silencioso) | `output/eval_qwen_qwen3.5-9b.json` | Q01 |
| 4 | `data/friction_audit.json` | Q50, `bridge_smoke_test` |
