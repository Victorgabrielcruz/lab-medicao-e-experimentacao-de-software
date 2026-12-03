"""Dashboard final do experimento SQLite (#314, #315).

Em ``lab05/``: ``python -m streamlit run app.py``.
O dashboard somente lê os artefatos; não executa o benchmark. Textos longos ficam em ``docs/``.
"""

import csv
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from experimento import config, documentacao, impacto, inferencia, painel

RAIZ = Path(__file__).resolve().parent
ABAS = ("Software", "Pergunta", "Método", "Resultados", "Ameaças", "Impacto")
CATEGORIAS = (
    ("Natureza", "Aplicada", "Orienta uma decisão de configuração."),
    ("Objetivos", "Explicativa (efeito) · descritiva (mecanismo)", "Manipula os fatores, sem contar sincronizações."),
    ("Abordagem", "Quantitativa", "Tempo e vazão medidos; durabilidade é qualitativa."),
    ("Procedimentos", "Experimental + documental", "Fatores manipulados; garantias vêm da documentação."),
    ("Tempo", "Transversal", "Uma única sessão de coleta."),
    ("Controle", "In vitro, parcial", "Ordem sorteada, mas o SO não é isolado."),
    ("Nível de evidência", "Moderado (escrita/mista) · fraco (leitura)", "Uma máquina, sem replicação formal."),
)
LABS = (
    ("Lab01", "Kanban, sprints e um PR por issue", "Project 7"),
    ("Lab02", "Tratamentos, piloto, pares e Holm", "Fatorial 2 × 2 pareado"),
    ("Lab03", "Validação e versionamento com hashes", "Manifesto SHA-256"),
    ("Lab04", "Binomial exato e dashboard testado", "Teste dos sinais + auditoria"),
)
NOVO = "**Novo:** benchmark próprio · M3 com bootstrap pareado · auditoria temporal."
DURABILIDADE = (
    ("DELETE-FULL", "🟡 Depende do sistema de arquivos"),
    ("DELETE-NORMAL", "🔴 Risco pequeno de corrupção em alguns sistemas de arquivos"),
    ("WAL-FULL", "🟢 Preserva transações confirmadas"),
    ("WAL-NORMAL", "🟡 Pode perder as últimas transações"),
)
AMEACA_PRINCIPAL = {
    "Conclusão": "Independência entre rodadas não comprovada.",
    "Interna": "Antivírus e journal afetam só o DELETE.",
    "Construto": "“Leitura” mede custo de transação.",
    "Externa": "Uma máquina, um disco e um SO.",
}


def documento(nome, texto):
    st.caption(f"[{texto} ↗]({config.URL_REPOSITORIO}/docs/{nome})")


def numero(valor, casas=2):
    return f"{valor:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def grafico(figura, chave):
    with st.container(key=f"painel_grafico_{chave}"):
        st.plotly_chart(figura, width="stretch", key=chave)


def tabela_numerica(tabela, casas=4, **kwargs):
    configuracao = {
        coluna: st.column_config.NumberColumn(format=f"%.{casas}f")
        for coluna in tabela.select_dtypes(include="number").columns if coluna != "n"
    }
    st.dataframe(tabela, hide_index=True, width="stretch", column_config=configuracao, **kwargs)


def metricas(itens):
    for coluna, (rotulo, valor, ajuda) in zip(st.columns(len(itens)), itens):
        coluna.metric(rotulo, valor, help=ajuda, border=True)


@st.cache_data(show_spinner=False)
def calcular_inferencia(dados):
    return inferencia.analisar(dados)


def exibir_software():
    st.markdown("**SQLite** — banco SQL embarcado, dentro da própria aplicação.")
    metricas((
        ("Bancos em uso ativo", "> 1 trilhão", "Estimativa dos autores do SQLite, página atualizada em 21/04/2026."),
        ("Dispositivos Android ativos", "> 3 bilhões", "Google, 13/05/2025. Referência histórica."),
        ("Desenvolvedores que usam", "42,1%", "Stack Overflow Developer Survey 2026, respondentes voluntários."),
        ("Versão mais recente", "3.54.1", "16/10/2026, conforme acesso em 17/11/2026."),
    ))
    for coluna, (titulo, texto) in zip(st.columns(3), (
        ("✅ Real", "Código público, mantido pelos autores."),
        ("✅ Em operação", "Suporte declarado até 2050."),
        ("✅ Alto impacto", "Android, iOS, Windows, Chrome e Firefox."),
    )):
        with coluna.container(border=True):
            st.markdown(f"**{titulo}**  \n{texto}")
    st.caption(
        "Fontes: [SQLite](https://www.sqlite.org/mostdeployed.html) · "
        f"[Google]({impacto.FONTES[0]['url']}) · "
        "[Stack Overflow](https://survey.stackoverflow.co/2026/technology) · "
        "[versões](https://www.sqlite.org/chronology.html) · "
        "[suporte](https://www.sqlite.org/lts.html)"
    )
    documento("01-software-criterios.md", "Critérios e evidências")


