"""Descritiva e gráficos das coletas versionadas, sem executar o benchmark (#308)."""

import json
import math
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from experimento import config
from experimento.validacao import validar
from resumir_piloto import resumir

METRICAS = {
    "Tempo total (M1)": ("tempo_total_s", "Tempo total (s)", "Menor é melhor"),
    "Vazão (M2)": ("vazao_ops_s", "Vazão (operações/s)", "Maior é melhor"),
}
CORES = {"DELETE-FULL": "#c2571a", "DELETE-NORMAL": "#8a5fc0",
         "WAL-FULL": "#0e9a8d", "WAL-NORMAL": "#2f6fd0"}
CINZA = "#b4c0cc"
COMPARACOES = (
    ("H1", "WAL-FULL", "DELETE-FULL"),
    ("H2", "WAL-NORMAL", "WAL-FULL"),
    ("H3", "DELETE-NORMAL", "DELETE-FULL"),
)


@dataclass(frozen=True)
class Coleta:
    dados: pd.DataFrame
    ambiente: dict
    execucao: dict
    resumo: dict
    validacao: dict | None = None


def carregar_piloto(diretorio: Path) -> Coleta:
    """Recalcula e valida o resumo da #304; não lê os resumos publicados."""
    diretorio = Path(diretorio)
    resumo = resumir(diretorio)
    dados = pd.read_csv(diretorio / "resultados.csv")
    ambiente = json.loads((diretorio / "ambiente.json").read_text(encoding="utf-8"))
    execucao = json.loads((diretorio / "execucao.json").read_text(encoding="utf-8"))
    # As colunas abaixo sustentam os gráficos de fatores e o pareamento exibido.
    for cfg in config.CONFIGURACOES:
        grupo = dados[dados.configuracao == cfg.nome]
        if not (grupo.journal_mode.eq(cfg.journal_mode).all()
                and grupo.synchronous.eq(cfg.synchronous).all()):
            raise ValueError("Fatores do CSV não correspondem à configuração declarada.")
    if dados.groupby(["carga", "repeticao"]).semente_carga.nunique().ne(1).any():
        raise ValueError("As configurações não compartilham a semente da carga na rodada.")
    return Coleta(dados, ambiente, execucao, resumo)


def carregar_coleta_completa(diretorio: Path) -> Coleta:
    """Exige publicação aprovada da #307 e revalida as entradas sem gravar relatórios."""
    diretorio = Path(diretorio)
    manifesto = json.loads((diretorio / "validacao" / "manifesto.json").read_text(encoding="utf-8"))
    if (not isinstance(manifesto, dict) or manifesto.get("status") != "aprovada"
            or manifesto.get("publicado_para_analise_exploratoria") is not True):
        raise ValueError("A coleta completa não foi publicada para análise pela validação da #307.")
    relatorio = validar(diretorio)
    if relatorio["status"] != "aprovada":
        detalhes = "; ".join(e["mensagem"] for e in relatorio["erros"][:3])
        raise ValueError(f"Coleta completa reprovada na validação: {detalhes}")
    if manifesto.get("entradas_sha256") != relatorio["entradas_sha256"]:
        raise ValueError("O manifesto da #307 não corresponde às entradas atuais da coleta.")
    dados = pd.read_csv(diretorio / "resultados.csv")
    ambiente = json.loads((diretorio / "ambiente.json").read_text(encoding="utf-8"))
    execucao = json.loads((diretorio / "execucao.json").read_text(encoding="utf-8"))
    return Coleta(dados, ambiente, execucao, relatorio, relatorio)


def descritiva(dados: pd.DataFrame, coluna: str) -> pd.DataFrame:
    """Resumo por grupo; quartis lineares equivalem à interpolação inclusiva."""
    linhas = []
    for (carga, cfg), grupo in dados.groupby(["carga", "configuracao"], sort=False):
        valores = grupo[coluna]
        q1, q3 = valores.quantile([0.25, 0.75])
        linhas.append({
            "Carga": carga, "Configuração": cfg, "n": len(valores),
            "Mediana": valores.median(), "Q1": q1, "Q3": q3, "IQR": q3 - q1,
            "Média": valores.mean(), "DP": valores.std(ddof=1),
            "Mínimo": valores.min(), "Máximo": valores.max(),
            "CV (%)": 100 * valores.std(ddof=1) / valores.mean(),
        })
    return pd.DataFrame(linhas).sort_values(["Carga", "Configuração"]).reset_index(drop=True)


