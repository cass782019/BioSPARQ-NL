# Glossário — BioSPARQL-NL

Dicionário de termos e explicações para apoiar a leitura do artigo e a apresentação.

---

## 1. Web Semântica e ontologias

**Ontologia.** Artefato formal que representa o conhecimento de um domínio como classes (tipos de coisas), propriedades (relações) e indivíduos. No artigo, ontologias biomédicas codificam doenças e fenótipos de forma legível por máquina.

**OWL (Web Ontology Language).** Linguagem padrão do W3C para descrever ontologias. Permite expressar hierarquias, restrições e relações entre classes. As ontologias DOID e HPO usadas no projeto são distribuídas em OWL.

**RDF (Resource Description Framework).** Modelo de dados em forma de triplas `<sujeito> <predicado> <objeto>`. Toda informação fica decomposta em fatos atômicos sobre URIs.

**URI.** Identificador único usado em RDF para nomear classes, propriedades e instâncias (ex.: `obo:DOID_0060618` para a síndrome de Marfan).

**Triplestore.** Banco de dados especializado em armazenar e consultar triplas RDF. O projeto usa o **Apache Jena Fuseki**.

**Named graph (grafo nomeado).** Mecanismo para agrupar conjuntos de triplas dentro do mesmo triplestore sob uma URI. No projeto, DOID, HPO e HPOA ficam em grafos separados (`urn:doid`, `urn:hpo`, `urn:hpoa`).

**SPARQL.** Linguagem padrão do W3C para consulta sobre RDF. Estrutura tipo SQL com `SELECT`/`WHERE` operando sobre padrões de triplas.

**Introspecção SPARQL.** Técnica em que consultas SPARQL são usadas sobre o próprio grafo para descobrir quais classes e propriedades existem — sem depender de arquivos OWL externos. Base do mecanismo de extração de esquema do projeto.

**SHACL / ShEx.** Linguagens padrão para validar dados RDF contra um esquema. Não foram usadas no projeto, que adotou introspecção em vez delas.

**VoID (Vocabulary of Interlinked Datasets).** Vocabulário para descrever metadados de datasets RDF. Usado pelo SPARQL-LLM, citado como trabalho relacionado.

## 2. Ontologias biomédicas usadas

**DOID (Disease Ontology).** Ontologia com 12.000+ classes de doenças organizadas em hierarquia (ex.: diabetes → doença metabólica). Possui referências cruzadas para MeSH, OMIM e ICD.

**HPO (Human Phenotype Ontology).** Ontologia com 16.000+ termos descrevendo fenótipos anormais humanos (sintomas, achados clínicos), como *Arachnodactyly* ou *Ectopia lentis*.

**HPOA (HPO Annotations).** Conjunto de 320.000+ associações doença↔fenótipo. Distribuído originalmente em TSV; convertido para RDF/Turtle no projeto.

**MIM / OMIM.** Identificadores OMIM (Online Mendelian Inheritance in Man) para doenças genéticas. A **incompatibilidade `MIM:` (no DOID) vs `OMIM:` (no HPOA)** é a fonte das maiores dificuldades de junção *cross-graph*.

**Cross-graph join.** Junção entre triplas armazenadas em grafos nomeados distintos. No projeto, é usado para responder perguntas que combinam doença (DOID) + sintoma (HPO) via anotação (HPOA).

## 3. LLMs e técnicas de geração

**LLM (Large Language Model).** Modelo neural de linguagem treinado em texto. No projeto, usado para gerar consultas SPARQL a partir de perguntas em linguagem natural.

**Parâmetros (4B, 8B, 9B).** "B" = bilhões. Mede o tamanho do modelo. Modelos maiores tipicamente exigem mais memória de GPU.

**Instruction-following.** Capacidade do modelo de seguir instruções no prompt. Modelos antigos como BioGPT e BioMedLM (estilo GPT-2) não foram treinados para isso, o que explica o desempenho 0% no projeto.

**Few-shot learning.** Estratégia de incluir poucos exemplos no prompt antes da pergunta, para que o modelo "aprenda o padrão" desejado. No projeto: 3 exemplos similares são adicionados.

