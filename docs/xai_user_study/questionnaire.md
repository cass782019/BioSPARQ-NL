# Questionário — avaliação da interface XAI

Escala Likert de 1 (discordo totalmente) a 5 (concordo totalmente), salvo indicação.

## Por tarefa (repetir para as 6 tarefas)
- **T-correto**: "Julguei a resposta como CORRETA / INCORRETA." (registrar a escolha + se acertou o gabarito)
- **C1 (Clareza)**: "A consulta SPARQL e as entidades exibidas deixaram claro o que o sistema buscou."
- **C2 (Clareza)**: "A tabela de resultados foi fácil de interpretar."
- **F1 (Confiança)**: "O status de validação aumentou minha confiança na resposta."
- **U1 (Utilidade)**: "O painel me ajudou a decidir se a resposta estava certa ou errada."
- **E1 (Detecção de erro)**: "Consegui perceber sinais de que a resposta poderia estar errada." (quando aplicável)

## Final (SUS-like, 10 itens — alternam positivo/negativo)
1. Eu usaria esta interface com frequência para consultar as ontologias.
2. A interface é desnecessariamente complexa. (negativo)
3. A interface foi fácil de usar.
4. Eu precisaria de apoio técnico para usar esta interface. (negativo)
5. As funções da interface estão bem integradas.
6. Há muita inconsistência na interface. (negativo)
7. A maioria das pessoas aprenderia a usar isto rapidamente.
8. A interface é incômoda de usar. (negativo)
9. Senti-me confiante usando a interface.
10. Precisei aprender muita coisa antes de conseguir usar. (negativo)

## Formato do `responses.csv`
Cabeçalho sugerido (uma linha por participante×tarefa):
```
participant,task,error_planted,judged_incorrect,correct_detection,C1,C2,F1,U1,E1,time_s
```
Mais uma linha por participante com o SUS (task = "SUS", colunas Q1..Q10 em C1..):
```
participant,task,...,sus1,sus2,sus3,sus4,sus5,sus6,sus7,sus8,sus9,sus10
```
O `analyze_study.py` aceita esse layout (ver cabeçalho do script).
