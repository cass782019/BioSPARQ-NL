# Revisão v5 — sugestões de texto para `biosparql-nl.tex`

> Trechos **prontos para colar** respondendo às sugestões de texto do revisor (#1, #7, #8, #9, #12).
> **Não aplicado automaticamente** ao `.tex` (regra de segurança: não sobrescrever o manuscrito).
> Aplico direto mediante "go". Cada item traz ANTES (texto atual) → DEPOIS (sugerido), com a linha
> aproximada na versão lida.

> Observação importante: o `.tex` atual **já é honesto sobre a T2** — a Seção "Resultados Preliminares
> da Camada T2" reporta a medição **0/6** e que o único ganho de correção é `owl:sameAs`. Logo a
> sugestão #1 do revisor (reposicionar ou avaliar) está **majoritariamente atendida**; abaixo só ajusto
> a consistência das contribuições/abstract para não venderem a T2 além do medido.

---

## #7 — Suavizar o claim de "primeiro sistema"

**Local 1 — Introdução, contribuição (1) (linha ~55).**
ANTES:
> (1) o \textbf{primeiro sistema NL$\rightarrow$SPARQL espec\'{i}fico para DOID+HPO}, incluindo jun\c{c}\~{o}es \textit{cross-graph} com anota\c{c}\~{o}es HPOA --- dom\'{i}nio n\~{a}o abordado na literatura existente;

DEPOIS:
> (1) \textbf{um dos primeiros sistemas NL$\rightarrow$SPARQL espec\'{i}ficos para DOID+HPO+HPOA} (at\'{e} onde investigamos), incluindo jun\c{c}\~{o}es \textit{cross-graph} com anota\c{c}\~{o}es HPOA --- um dom\'{i}nio com pouca cobertura na literatura existente;

**Local 2 — Conclusão (linha ~345).**
ANTES:
> Este trabalho apresentou o BioSPARQL-NL, primeiro pipeline NL$\rightarrow$SPARQL para DOID, HPO e HPOA, ...

DEPOIS:
> Este trabalho apresentou o BioSPARQL-NL, um dos primeiros pipelines NL$\rightarrow$SPARQL voltados a DOID, HPO e HPOA (at\'{e} onde investigamos), ...

---

## #1 / #12 — Reposicionar a T2 e ancorar a tese central

**Local — Introdução, contribuição (6) (linha ~55).**
ANTES:
> (6) uma \textbf{camada de valida\c{c}\~{a}o sem\^{a}ntica neurosimb\'{o}lica} --- ontologia de pontes + materializa\c{c}\~{a}o ELK --- alinhada com princ\'{i}pios neuro-simb\'{o}licos \cite{prenosil2025neurosymbolic} e projetada para reduzir falhas irredut\'{i}veis ao racioc\'{i}nio puramente sint\'{a}tico.

DEPOIS:
> (6) uma \textbf{camada de valida\c{c}\~{a}o sem\^{a}ntica neurosimb\'{o}lica \emph{em avalia\c{c}\~{a}o}} (ontologia de pontes + materializa\c{c}\~{a}o ELK): a verifica\c{c}\~{a}o controlada mostra que o ganho de \emph{corre\c{c}\~{a}o} mensur\'{a}vel hoje restringe-se \`{a} resolu\c{c}\~{a}o de \texttt{owl:sameAs} (componente A), com a integra\c{c}\~{a}o dos componentes C/D e a avalia\c{c}\~{a}o \textit{end-to-end} como trabalho em curso.

**Tese central (sugestão #12) — adicionar 1 frase ao fim do parágrafo da linha ~53**, antes das contribuições:
> Em uma frase, a tese deste trabalho \'{e}: \emph{o BioSPARQL-NL reduz alucina\c{c}\~{o}es em NL$\rightarrow$SPARQL biom\'{e}dico por valida\c{c}\~{a}o sint\'{a}tica (T1, consolidada) e caminha para a valida\c{c}\~{a}o sem\^{a}ntica neurosimb\'{o}lica (T2, em avalia\c{c}\~{a}o)}.

---

## #9 — Limitações → "Ameaças à Validade" (Threats to Validity)

Reorganizar a subseção `\subsection{Limita\c{c}\~{o}es}` (linha ~337) nos quatro eixos canônicos.
O conteúdo já existe (linha ~340); abaixo apenas reagrupado.

```latex
\subsection{Amea\c{c}as \`{a} Validade}
\label{sec:ameacas}

\textbf{Validade interna.} A variabilidade estoc\'{a}stica do LLM (Gemma 3 4B variou $\pm$3 quest\~{o}es
entre execu\c{c}\~{o}es id\^{e}nticas com \texttt{temperature=0.1}) e o \textit{thermal throttling} na rodada
de 52 quest\~{o}es (que degradou o Nemotron Nano a 36,5\%) s\~{a}o artefatos de execu\c{c}\~{a}o, n\~{a}o do
m\'{e}todo; mitiga-se reportando a rodada controlada de 30 quest\~{o}es como base do achado
``arquitetura $>$ tamanho''.

\textbf{Validade externa.} A avalia\c{c}\~{a}o cobre tr\^{e}s ontologias (DOID, HPO, HPOA) e um
\textit{gold standard} de 52 quest\~{o}es; a generaliza\c{c}\~{a}o a outros dom\'{i}nios \'{e} parcial
(QALD-9+: 80\% execut\'{a}vel, F1=0,106). Conven\c{c}\~{o}es idiossincr\'{a}ticas (MIM:/OMIM:) limitam a
transfer\^{e}ncia direta.

\textbf{Validade de construto.} A m\'{e}trica de corre\c{c}\~{a}o baseada em \texttt{expected\_min\_results}
pode aceitar consultas que retornam o m\'{i}nimo esperado com resultados parcialmente incorretos; por isso
adicionamos precis\~{a}o/\textit{recall}/F1 dos resultados, taxa de consulta vazia indevida e a taxonomia de
erros (Se\c{c}\~{a}o~\ref{sec:taxonomia}).

\textbf{Validade de conclus\~{a}o.} As falhas silenciosas (86\% das falhas locais s\~{a}o consultas
v\'{a}lidas com zero resultados) e a aus\^{e}ncia de avalia\c{c}\~{a}o com usu\'{a}rios da interface XAI
restringem a for\c{c}a das conclus\~{o}es sobre utilidade percebida; ambas s\~{a}o endere\c{c}adas como
trabalho futuro.
```

---

## #8 — Ampliar a tabela de estado da arte

A `tab:comparativo` atual (linha ~96) compara 4 sistemas em 7 critérios. O revisor pede mais colunas
(domínio, ontologia biomédica, raciocínio DL, modelos locais, XAI) e mais trabalhos (semantic parsing,
Text-to-SPARQL, KGQA, LLM+KG, RAG+ontologias, validação neurosimbólica).

Esqueleto sugerido (🟢 = preenchido para o nosso sistema; 🔴 LACUNA = exige leitura da literatura):

```latex
\begin{table*}[t]
\centering
\caption{Compara\c{c}\~{a}o estendida de abordagens NL$\rightarrow$SPARQL / KGQA.}
\label{tab:comparativo_ext}
\small
\begin{tabular}{lcccccccc}
\toprule
\textbf{Sistema} & \textbf{Dom\'{i}nio} & \textbf{Gera SPARQL} & \textbf{Ont. biom\'{e}d.} & \textbf{Valida esquema} & \textbf{Autocorre\c{c}\~{a}o} & \textbf{Racioc\'{i}nio DL} & \textbf{Modelos locais} & \textbf{XAI} \\
\midrule
SPARQL-LLM        & Geral & Sim & N\~{a}o & VoID & Sim & N\~{a}o & Parc. & N\~{a}o \\
KG-RAG            & Geral & N\~{a}o & N\~{a}o & --   & N\~{a}o & N\~{a}o & N\~{a}o & N\~{a}o \\
DRAGON-AI         & Ont.  & N\~{a}o & Sim & --   & N\~{a}o & N\~{a}o & N\~{a}o & N\~{a}o \\
% --- LACUNAS: preencher apos leitura ---
Text-to-SPARQL (semantic parsing) & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} \\
KGQA (LLM+KG)     & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} \\
RAG + ontologias  & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} \\
Valida\c{c}\~{a}o neurosimb\'{o}lica & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} & \textcolor{red}{LACUNA} \\
\midrule
\textbf{BioSPARQL-NL} & Biom\'{e}d. & Sim & Sim & Introspec\c{c}\~{a}o & Sim & Sim (T2, em aval.) & Sim (4B--9B) & Sim \\
\bottomrule
\end{tabular}
\end{table*}
```

> Ação humana (sugestão #8, Onda 4): escolher 4–6 trabalhos representativos por linha (semantic parsing,
> Text-to-SPARQL, KGQA, LLM+KG, RAG+ontologias, validação neurosimbólica), lê-los e preencher as LACUNAS.
> Já há base em `references/` (17 PDFs) e `biosparql-nl.bib` (22 refs).

---

## Como integrar as métricas/tabelas geradas (Onda 1)

Incluir no `.tex` (após gerar com os scripts):
```latex
\input{tables/metrics_extended.tex}   % P/R/F1, executavel, vazia indevida (#3)
\input{tables/error_taxonomy.tex}     % taxonomia de 7 categorias (#4)
```
E uma subseção curta de exemplos qualitativos (sugestão #10) a partir de `output/qualitative_examples.md`
(4 casos: acerto simples, acerto cross-graph, falha corrigida pelo loop, caso `owl:sameAs`/T2).

## Checklist de aplicação no `.tex` (mediante "go")
- [ ] #7 suavizar claim (intro contrib. 1 + conclusão)
- [ ] #1/#12 reposicionar contrib. 6 + frase de tese
- [ ] #9 Limitações → Ameaças à Validade (4 eixos)
- [ ] #8 substituir/ampliar tab:comparativo (e preencher LACUNAS — humano)
- [ ] #3/#4/#10 `\input` das tabelas + subseção de exemplos