**Zero-shot.** Variante sem nenhum exemplo no prompt. Usada no estudo de ablação como linha de base.

**RAG (Retrieval-Augmented Generation).** Padrão em que, antes de gerar resposta, o sistema busca informação relevante numa base e injeta no prompt. Combate alucinações.

**Embedding.** Representação numérica densa (vetor) de um texto, em que textos semanticamente próximos ficam geometricamente próximos.

**Sentence-BERT.** Modelo que produz embeddings de frases. Usado no projeto para encontrar perguntas similares no *gold standard*.

**FAISS.** Biblioteca para busca eficiente de vizinhos mais próximos em vetores. Indexa os embeddings do *gold standard*.

**Fine-tuning.** Treinamento adicional de um LLM em um domínio específico (ex.: Llama3-Med42 é o Llama3 ajustado em texto médico).

**Temperature.** Parâmetro de amostragem do LLM. `temperature=0.1` reduz a aleatoriedade, deixando a saída mais determinística — mas não 100% (ver "Variabilidade estocástica" nas Limitações).

**LM Studio.** Aplicação desktop que serve LLMs locais via API HTTP. Usada no projeto para rodar Gemma, Nemotron e Qwen no PC do usuário.

## 4. PLN biomédico

**NER (Named Entity Recognition).** Reconhecimento de entidades nomeadas — identificar menções a doenças, sintomas, genes etc. num texto.

**scispaCy.** Biblioteca de PLN baseada em spaCy, treinada em texto biomédico. No projeto, identifica menções como "síndrome de Marfan" e liga a URIs do DOID.

**Entity linking (ligação de entidades).** Passo seguinte ao NER: associar a menção textual ao identificador correto na ontologia (ex.: "Marfan" → `obo:DOID_0060618`).

## 5. Pipeline BioSPARQL-NL

**Esquema ontológico.** Conjunto de classes, propriedades, domínios e contradomínios extraído por introspecção SPARQL do triplestore. Inserido no prompt e usado para validar a consulta gerada.

**Validação por esquema.** Etapa que verifica se a consulta SPARQL gerada referencia apenas classes e propriedades existentes no esquema extraído.

**Loop de autocorreção.** Quando a validação falha, a mensagem de erro é reanexada ao prompt e o LLM gera nova tentativa. Máximo de 2 tentativas no projeto.

**Tentativas (avg_attempts).** Média de iterações do loop de autocorreção. Valores >1 indicam que a validação rejeitou e o modelo refez. Qwen 3.5 chegou a 2,23.

**Interface XAI (Explainable AI).** Interface web (React + FastAPI) que expõe cada etapa do pipeline para inspeção: entidades reconhecidas, exemplos recuperados, SPARQL gerado, status de validação, resultados. Evita comportamento de caixa-preta.

**BIND / REPLACE (em SPARQL).** Construções usadas para normalizar identificadores em tempo de consulta — no projeto, transformam `MIM:` em `OMIM:` para permitir a junção entre DOID e HPOA.

## 6. Avaliação e métricas

**Gold standard.** Conjunto de pares (pergunta, SPARQL esperado, resultado mínimo esperado) validado manualmente. No projeto: 52 questões curadas e revisadas por um anotador especialista.

**Cohen's κ (kappa).** Medida de concordância entre avaliadores, descontando o acerto por acaso. Métrica de validação de *gold standard* com múltiplos anotadores; no projeto, a concordância inter-anotador permanece como trabalho futuro.

**Sintaxe válida (syntactic_rate).** Proporção de consultas que são SPARQL gramaticalmente correto (parseável), independentemente de retornarem resultados.

**Execução bem-sucedida (execution_rate).** Proporção de consultas que rodaram no Fuseki sem erro de runtime.

**Correção (correctness_rate).** Métrica principal: proporção de consultas que retornaram ao menos o número mínimo esperado de resultados. Aproximação computacional para "a resposta está correta?".

**Spot check.** Verificação manual de uma amostra das respostas para validar que `correctness_rate` reflete acerto real.

**F1.** Média harmônica entre precisão e revocação dos resultados. Usada no QALD-9+ para comparar conjuntos de resposta.