def exibir_pergunta():
    st.markdown("#### WAL + NORMAL compensa — e quanto do ganho custa durabilidade?")
    esquerda, direita = st.columns([3, 2])
    with esquerda:
        grafico(painel.desenho_fatorial(), "fatorial")
    with direita:
        st.dataframe(pd.DataFrame([
            ("Q1", "H1", "Efeito do WAL"), ("Q2", "H2", "Efeito do NORMAL no WAL"),
            ("Q3", "H3", "Efeito do NORMAL no DELETE"), ("Q4", "H1–H3", "Custo na leitura"),
        ], columns=["Pergunta", "Hipótese", "O que mede"]), hide_index=True, width="stretch", key="perguntas")
        st.dataframe(pd.DataFrame([
            ("M1", "Tempo total (s)", "Direta · razão"), ("M2", "Vazão (ops/s)", "Derivada · razão"),
            ("M3", "Razão de vazões (×)", "Derivada · razão"),
        ], columns=["Métrica", "Medida", "Tipo · escala"]), hide_index=True, width="stretch", key="metricas_gqm")
    documento("02-pergunta-gqm-hipoteses.md", "GQM e hipóteses")


def exibir_metodo():
    metricas((
        ("Configurações × cargas", "4 × 3", "Fatorial 2 × 2 nas cargas escrita, leitura e mista."),
        ("Repetições por grupo", str(config.N_REPETICOES), f"Mais {config.N_AQUECIMENTO} aquecimentos descartados."),
        ("Execuções no plano", str(config.total_execucoes()), "360 medidas e 36 aquecimentos, em ordem sorteada por rodada."),
        ("Comparações com Holm", "9", f"Teste dos sinais pareados, bilateral, α = {numero(config.ALFA)}."),
    ))
    grafico(painel.composicao_cargas(), "cargas")
    esquerda, direita = st.columns([3, 2])
    with esquerda:
        st.markdown("**Classificação revisada da pesquisa**")
        st.dataframe(pd.DataFrame(CATEGORIAS, columns=["Categoria", "Classificação", "Por quê"]),
                     hide_index=True, width="stretch", key="categorias")
        documento("11-categorias-revisadas-conclusoes.md", "Justificativas completas")
    with direita:
        st.markdown("**Conceitos da disciplina e reaproveitamento dos Labs 01–04**")
        st.dataframe(pd.DataFrame(LABS, columns=["Lab", "Reaproveitado", "No Lab05"]),
                     hide_index=True, width="stretch", key="labs")
        st.caption(NOVO)


