# Lab05 — SQLite: desempenho e durabilidade

Rascunho da #313, na ordem dos oito pontos da seção 8 do enunciado (`lab05.pdf`, p. 6). Formato proposto: demonstração guiada do dashboard com oito blocos de fala. Orçamento de **9 min 45 s**, com **15 s de margem**. A divisão abaixo é uma sugestão para o trio.

| Tempo | Pessoa | Ponto da seção 8 | O que mostrar |
|---|---|---|---|
| 0:00–0:50 | Jonathan | 1. Software e impacto | Software e fontes de adoção |
| 0:50–1:45 | Jonathan | 2. Pergunta e caminho | Pergunta de pesquisa e H1–H3 |
| 1:45–3:00 | Jonathan | 3. Sete categorias | Classificação revisada no Método |
| 3:00–4:10 | Víctor | 4. Conceitos teóricos | Métricas, fatores e unidade de análise |
| 4:10–5:00 | Víctor | 5. Reaproveitamento | Quadro dos Labs 01–04 no Método |
| 5:00–7:20 | Matheus | 6. Resultados | Comparação de medianas e gráfico de M3 |
| 7:20–8:30 | Víctor | 7. Ameaças à validade | Quadro dos quatro tipos |
| 8:30–9:45 | Matheus | 8. Impacto e limites | Cenário de escrita H1 |

## 1. Software real, em operação e de alto impacto

“O SQLite é um motor SQL embarcado. No experimento, o motor que vem no Python executou consultas e gravou arquivos de banco localmente. É um software mantido e em uso em produtos como Android e navegadores. O Google reportou mais de 3 bilhões de dispositivos Android ativos em maio de 2025. Os autores do SQLite estimam mais de 1 trilhão de bancos ativos. Uma pessoa pode usar vários dispositivos, e cada dispositivo pode conter vários bancos.”