def descritiva_completa(dados: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por métrica/configuração/carga; não mistura unidades nem coletas."""
    tabelas = []
    for metrica, (coluna, eixo, _) in METRICAS.items():
        tabela = descritiva(dados, coluna)
        tabela.insert(0, "Métrica", metrica)
        tabela.insert(1, "Unidade", eixo.split("(", 1)[1].rstrip(")"))
        tabelas.append(tabela)
    return pd.concat(tabelas, ignore_index=True)


def comparacoes(dados: pd.DataFrame) -> pd.DataFrame:
    """M3 é razão de medianas, e não mediana das razões; comparação descritiva."""
    medianas = dados.groupby(["carga", "configuracao"])["vazao_ops_s"].median()
    linhas = []
    for carga in config.CARGAS:
        for hipotese, tratamento, referencia in COMPARACOES:
            razao = medianas.loc[(carga.nome, tratamento)] / medianas.loc[(carga.nome, referencia)]
            linhas.append({
                "Carga": carga.nome, "Comparação": hipotese,
                "Tratamento": tratamento, "Referência": referencia,
                "M3 (×)": razao, "Ganho de vazão (%)": 100 * (razao - 1),
            })
    return pd.DataFrame(linhas)


def _formatar_grafico(figura, titulo, eixo_y, logaritmica):
    figura.update_layout(
        title=dict(text=titulo, x=0.03, xanchor="left", font=dict(size=17)),
        template="plotly_white", height=360,
        margin=dict(l=20, r=20, t=55, b=45),
        font=dict(family="Arial, sans-serif", color="#192f45"),
        yaxis=dict(title=eixo_y, type="log" if logaritmica else "linear", gridcolor="#e2eaf1"),
        xaxis_title="Configuração", legend_title_text="Sincronização",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    )
    return figura


def distribuicao(dados, coluna, eixo_y, carga, logaritmica=False):
    figura = go.Figure()
    for cfg, cor in CORES.items():
        serie = dados.loc[dados.configuracao == cfg, coluna]
        q1, mediana, q3 = serie.quantile([0.25, 0.5, 0.75])
        iqr = q3 - q1
        # Quartis explícitos mantêm caixas, tabela e regra de outliers da #307 coerentes.
        figura.add_trace(go.Box(
            x=[cfg], y=[serie.tolist()], orientation="v",
            q1=[q1], median=[mediana], q3=[q3],
            lowerfence=[serie[serie >= q1 - 1.5 * iqr].min()],
            upperfence=[serie[serie <= q3 + 1.5 * iqr].max()],
            name=cfg, boxpoints="all", jitter=0.25, pointpos=0,
            marker_color=cor, showlegend=False,
        ))
    return _formatar_grafico(figura, f"Distribuição · {carga}", eixo_y, logaritmica)


def comparar_configuracoes(dados, coluna, eixo_y, carga, logaritmica=False):
    """Pontos = medianas; barras = Q1–Q3, dispersão observada, não intervalo de confiança."""
    tabela = descritiva(dados, coluna).set_index("Configuração").loc[list(CORES)]
    figura = go.Figure(go.Scatter(
        x=tabela.index.tolist(), y=tabela["Mediana"].tolist(), mode="markers",
        marker=dict(size=11, color=list(CORES.values())), showlegend=False,
        error_y=dict(
            type="data", symmetric=False,
            array=(tabela["Q3"] - tabela["Mediana"]).tolist(),
            arrayminus=(tabela["Mediana"] - tabela["Q1"]).tolist(),
            color="#64748b", width=5,
        ),
        customdata=tabela[["n", "Q1", "Q3"]].values.tolist(),
        hovertemplate="%{x}<br>Mediana: %{y:.6g}<br>n: %{customdata[0]:.0f}"
                      "<br>Q1: %{customdata[1]:.6g}<br>Q3: %{customdata[2]:.6g}<extra></extra>",
    ))
    return _formatar_grafico(figura, f"Mediana e Q1–Q3 · {carga}", eixo_y, logaritmica)


def interacao(dados, coluna, eixo_y, carga, logaritmica=False):
    figura = go.Figure()
    for sincronismo, cor in (("FULL", "#192f45"), ("NORMAL", "#8496a8")):
        medianas = dados[dados.synchronous == sincronismo].groupby("journal_mode")[coluna].median()
        figura.add_trace(go.Scatter(
            x=list(config.JOURNAL_MODES), y=[medianas[j] for j in config.JOURNAL_MODES],
            name=sincronismo, mode="lines+markers", marker=dict(size=9), line=dict(color=cor),
        ))
    _formatar_grafico(figura, f"Interação exploratória · {carga}", eixo_y, logaritmica)
    figura.update_xaxes(title="journal_mode")
    return figura


def ordem_execucao(dados, coluna, eixo_y, carga):
    figura = go.Figure()
    for cfg, cor in CORES.items():
        grupo = dados[dados.configuracao == cfg].sort_values("ordem_execucao")
        figura.add_trace(go.Scatter(
            x=grupo.ordem_execucao.tolist(), y=grupo[coluna].tolist(),
            name=cfg, mode="markers", marker=dict(size=9, color=cor),
        ))
    _formatar_grafico(figura, f"Medições na ordem de execução · {carga}", eixo_y, False)
    figura.update_layout(legend_title_text="Configuração")
    figura.update_xaxes(title="Posição no plano, incluindo aquecimentos descartados")
    return figura


def intervalos_m3(efeitos, carga):
    tabela = efeitos[efeitos.efeito == "M3"]
    figura = go.Figure(go.Scatter(
        x=tabela.hipotese.tolist(), y=tabela.estimativa.tolist(), mode="markers",
        marker=dict(size=10, color="#2f6fd0"),
        error_y=dict(type="data", symmetric=False,
                     array=(tabela.ic_sup - tabela.estimativa).tolist(),
                     arrayminus=(tabela.estimativa - tabela.ic_inf).tolist()),
        customdata=tabela[["ic_inf", "ic_sup"]].values.tolist(),
        hovertemplate="%{x}<br>M3: %{y:.4f}×<br>IC 95% condicional: "
                      "[%{customdata[0]:.4f}, %{customdata[1]:.4f}]<extra></extra>",
        showlegend=False,
    ))
    _formatar_grafico(figura, f"M3 e IC de 95% condicional · {carga}", "Razão de vazão (×)", True)
    figura.update_xaxes(title="Comparação planejada")
    figura.add_hline(y=1, line_dash="dash", annotation_text="Razão 1", annotation_position="top left",
                     annotation_y=0)  # em eixo log, anotações usam log10(y)
    return figura


def serie_pareada(serie, carga, hipotese):
    figura = go.Figure(go.Scatter(
        x=serie.rodada.tolist(), y=serie.diferenca_m2.tolist(), mode="lines+markers",
        customdata=serie.sinal.tolist(), marker_color="#2f6fd0", showlegend=False,
        hovertemplate="Rodada %{x}<br>Δ M2: %{y:.6g}<br>Sinal: %{customdata}<extra></extra>",
    ))
    _formatar_grafico(figura, f"Diferenças pareadas · {carga} · {hipotese}", "Tratamento − referência (operações/s)", False)
    figura.update_xaxes(title="Rodada medida")
    figura.add_hline(y=0, line_dash="dash", line_color="#64748b")
    return figura


def desenho_fatorial():
    """Diagrama 2 × 2: cada seta troca um único fator."""
    posicoes = {"DELETE-FULL": (0, 1), "WAL-FULL": (1, 1), "DELETE-NORMAL": (0, 0), "WAL-NORMAL": (1, 0)}
    figura = go.Figure(go.Scatter(
        x=[p[0] for p in posicoes.values()], y=[p[1] for p in posicoes.values()],
        mode="markers+text", text=[f"<b>{n}</b>" for n in posicoes], textposition="bottom center",
        marker=dict(size=34, color=[CORES[n] for n in posicoes]),
        hoverinfo="skip", showlegend=False, textfont=dict(size=14),
    ))
    for hipotese, tratamento, referencia in COMPARACOES:
        (x0, y0), (x1, y1) = posicoes[referencia], posicoes[tratamento]
        vertical = x0 == x1
        figura.add_annotation(
            x=x1 - (0 if vertical else 0.09), y=y1 + (0.13 if vertical else 0),
            ax=x0 + (0 if vertical else 0.09), ay=y0 - (0.26 if vertical else 0),
            xref="x", yref="y", axref="x", ayref="y", showarrow=True, text="",
            arrowhead=2, arrowwidth=2, arrowcolor="#64748b",
        )
        figura.add_annotation(
            x=(x0 + x1) / 2 + (0.07 if vertical else 0), y=(y0 + y1) / 2 + (0 if vertical else 0.1),
            text=f"<b>{hipotese}</b>", showarrow=False, font=dict(size=16),
        )
    _formatar_grafico(figura, "Desenho fatorial 2 × 2 · cada seta troca um fator", None, False)
    figura.update_layout(height=380, margin=dict(l=10, r=10, t=55, b=10))
    figura.update_xaxes(visible=False, range=[-0.4, 1.4])
    figura.update_yaxes(visible=False, range=[-0.35, 1.3])
    return figura


def composicao_cargas():
    nomes = [c.nome.capitalize() for c in config.CARGAS]
    leituras = [round(c.n_operacoes * c.fracao_leitura) for c in config.CARGAS]
    escritas = [c.n_operacoes - l for c, l in zip(config.CARGAS, leituras)]
    figura = go.Figure([
        go.Bar(y=nomes, x=valores, name=nome, orientation="h", marker_color=cor,
               text=[str(v) if v else "" for v in valores], textposition="auto",
               hovertemplate="%{y} · " + nome + ": %{x}<extra></extra>")
        for nome, valores, cor in (("Leituras", leituras, CORES["WAL-NORMAL"]),
                                   ("Escritas", escritas, CORES["DELETE-FULL"]))
    ])
    _formatar_grafico(figura, "Operações por execução", None, False)
    figura.update_layout(barmode="stack", legend_title_text="", height=300, bargap=0.45)
    figura.update_xaxes(title="Operações")
    figura.update_yaxes(type="category")
    return figura


def mapa_m3(dados):
    """Razões de vazão das nove comparações; escala de cor logarítmica."""
    tabela = comparacoes(dados).pivot(index="Comparação", columns="Carga", values="M3 (×)")
    tabela = tabela[[c.nome for c in config.CARGAS]].iloc[::-1]
    figura = go.Figure(go.Heatmap(
        x=[c.capitalize() for c in tabela.columns], y=tabela.index.tolist(),
        z=tabela.map(math.log).values.tolist(), customdata=tabela.values.tolist(),
        zmin=0, xgap=3, ygap=3, showscale=False,
        colorscale=[[0, "#eef4fb"], [0.5, "#7fb0e6"], [1, "#1c4f9c"]],
        hovertemplate="%{y} · %{x}<br>M3: %{customdata:.3f}×<extra></extra>",
        text=[[f"{v:.2f}×".replace(".", ",") for v in linha] for linha in tabela.values],
        texttemplate="<b>%{text}</b>", textfont=dict(size=18),
    ))
    _formatar_grafico(figura, "Ganho de vazão (M3) · todas as cargas", None, False)
    figura.update_xaxes(title=None)
    figura.update_yaxes(type="category")
    return figura


def pares_favoraveis(testes):
    """Placar das rodadas pareadas em cada comparação."""
    rotulos = [f"{t.hipotese} · {t.carga}" for t in testes.itertuples()]
    figura = go.Figure([
        go.Bar(y=rotulos, x=testes[coluna].tolist(), name=nome, orientation="h", marker_color=cor,
               text=[str(v) if v else "" for v in testes[coluna]], textposition="inside", textangle=0,
               hovertemplate="%{y} · " + nome + ": %{x} de 30<extra></extra>")
        for coluna, nome, cor in (("ganhos", "Ganho", CORES["WAL-FULL"]), ("perdas", "Perda", CINZA),
                                  ("empates", "Empate", "#e2eaf1"))
        if coluna != "empates" or testes[coluna].any()
    ])
    _formatar_grafico(figura, "Rodadas em que o tratamento venceu", None, False)
    figura.update_layout(barmode="stack", legend_title_text="", bargap=0.3)
    figura.update_xaxes(title="Pares (rodadas)")
    figura.update_yaxes(type="category", autorange="reversed")
    return figura


def cenarios_impacto(tabela, carga, hipotese):
    """Horas equivalentes/dia com o IC local escalado; destaca o cenário escolhido."""
    rotulos = [f"{l.hipotese} · {l.carga}" for l in tabela.itertuples()]
    cores = [CORES["WAL-NORMAL"] if (l.carga, l.hipotese) == (carga, hipotese) else CINZA
             for l in tabela.itertuples()]
    valores = tabela.horas_equivalentes_dia
    figura = go.Figure(go.Bar(
        y=rotulos, x=valores.tolist(), orientation="h", marker_color=cores,
        error_x=dict(type="data", symmetric=False, color="#192f45",
                     array=(tabela.horas_ic_sup - valores).tolist(),
                     arrayminus=(valores - tabela.horas_ic_inf).tolist()),
        hovertemplate="%{y}<br>%{x:.3f} h/dia<extra></extra>", showlegend=False,
    ))
    _formatar_grafico(figura, "Horas equivalentes poupadas por dia · IC 95% local", None, False)
    figura.update_layout(height=400, bargap=0.35)
    figura.update_xaxes(title="h equivalentes/dia")
    figura.update_yaxes(type="category", autorange="reversed")
    return figura