def exibir_detalhes(coleta, dados, coluna, eixo, carga, diretorio, analise):
    """Tabelas, auditoria e downloads, fora da leitura principal."""
    nome = diretorio.name
    tabela = painel.descritiva(dados, coluna)
    todas = painel.descritiva_completa(coleta.dados)
    with st.expander("Dados, auditoria e downloads"):
        titulos = ["Descritiva", "Medições", "Ordem", "Ambiente"]
        if analise is not None:
            titulos += ["Testes", "Efeitos", "Auditoria"]
        abas = st.tabs(titulos, key="detalhes")
        with abas[0]:
            tabela_numerica(tabela.drop(columns="Carga"), key="descritiva")
            tabela_numerica(todas, key="todas_cargas")
        with abas[1]:
            st.dataframe(dados, hide_index=True, width="stretch", key="brutos")
        with abas[2]:
            grafico(painel.ordem_execucao(dados, coluna, eixo, carga), "ordem")
        with abas[3]:
            ambiente = coleta.ambiente
            st.dataframe(pd.DataFrame([(item, str(valor)) for item, valor in (
                ("Início (UTC)", ambiente["data_hora_utc"]), ("Sistema", ambiente["sistema"]),
                ("Python da coleta", ambiente["python_version"]), ("SQLite da coleta", ambiente["sqlite_version"]),
                ("CPU", coleta.execucao["cpu"]), ("Disco", coleta.execucao["disco"]),
                ("Sistema de arquivos", coleta.execucao["sistema_arquivos"]),
                ("Semente", ambiente["experimento"]["semente"]),
                ("Duração (s)", numero(coleta.execucao["duracao_parede_s"], 1)),
                ("Commit", coleta.execucao.get("commit_benchmark", coleta.execucao.get("commit_base"))),
            )] + ([("SHA-256 do CSV", coleta.validacao["entradas_sha256"]["resultados.csv"])] if coleta.validacao else []),
                columns=["Item", "Valor"]), hide_index=True, width="stretch", key="ambiente")
        if analise is not None:
            with abas[4]:
                st.dataframe(analise.testes.rename(columns={
                    "carga": "Carga", "hipotese": "Hipótese", "tratamento": "Tratamento",
                    "referencia": "Referência", "n_pares": "Pares", "ganhos": "Ganhos", "perdas": "Perdas",
                    "empates": "Empates", "n_efetivo": "n efetivo", "p_bruto": "p bruto", "p_holm": "p Holm",
                    "rejeita_condicional": "p Holm < 0,05", "alerta_temporal": "Alerta temporal", "decisao": "Decisão",
                }), hide_index=True, width="stretch", key="testes_hipotese", column_config={
                    "p bruto": st.column_config.NumberColumn(format="%.3g"),
                    "p Holm": st.column_config.NumberColumn(format="%.3g"),
                })
            with abas[5]:
                tabela_numerica(analise.efeitos, key="efeitos_completos")
                tabela_numerica(analise.medianas, key="medianas_ic")
            with abas[6]:
                hipotese = st.selectbox("Comparação", ["H1", "H2", "H3"], key="auditoria_hipotese")
                serie = analise.series[(analise.series.carga == carga) & (analise.series.hipotese == hipotese)]
                grafico(painel.serie_pareada(serie, carga, hipotese), "serie_pareada")
                st.dataframe(analise.auditoria, hide_index=True, width="stretch", key="auditoria")
                tabela_numerica(analise.diagnosticos, key="diagnosticos")
        downloads = st.columns(4)
        downloads[0].download_button("CSV bruto", (diretorio / "resultados.csv").read_bytes(),
                                     file_name=f"{nome}-resultados.csv", mime="text/csv", key="csv_bruto")
        downloads[1].download_button("Descritiva da seleção", tabela.to_csv(index=False).encode("utf-8-sig"),
                                     file_name=f"{nome}-{carga}-{coluna}-descritiva.csv", mime="text/csv", key="csv_resumo")
        downloads[2].download_button("Descritiva completa", todas.to_csv(index=False).encode("utf-8-sig"),
                                     file_name=f"{nome}-descritiva-completa.csv", mime="text/csv", key="csv_completo")
        if analise is not None:
            relatorio = analise.como_dict()
            relatorio["origem"] = {"coleta": nome, "sha256_csv": coleta.validacao["entradas_sha256"]["resultados.csv"]}
            downloads[3].download_button(
                "Análise (JSON)", json.dumps(relatorio, ensure_ascii=False, indent=2, allow_nan=False),
                file_name=f"{nome}-analise.json", mime="application/json", key="json_analise")


