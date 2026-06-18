# Roadmap de Apresentação — BioSPARQL-NL

Mapeamento dos 27 slides de `biosparql-nl-apresentacao.pptx` para uma apresentação oral / vídeo de **~12 min**.

**Arco narrativo em 5 atos:**
1. **Problema** (slides 2–4): por que isso importa.
2. **Proposta** (slides 5–11): como o sistema resolve.
3. **Método de avaliação** (slides 12–13): como medimos.
4. **Resultados** (slides 14–25): o que descobrimos.
5. **Síntese** (slide 26): por que importa.

**Tempo total alvo:** ~12 min (média de 26 s/slide; slides-pivô recebem mais tempo, slides de transição menos).

---

## ATO 1 — Problema (≈1:30)

### Slide 1 — Capa (0:00–0:15)
**Falar:** Nome, título do trabalho, orientador, programa.
**Linha:** "Vou apresentar o BioSPARQL-NL, um pipeline que traduz perguntas em português ou inglês para consultas SPARQL sobre bases biomédicas."

### Slide 2 — O desafio (0:15–0:50)
**Falar:** Conecte com o público. Use o exemplo da pergunta clínica como gancho.
**Linha:** "Imagine um médico que precisa cruzar 12 mil doenças com 16 mil sintomas. Os dados existem, mas exigem SPARQL — e isso é uma barreira real."
**Pontos a destacar:** DOID, HPO, HPOA com seus tamanhos.

### Slide 3 — As 3 bases (0:50–1:15)
**Falar:** Contextualize cada base em uma frase.
**Linha:** "Três bases complementares: DOID nomeia as doenças, HPO nomeia os sintomas, HPOA conecta umas às outras."
**Não se prenda:** Slide informativo, vire rápido.

### Slide 4 — A barreira SPARQL (1:15–1:45)
**Falar:** Compare visualmente as duas formas (SPARQL técnico vs pergunta em linguagem natural).
**Linha:** "É isso que queremos automatizar: a tradução da segunda forma para a primeira."
**Transição:** "E é isso que o BioSPARQL-NL faz."

## ATO 2 — Proposta (≈3:30)

### Slide 5 — Proposta (1:45–2:10)
**Falar:** Mostre os 4 diferenciais com ênfase em "roda localmente — seus dados não saem da sua máquina".
**Linha-âncora:** "Privacidade, sem exigir SPARQL do usuário, com validação automática e autocorreção."

### Slide 6 — Arquitetura do pipeline (2:10–2:35)
**Falar:** Anuncie a arquitetura em 6 etapas. Não detalhe ainda — só prepare o terreno.
**Linha:** "Vamos passar por cada uma dessas etapas agora."

### Slide 7 — Etapa 1: NER (2:35–3:00)
**Falar:** Use o exemplo Marfan para ancorar.
**Linha:** "O scispaCy identifica 'síndrome de Marfan' e mapeia para a URI no DOID. Isso evita que a IA precise adivinhar o identificador."

### Slide 8 — Etapa 2: Few-shot (3:00–3:25)
**Falar:** Conceito de "aprender com exemplos similares".
**Linha:** "Para cada pergunta nova, buscamos as 3 mais parecidas no nosso conjunto curado de 52 questões. Isso reduz alucinações."

### Slide 9 — Etapa 3: LLM gera (3:25–3:50)
**Falar:** Liste os 4 modelos testados. Adiante a tensão: "veremos quem ganha".
**Linha:** "Testamos três modelos locais e um comercial como teto de referência."

### Slide 10 — Etapa 4: Validação (3:50–4:25)
**Falar:** O coração do método. Enfatize o loop de autocorreção.
**Linha-âncora:** "Aqui está a inovação principal: se a consulta usa propriedade inexistente, devolvemos o erro ao LLM e ele tenta de novo. Sozinho isso já melhorou o Qwen 9B de 0% para 50%."

### Slide 11 — Exemplo Marfan (4:25–5:15)
**Falar:** Walk-through completo do exemplo concreto.
**Linha:** "Pergunta em inglês, três grafos consultados, fenótipos retornados. Tudo automático."
**Importante:** Esse é um momento de "olha funcionando" — gaste 50s aqui.

## ATO 3 — Método de avaliação (≈45s)

### Slide 12 — Gold standard (5:15–5:40)
**Falar:** 52 questões, anotador único especialista, 3 níveis. Métrica = correção.
**Linha:** "Sem rigor na avaliação, qualquer número é fofoca."

### Slide 13 — 4 modelos (5:40–6:00)
**Falar:** Tabela rápida, foco em "todos os locais cabem em GPU comum".
**Linha:** "Três rodam no seu PC, um na nuvem como referência."

## ATO 4 — Resultados (≈5:00)

### Slide 14 — Primeiros resultados (6:00–6:30)
**Falar:** Anuncie o resultado surpresa.
**Linha-âncora:** "Nemotron 4B venceu o Qwen 9B. Modelo menor superou o maior. Vamos entender por quê."

