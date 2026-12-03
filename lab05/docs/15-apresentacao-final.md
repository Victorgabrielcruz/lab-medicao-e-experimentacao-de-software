# Lab05 — SQLite: desempenho e durabilidade

Apresentação final para a disciplina de Laboratório de Experimentação de Software, PUC Minas. Demonstração guiada do dashboard, com os oito pontos da seção 8 do enunciado (p. 6).

**Jonathan · Victor · Matheus**

**Duração planejada: 9 min 45 s, com 15 s de margem.**

## Ordem e divisão das falas

| Tempo | Quem fala | Ponto do enunciado | Tela |
|---|---|---|---|
| 0:00–0:50 | Jonathan | 1. Software real, em operação e de alto impacto | Software |
| 0:50–1:45 | Jonathan | 2. Pergunta e caminho escolhido | Pergunta |
| 1:45–3:00 | Jonathan | 3. Sete categorias justificadas | Método |
| 3:00–4:10 | Victor | 4. Conceitos de medição e experimentação | Pergunta → Método |
| 4:10–5:00 | Victor | 5. Reaproveitamento dos Labs 01–04 | Método |
| 5:00–7:20 | Matheus | 6. Resultados e análise | Resultados |
| 7:20–8:30 | Victor | 7. Quatro tipos de ameaças | Ameaças |
| 8:30–9:45 | Matheus | 8. Impacto, limites e fechamento | Impacto |

Os tempos incluem a troca de abas e as passagens de fala. Jonathan tem 3 min, Victor 3 min 10 s e Matheus 3 min 35 s. Uma pessoa opera o dashboard durante toda a demonstração para evitar trocas de tela.

## 1. Software real, em operação e de alto impacto

**Jonathan, 0:00–0:50.** Abra em **Software** e aponte as fontes de adoção.

[Critérios de seleção](01-software-criterios.md) · [Fontes primárias e datas](12-estimativa-impacto.md#evidência-pública-e-data-de-acesso)

## 2. Pergunta de pesquisa e caminho escolhido

**Jonathan, 0:50–1:45.** Abra **Pergunta** e aponte as três comparações.

[Perguntas, GQM e hipóteses](02-pergunta-gqm-hipoteses.md)

## 3. Sete categorias e suas justificativas

**Jonathan, 1:45–3:00.** Abra **Método → Classificação revisada da pesquisa**.

[Classificação revisada e força da evidência](11-categorias-revisadas-conclusoes.md#1-as-7-categorias-revisadas)

## 4. Conceitos de medição e experimentação

**Victor, 3:00–4:10.** Em **Pergunta**, mostre as métricas e suas escalas. Em **Método**, aponte os números do desenho e as cargas; a contagem de medições fica no topo do painel.

[Protocolo da coleta completa](06-coleta-completa.md) · [Validação e dicionário](07-validacao-dicionario-dados.md)

## 5. O que veio dos Labs 01–04

**Victor, 4:10–5:00.** Ainda em **Método**, mostre o quadro de reaproveitamento.

[Reaproveitamento e trabalho novo](11-categorias-revisadas-conclusoes.md#5-o-que-foi-reaproveitado-dos-labs-0104-e-o-que-foi-feito-de-novo)

## 6. Resultados e análise

**Matheus, 5:00–7:20.** Em **Resultados**, use **Coleta completa → escrita → Vazão (M2)** e ative **Escala logarítmica**. Mostre o boxplot e a comparação de medianas com Q1–Q3. Depois localize **Testes de hipótese e tamanho do efeito** e mostre o gráfico de M3 e o placar de rodadas. Se a navegação estiver rápida, volte ao filtro e mude a carga para **leitura** para apontar H2 e H3.

[Descritiva](08-descritiva-graficos.md) · [Testes, pares e intervalos](09-testes-efeitos.md)

## 7. Quatro tipos de ameaças à validade

**Victor, 7:20–8:30.** Abra **Ameaças** e use o seletor de tipo de validade para apontar uma ameaça por tipo.

[Ameaças, evidências e mitigações](10-ameacas-validade.md)

## 8. Impacto, limites e fechamento

**Matheus, 8:30–9:45.** Abra **Impacto** e mostre **escrita → H1 → 10.000 dispositivos → 1 lote por dispositivo/dia**.

[Premissas, cálculo e limites](12-estimativa-impacto.md)

## Preparação e alternativa offline

1. Com as dependências instaladas, em `lab05/`, rode `python -m streamlit run app.py`. Abra a URL do terminal, feche a barra lateral e teste a projeção.
2. Abra **Método** e localize os dois quadros. Em **Resultados**, deixe selecionados **Coleta completa**, **escrita** e **Vazão (M2)**. Em **Impacto**, confira o cenário H1. Volte a **Software** antes de iniciar.
3. Deixe este roteiro aberto localmente, de preferência numa segunda tela. Se o painel falhar, siga a ordem das falas e use os números abaixo. Aos 7:20, passe para Ameaças mesmo que a troca para leitura tenha ficado pendente.

| Comparação | Escrita | Leitura | Mista |
|---|---:|---:|---:|
| H1 · WAL-FULL ÷ DELETE-FULL | 4,97× | 5,40× | 4,96× |
| H2 · WAL-NORMAL ÷ WAL-FULL | 12,03× | 1,016× | 8,70× |
| H3 · DELETE-NORMAL ÷ DELETE-FULL | 1,26× | 0,998× | 1,24× |

Valores de M3 na coleta completa. H2 e H3 em leitura ficaram inconclusivos. No cenário de impacto H1 em escrita, use 2,057 s por lote e 5,713 h equivalentes/dia, com faixa local escalada de [5,607; 5,931] h/dia. [Tabela completa com intervalos](09-testes-efeitos.md#resultados-condicionais-da-coleta-completa) · [Cenário reproduzível](12-estimativa-impacto.md#exemplo-reproduzível-10000-dispositivos-um-lote-por-dia)

## Ensaio cruzado para o trio

Façam uma passada integral com cronômetro, incluindo cliques e transições. Anotem o tempo real nos marcos **3:00**, **5:00**, **7:20** e **9:45**. Se passar de 10 minutos, retirem primeiro a troca ao vivo para leitura e mantenham a interpretação de H2/H3 na fala. Em seguida, cada pessoa explica ao menos um bloco apresentado por cada colega. Alternem quem pergunta e quem responde até todos conseguirem responder sem ler.

- O que o experimento realmente executou?
- O que muda entre H1, H2 e H3?
- Qual é a diferença entre as 360 medições e os 30 pares?
- O que o teste dos sinais e M3 respondem?
- Qual ameaça permanece apesar da aleatorização?
- O que os SELECTs e os resultados de H2/H3 permitem dizer?
- O que significam 5,713 horas equivalentes?
- A equipe mediu perda de dados?
