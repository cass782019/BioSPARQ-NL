# Protocolo de avaliação da interface XAI (sugestão #11)

> Estudo leve com **5–10 participantes** para medir clareza, confiança, utilidade da explicação e
> capacidade de identificar erro. Instrumento pronto; a **coleta com pessoas é etapa humana**.

## Objetivo
Avaliar se a interface XAI (consulta SPARQL, entidades, status de validação, tabela de resultados,
timing) ajuda o usuário a (a) entender a resposta e (b) **detectar uma resposta errada**.

## Participantes
- 5–10 pessoas com algum letramento em dados biomédicos (pós-graduandos, bioinformatas, clínicos-pesquisadores).
- Consentimento informado (anexo `consent.md` — a criar conforme a política da instituição).

## Materiais
- Frontend rodando (`frontend/` + `src/api/server.py`; ver CLAUDE.md).
- 6 tarefas pré-selecionadas, das quais **2 contêm resposta incorreta plantada** (ex.: consulta válida
  com 0 resultados — falha silenciosa; ou junção cross-graph errada que retorna lista plausível porém errada).
  Sugestão de casos a partir de `output/qualitative_examples.md` e `data/friction_audit.json`.

## Roteiro (por participante, ~20 min)
1. Treino (1 tarefa, não pontuada): familiarização com o painel XAI.
2. 6 tarefas: para cada uma, o participante (i) lê a pergunta, (ii) inspeciona o painel, (iii) decide se a
   resposta está **correta/incorreta** e justifica, (iv) responde os itens Likert.
3. Questionário final (SUS-like) — ver `questionnaire.md`.

## Métricas
- **Acurácia de detecção de erro**: fração das 2 tarefas com erro plantado corretamente identificadas.
- **Clareza, Confiança, Utilidade**: médias Likert 1–5 (ver questionário).
- **Tempo por tarefa** (opcional; o próprio painel já expõe timing do sistema).
- **SUS score** (0–100) como usabilidade global.

## Saída
Respostas em `responses.csv` (uma linha por participante×tarefa + linha-resumo do SUS). Análise:
`PYTHONPATH=. .venv/Scripts/python.exe -m docs.xai_user_study.analyze_study --csv docs/xai_user_study/responses.csv`
(ou caminho equivalente). Resultados entram numa subseção "Avaliação da interface XAI" do artigo.

## Ameaças à validade (a reportar)
- Amostra pequena (5–10): tratar como estudo **exploratório/formativo**, não confirmatório.
- Vieses de seleção e de aprendizado (mitigado pela tarefa de treino).