### Slide 15 — Com vs sem validação (6:30–7:00)
**Falar:** O Qwen 9B é o caso dramático.
**Linha:** "Sem o loop de autocorreção, o Qwen 9B é literalmente inútil — 0% de acertos. Com o loop, 50%."

### Slide 16 — Por dificuldade (7:00–7:25)
**Falar:** Nemotron é uniforme; Qwen vai bem em difícil; Gemma é o mais fraco mas mais rápido.
**Linha:** "Nemotron é o mais confiável; Qwen é melhor em queries complexas com OPTIONAL/FILTER."

### Slide 17 — 52q: Gemma local vs Claude (7:25–7:55)
**Falar:** Apresente o gap de 36,5pp.
**Linha:** "Aqui vemos o custo de não usar a nuvem: 36 pontos percentuais. Vamos discutir esse trade-off."

### Slide 18 — Trade-off privacidade vs precisão (7:55–8:25)
**Falar:** Slide-bandeira do trabalho. Conecte com LGPD / dados de pacientes.
**Linha-âncora:** "Para dados médicos sensíveis, mais precisão pode não compensar enviar para a nuvem. É uma decisão clínica, não só técnica."

### Slide 19 — Ablação (8:25–8:55)
**Falar:** Aponte o resultado contraintuitivo: NER **piora** o Gemma.
**Linha:** "Removendo NER, o Gemma melhora 13pp. Para esse modelo específico, a ligação de entidades injeta ruído. Cada componente precisa ser provado, não assumido."

### Slide 20 — Achado 1: Validação é crítica (8:55–9:20)
**Falar:** Reforce que vale até para o Claude Sonnet.
**Linha:** "O loop ajuda inclusive o melhor modelo da nuvem: 82,7% → 46,2% sem ele."

### Slide 21 — Achado 2: Arquitetura > tamanho (9:20–9:40)
**Falar:** Resuma o ponto contraintuitivo.
**Linha:** "Treinamento importa mais que parâmetros para SPARQL biomédico. Mais B não é mais bom."

### Slide 22 — Interface XAI (9:40–10:00)
**Falar:** Mostre por que a interface importa.
**Linha:** "O usuário vê cada etapa — nada é caixa-preta. Isso é essencial para uso clínico."

### Slide 23 — Limitações (10:00–10:30)
**Falar:** Honestidade reforça credibilidade.
**Linha:** "Hardware limita, convenções de dados limitam, e há variabilidade estocástica. Nada disso é simulação — são limites reais."

### Slide 24 — Comparação 7 modelos (10:30–11:00)
**Falar:** Aponte para o Qwen3-VL como o achado mais animador.
**Linha:** "Qwen3-VL-8B chega a 78,8% — apenas 3,9pp abaixo do Claude. Modelos locais estão fechando o gap rapidamente."

### Slide 25 — QALD-9+ (11:00–11:25)
**Falar:** Generalização parcial.
**Linha:** "Em outro domínio, o pipeline gera SPARQL válido em 80% — mas só 1 resposta perfeita em 30. A arquitetura transfere, a semântica do domínio não."

## ATO 5 — Síntese (≈30s)

### Slide 26 — 5 achados (11:25–11:55)
**Falar:** Recapitule os 5 achados em um fôlego só.
**Linha:** "Validação é essencial. Arquitetura supera tamanho. O gap local-comercial fechou. Há erros irredutíveis. Instruction-following é obrigatório."

### Slide 27 — Obrigado (11:55–12:00)
**Falar:** Convide para perguntas.
**Linha:** "Código e dados estão na pasta de entrega. Obrigado."

---

## Dicas operacionais

- **Antes do dia 1:** ensaie em voz alta uma vez com cronômetro. O ritmo natural é ~25–30s por slide; ajuste onde sobrar ou faltar.
- **Slides-pivô** (gastar mais tempo): 4 (mostrar o problema), 11 (exemplo Marfan), 14 (achado surpresa), 18 (trade-off), 26 (síntese).
- **Slides de transição** (passar rápido): 3, 6, 13, 27.
- **Se o tempo apertar:** corte slides 8 (few-shot), 16 (dificuldade) e 22 (XAI). Ato 4 inteiro precisa caber.
- **Se sobrar tempo:** detalhe mais o slide 11 (Marfan) e o slide 18 (trade-off).
- **Para o vídeo de entrega:** use os "Linha-âncora" como roteiro mínimo. Garante que os 5 achados aparecem mesmo em corte curto.

## Mensagens-chave em uma linha

Se a apresentação for cortada para 60 segundos, estas frases têm que sobreviver:

1. **Problema:** "SPARQL é a barreira entre médicos e bases de doenças."
2. **Método:** "Pipeline com NER, RAG, validação por esquema e autocorreção."
3. **Achado central:** "Nemotron 4B (80%) > Qwen 9B (50%) — arquitetura supera tamanho."
4. **Achado de impacto:** "Validação por esquema é o componente mais crítico do pipeline."
5. **Implicação:** "Modelos locais já viabilizam privacidade + precisão para domínios sensíveis."