[Evidências de seleção](01-software-criterios.md) · [Números, fontes primárias e datas](12-estimativa-impacto.md#evidência-pública-e-data-de-acesso)

## 2. Pergunta de pesquisa e caminho escolhido

“Queríamos saber quanto desempenho muda ao trocar a configuração padrão e em que momento a troca altera a garantia de durabilidade. Escolhemos um experimento controlado local, com apoio da documentação oficial. Cruzamos DELETE e WAL com FULL e NORMAL. H1 troca o journal mantendo FULL. H2 troca a sincronização dentro de WAL. H3 faz a mesma troca dentro de DELETE. Repetimos as comparações em escrita, leitura e mista.”

[Pergunta, GQM e hipóteses](02-pergunta-gqm-hipoteses.md)

## 3. Sete categorias e suas justificativas

“A natureza é **aplicada**, porque a decisão é qual configuração usar. O objetivo é **explicativo para os efeitos locais e descritivo para os mecanismos**, porque manipulamos os fatores, mas não contamos sincronizações diretamente. A abordagem é **quantitativa** para desempenho, com durabilidade discutida qualitativamente. O procedimento é **experimental com apoio documental**, pelas configurações manipuladas e pelas garantias consultadas. O recorte é **transversal**, feito numa sessão. O controle é **de laboratório e parcial**, com banco inicial e ordem controlados, mas com atividade do sistema operacional. O nível de evidência é **moderado para a direção na escrita e na mista e fraco para a leitura**, devido ao desenho da carga, à máquina única e à ausência de replicação formal.”

[Classificação revisada e justificativas](11-categorias-revisadas-conclusoes.md#1-as-7-categorias-revisadas)

## 4. Conceitos de Medição e Experimentação

“No GQM, partimos da decisão de configuração e ligamos as perguntas a três métricas de desempenho do produto. Medimos o tempo de cada execução em segundos (M1), derivamos operações por segundo (M2) e comparamos medianas de vazão por uma razão (M3). A escala de razão admite médias, dispersão e razões. Cada execução é uma observação. Em cada rodada aleatorizamos as combinações e usamos a mesma sequência da carga nas quatro configurações, o que sustenta a comparação pareada. O piloto ajudou a planejar a coleta. A execução completa teve 360 medições, 36 aquecimentos descartados e 23 observações sinalizadas, todas preservadas. A durabilidade acompanha a leitura da vazão para evitar otimizar apenas o indicador mensurável.”

[GQM e armadilhas de medição](02-pergunta-gqm-hipoteses.md) · [Protocolo e coleta](06-coleta-completa.md) · [Validação](07-validacao-dicionario-dados.md)

## 5. O que veio dos Labs 01–04

“Do Lab01 reaproveitamos o fluxo de sprint, Kanban e PR. Do Lab02, piloto, tratamentos, ordem controlada, pares e Holm. Do Lab03, validação, dados versionados com hashes e reprodução. Do Lab04, escolha do teste pelos pressupostos, binomial exato e dashboard testado. O novo é o benchmark de SQLite em execução, com cargas determinísticas e checagem dos PRAGMAs, além da razão de vazões com bootstrap pareado e da auditoria temporal.”

[Mapa de reaproveitamento e trabalho novo](11-categorias-revisadas-conclusoes.md#5-o-que-foi-reaproveitado-dos-labs-0104-e-o-que-foi-feito-de-novo)

## 6. Resultados e análise

Abrir **Coleta completa → escrita → M2**, usar escala log para mostrar os quatro grupos e apontar mediana, Q1–Q3 e observações. Em seguida mostrar o gráfico de M3 com IC de 95%. Na transição, trocar para leitura e destacar H2/H3.

“Na escrita, WAL-FULL apresentou 4,97 vezes a vazão mediana de DELETE-FULL. Na mista, 4,96 vezes. Passar de FULL para NORMAL em WAL deu 12,03 vezes na escrita e 8,70 vezes na mista. Na escrita com DELETE, a mesma troca deu 1,26 vez. Esse contraste descreve interação, sem teste formal de interação. Usamos teste bilateral dos sinais sobre diferenças pareadas de M2 e ajuste de Holm para as nove comparações. Sete rejeitam a hipótese nula se as rodadas forem independentes. Os intervalos de M3 vêm do bootstrap pareado e mostram magnitude. H2 e H3 na leitura ficaram inconclusivos, inclusive para a referência prática de ±2%. O 5,40× de H1 na leitura descreve SELECTs isolados em autocommit.”

[Descritiva](08-descritiva-graficos.md) · [Testes e efeitos](09-testes-efeitos.md) · [Conclusões](11-categorias-revisadas-conclusoes.md)

## 7. Ameaças dos quatro tipos

“Na validade **interna**, o ciclo do journal e as proteções do Windows podem afetar o modo DELETE de forma ligada ao tratamento, mesmo com ordem sorteada. Na **externa**, a coleta usa uma máquina e cargas sintéticas, então a magnitude precisa ser medida de novo em outras plataformas. Na de **construto**, SELECTs em autocommit incluem custo de transação, o checkpoint ao fechar ficou fora da janela e a durabilidade vem da documentação. Na de **conclusão**, a auditoria não encontrou alertas e sete diagnósticos dos sinais foram inconclusivos. Os testes e intervalos continuam condicionais à independência entre rodadas.”

[Ameaças, evidências e mitigações](10-ameacas-validade.md)

## 8. Impacto e o que se pode afirmar

Voltar ao cenário **escrita, H1, 10.000 dispositivos e 1 lote/dia**.

“Nesse cenário hipotético, cada lote tem mil INSERTs com commit individual. A mediana da redução pareada foi cerca de 2,057 segundos por lote. Escalar esse valor por 10 mil lotes diários dá 5,713 horas equivalentes de execução somadas entre dispositivos. O intervalo mostrado é o intervalo local escalado. Produtividade humana, dinheiro, bateria e desempenho de uma frota exigem medições próprias. Para quem usa SQLite, vale medir WAL-FULL com a carga real. Avaliar WAL-NORMAL também exige decidir se perder transações confirmadas após falha é aceitável. O estudo mediu desempenho e usou a documentação para discutir durabilidade.”

[Premissas, cenário e limites de projeção](12-estimativa-impacto.md)

## Preparação para o ensaio

- Abrir o painel com a coleta completa e deixar os gráficos de escrita e leitura acessíveis. Usar a tabela documentada de M3 como alternativa à demonstração.
- Ensaiar as transições com cronômetro e manter os 15 segundos de margem.
- Cada integrante deve conseguir explicar a unidade experimental, o pareamento, a diferença entre significância e magnitude, a ameaça da leitura em autocommit e a interpretação das horas equivalentes.