def exibir_resultados():
    filtros = st.columns(4, vertical_alignment="bottom")
    fonte = filtros[0].selectbox("Conjunto de dados", ["Coleta completa", "Piloto"], key="coleta")
    carga = filtros[1].selectbox("Carga de trabalho", [c.nome for c in config.CARGAS], key="carga")
    metrica = filtros[2].selectbox("Métrica", list(painel.METRICAS), key="metrica")
    logaritmica = filtros[3].toggle("Escala logarítmica", key="logaritmica")
    completa = fonte == "Coleta completa"
    diretorio = config.DIR_DADOS / ("coleta-completa-01" if completa else "piloto")
    try:
        coleta = (painel.carregar_coleta_completa if completa else painel.carregar_piloto)(diretorio)
    except (OSError, ValueError, KeyError, AttributeError, StopIteration, csv.Error) as erro:
        st.error(f"Não foi possível ler {fonte.lower()}: {erro}")
        return None, None
    analise = None
    if completa:
        try:
            analise = calcular_inferencia(coleta.dados)
        except ValueError as erro:
            st.error(f"Não foi possível analisar a coleta: {erro}")
    else:
        st.warning("Piloto: só descritivo, sem testes nem IC.")
    coluna, eixo, sentido = painel.METRICAS[metrica]
    dados = coleta.dados[coleta.dados.carga == carga]
    h1, h2, h3 = painel.comparacoes(coleta.dados).query("Carga == @carga")["M3 (×)"].tolist()
    metricas((
        ("H1 · WAL × DELETE", f"{numero(h1)}×", "WAL-FULL ÷ DELETE-FULL, razão das medianas de vazão."),
        ("H2 · NORMAL no WAL", f"{numero(h2)}×", "WAL-NORMAL ÷ WAL-FULL, razão das medianas de vazão."),
        ("H3 · NORMAL no DELETE", f"{numero(h3)}×", "DELETE-NORMAL ÷ DELETE-FULL, razão das medianas de vazão."),
        ("Medições na carga", str(len(dados)), "Todas preservadas, inclusive os outliers sinalizados."),
    ))
    if carga == "leitura":
        st.info("SELECTs isolados em autocommit: Q4 fica sem resposta.")
    linha = st.columns(2)
    with linha[0]:
        grafico(painel.distribuicao(dados, coluna, eixo, carga, logaritmica), "distribuicao")
    with linha[1]:
        grafico(painel.comparar_configuracoes(dados, coluna, eixo, carga, logaritmica), "medianas")
    st.caption(f"{sentido} · barras das medianas vão de Q1 a Q3 (não são IC).")
    linha = st.columns(2)
    with linha[0]:
        grafico(painel.mapa_m3(coleta.dados), "mapa_m3")
    with linha[1]:
        grafico(painel.interacao(dados, coluna, eixo, carga, logaritmica), "interacao")
    if analise is not None:
        st.markdown("**Testes de hipótese e tamanho do efeito**")
        linha = st.columns(2)
        with linha[0]:
            efeitos = analise.efeitos[analise.efeitos.carga == carga]
            grafico(painel.intervalos_m3(efeitos, carga), "ic_m3")
        with linha[1]:
            grafico(painel.pares_favoraveis(analise.testes), "pares")
        if analise.testes.alerta_temporal.any():
            st.warning("Alerta temporal: conclusões confirmatórias suspensas nas comparações afetadas.")
        st.caption("Sinais pareados com Holm; resultados condicionais à independência entre rodadas.")
    exibir_detalhes(coleta, dados, coluna, eixo, carga, diretorio, analise)
    documento("11-categorias-revisadas-conclusoes.md", "Conclusões do estudo")
    return coleta, analise


def exibir_ameacas():
    tabela = pd.DataFrame(documentacao.tabela("10-ameacas-validade.md", "Resumo")).replace(r"[`*]", "", regex=True)
    for coluna, (tipo, texto) in zip(st.columns(4), AMEACA_PRINCIPAL.items()):
        with coluna:
            st.metric(tipo, f"{(tabela.Validade == tipo).sum()} ameaças", border=True)
            st.caption(texto)
    escolha = st.segmented_control("Tipo de validade", list(AMEACA_PRINCIPAL),
                                   default="Interna", key="tipo_ameaca")
    visivel = tabela[tabela.Validade == escolha] if escolha else tabela
    st.dataframe(visivel, hide_index=True, width="stretch", height="content", key="ameacas")
    documento("10-ameacas-validade.md", "Discussão completa das 17 ameaças")