**Exact match.** Proporção de respostas idênticas ao gabarito. Métrica mais estrita que F1.

**pp (pontos percentuais).** Diferença absoluta entre dois percentuais. "+50pp" significa subir 50 unidades absolutas, não 50% relativos.

## 7. Modelos avaliados

**Gemma 3 4B.** Modelo geral do Google, 4 bilhões de parâmetros. Baseline local mais rápido (4,3s/consulta).

**Nemotron Nano 4B.** Modelo da NVIDIA, 4B parâmetros. Surpresa do estudo: 80% de correção nas 30 questões primárias, superando o Qwen 9B.

**Qwen 3.5 9B.** Modelo da Alibaba, 9B parâmetros. Sem validação atinge 0% — depende fortemente do loop de autocorreção.

**Qwen3-VL-8B.** Modelo multimodal mais recente do Qwen. Melhor modelo local nas 52 questões (78,8%), a 3,9pp do Claude Sonnet.

**Claude Sonnet 4.** Modelo comercial da Anthropic. Usado como *upper bound* de referência: 82,7% de correção, 100% de sintaxe válida.

**BioGPT 1.5B.** LLM biomédico antigo, estilo GPT-2, sem *instruction-following*. Atinge 0% no projeto — incapaz de seguir o prompt.

**BioMedLM 2.7B.** Idem BioGPT, mesma limitação arquitetural. 0% no projeto.

**OpenBioLLM-8B.** LLM biomédico baseado em Llama3. *Instruction-following* fraco: 57,7% de correção, mas só 61,5% de sintaxe válida.

**Llama3-Med42-8B.** Llama3 com *fine-tuning* médico forte. 67,3% de correção, 90,4% de sintaxe — demonstra que ajuste biomédico ajuda quando o *instruction-following* está bem feito.

## 8. Estado da arte (trabalhos comparados)

**SPARQL-LLM.** Sistema do SIB Swiss Institute of Bioinformatics. Usa RAG, VoID e autocorreção, mas foca em federação multi-endpoint, sem suporte a junções *cross-graph* DOID+HPO+HPOA.

**KG-RAG.** Sistema que injeta subgrafos no prompt para QA biomédico, mas **não gera SPARQL** — produz respostas em linguagem natural diretamente.

**DRAGON-AI.** Sistema de RAG dinâmico para navegação em ontologias. Foca em fornecer contexto ontológico ao LLM.

**Neuro-simbólico.** Família de abordagens que combinam o aprendizado dos LLMs com restrições formais (esquemas, regras lógicas). Defendida por Prenosil et al. (2025) como necessária para uso clínico confiável.

## 9. Benchmarks externos

**QALD-9+.** Benchmark público multilíngue de QA sobre KGs (DBpedia/Wikidata). Usado para testar a generalização do pipeline a outro domínio sem adaptação.

**DBpedia.** KG derivado da Wikipedia, em RDF. Endpoint usado no teste de generalização do QALD-9+.

## 10. Outros

**LGPD.** Lei Geral de Proteção de Dados (Brasil). Restringe o envio de dados pessoais a serviços externos — uma das motivações práticas para rodar LLMs localmente.

**Trade-off privacidade vs precisão.** No projeto: Gemma local entrega 46,2% com privacidade total; Claude na nuvem entrega 82,7% mas exige envio dos dados. Qwen3-VL-8B reduz esse gap para 3,9pp.

**Ablação.** Metodologia que remove um componente do sistema por vez para medir sua contribuição isolada. Aplicada ao Gemma 3 4B e Nemotron Nano sobre 30 questões.

**Sintaxe vs semântica.** No QALD-9+, o pipeline gera SPARQL válido em 80% (sintaxe transfere), mas só 1 resposta perfeita em 30 (semântica não transfere sem exemplos do domínio).

**Falha silenciosa.** Consulta sintaticamente válida que executa e retorna zero resultados — não há erro a reportar ao usuário, mas a resposta está errada. 86% das falhas locais são deste tipo.

**Erro irredutível.** 9 das 52 questões falham mesmo com Claude Sonnet — limites intrínsecos dos dados (convenções idiossincráticas, complexidade combinatória).