def exibir_impacto(coleta, analise):
    if analise is None:
        st.info("A estimativa exige a coleta completa validada.")
    else:
        filtros = st.columns(4)
        carga = filtros[0].selectbox("Carga do cenário", [c.nome for c in config.CARGAS], key="impacto_carga")
        hipotese = filtros[1].selectbox("Comparação do cenário", ["H1", "H2", "H3"], key="impacto_hipotese")
        dispositivos = filtros[2].number_input("Dispositivos (hipótese)", min_value=0, max_value=1_000_000,
                                               value=10_000, step=1_000, key="impacto_dispositivos")
        lotes = filtros[3].number_input("Lotes por dispositivo/dia (hipótese)", min_value=0, max_value=10_000,
                                        value=1, step=1, key="impacto_lotes")
        cenario = impacto.estimar(analise.efeitos, carga=carga, hipotese=hipotese,
                                  dispositivos=dispositivos, lotes_por_dia=lotes)
        tabela = impacto.cenarios_alternativos(analise.efeitos, dispositivos, lotes)
        metricas((
            ("Operações por dia", numero(cenario.operacoes_total_dia, 0),
             f"{numero(cenario.operacoes_por_lote, 0)} operações por lote, um commit por escrita."),
            ("Redução por lote (s)", numero(cenario.reducao_por_lote_s, 6), "Mediana da diferença pareada; negativo é acréscimo de tempo."),
            ("Horas equivalentes/dia", numero(cenario.horas_equivalentes_dia, 3),
             "Tempo de execução somado entre dispositivos; não são horas de pessoas."),
            ("IC 95% local escalado (h/dia)", f"{numero(cenario.horas_ic_inf, 2)} a {numero(cenario.horas_ic_sup, 2)}",
             "Não é intervalo de predição da frota."),
        ))
        if cenario.horas_ic_inf <= 0 <= cenario.horas_ic_sup:
            st.info("A faixa inclui zero: pode não haver redução.")
        if carga == "leitura":
            st.info("Vale só para SELECTs isolados em autocommit.")
        esquerda, direita = st.columns([3, 2])
        with esquerda:
            grafico(painel.cenarios_impacto(tabela, carga, hipotese), "cenarios")
            st.caption("Cenário hipotético: as barras são alternativas, não se somam.")
        with direita:
            exibir_durabilidade()
            relatorio = {
                "tipo": "cenário proporcional hipotético; não é previsão populacional",
                "cenario": cenario.como_dict(), "fontes_publicas": impacto.FONTES,
                "origem": {"coleta": "coleta-completa-01", "sha256_csv": coleta.validacao["entradas_sha256"]["resultados.csv"]},
                "parametros_analise_local": analise.parametros, "limites": impacto.LIMITES,
            }
            st.download_button("Cenário (JSON)", json.dumps(relatorio, ensure_ascii=False, indent=2, allow_nan=False),
                               file_name="sqlite-cenario-impacto.json", mime="application/json", key="json_impacto")
    if analise is None:
        exibir_durabilidade()
    st.markdown("**O que não é possível afirmar**")
    for coluna, texto in zip(st.columns(4), (
        "🚫 Ganho em outras máquinas", "🚫 Economia em dinheiro ou energia",
        "🚫 Frequência de perda de dados", "🚫 Leitura em lote ou concorrência",
    )):
        with coluna.container(border=True):
            st.markdown(texto)
    documento("12-estimativa-impacto.md", "Premissas, fontes e limites")


def exibir_durabilidade():
    st.markdown("**Durabilidade segundo a documentação**")
    st.dataframe(pd.DataFrame(DURABILIDADE, columns=["Configuração", "Garantia"]),
                 hide_index=True, width="stretch", key="durabilidade")
    st.caption("Não foi medida · [PRAGMA synchronous ↗](https://www.sqlite.org/pragma.html#pragma_synchronous)")


def exibir_destaques(coleta, analise):
    razoes = painel.comparacoes(coleta.dados).pivot(index="Carga", columns="Comparação", values="M3 (×)")
    escrita = razoes.loc["escrita"]
    metricas((
        ("Medições validadas", str(len(coleta.dados)),
         f"{coleta.validacao['outliers_observacoes_unicas']} observações sinalizadas e preservadas; nenhuma exclusão."),
        ("WAL na escrita · mantém FULL", f"{numero(escrita['H1'])}×", "WAL-FULL ÷ DELETE-FULL."),
        ("NORMAL no WAL · custa durabilidade", f"{numero(escrita['H2'])}×", "WAL-NORMAL ÷ WAL-FULL, na escrita."),
        ("Testes que rejeitam H0", f"{int(analise.testes.rejeita_condicional.sum())} de {len(analise.testes)}",
         "Com Holm, condicionais à independência entre rodadas."),
    ))


def main():
    st.set_page_config(page_title="Lab05 · SQLite", page_icon="🗃️", layout="wide",
                       initial_sidebar_state="collapsed")
    st.html(RAIZ / ".streamlit" / "dashboard.css")
    with st.sidebar:
        st.markdown("**Lab05 · SQLite**")
        st.link_button("Repositório", config.URL_REPOSITORIO)
        st.link_button("Projeto da disciplina", config.URL_PROJECT)
        for rotulo, arquivo, chave in (
            ("Baixar roteiro da apresentação", "15-apresentacao-final.md", "roteiro_apresentacao"),
            ("Baixar plano de análise", "05-plano-analise.md", "plano"),
        ):
            st.download_button(rotulo, (RAIZ / "docs" / arquivo).read_text(encoding="utf-8"),
                               file_name=arquivo, mime="text/markdown", key=chave)
    with st.container(key="abertura"):
        st.title("SQLite: desempenho × durabilidade")
    destaques = st.container(key="destaques")
    abas = st.tabs(list(ABAS), key="navegacao_estudo")
    for aba, exibir in zip(abas[:3], (exibir_software, exibir_pergunta, exibir_metodo)):
        with aba:
            exibir()
    with abas[3]:
        coleta, analise = exibir_resultados()
    with abas[4]:
        exibir_ameacas()
    with abas[5]:
        exibir_impacto(coleta, analise)
    if analise is not None:
        with destaques:
            exibir_destaques(coleta, analise)


if __name__ == "__main__":
    main()
