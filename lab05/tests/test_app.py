import json
import re
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from experimento import benchmark, config, documentacao

APP = Path(__file__).resolve().parents[1] / "app.py"
PILOTO = config.DIR_DADOS / "piloto"
COMPLETA = config.DIR_DADOS / "coleta-completa-01"
ABAS_ESPERADAS = ["Software", "Pergunta", "Método", "Resultados", "Ameaças", "Impacto"]


def abas_principais(app):
    return [t.label for t in app.tabs if t.label in ABAS_ESPERADAS]


def figura(app, trecho):
    """Localiza o gráfico pelo título, sem depender da posição na página."""
    figuras = [json.loads(g.proto.spec) for g in app.get("plotly_chart")]
    return next(f for f in figuras if trecho in f["layout"]["title"]["text"])


def tabela(app, *colunas):
    return next(t.value for t in app.dataframe if set(colunas) <= set(t.value.columns))


def metrica_de(app, rotulo):
    return next(m.value for m in app.metric if m.label.startswith(rotulo))


def executar():
    app = AppTest.from_file(str(APP)).run(timeout=60)
    assert not app.exception
    return app


def test_secoes_na_ordem_do_documento_final_fora_do_diretorio_do_app(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert abas_principais(executar()) == ABAS_ESPERADAS


def test_dashboard_usa_coleta_completa_por_padrao_sem_alterar_artefatos(monkeypatch):
    originais = {p: p.read_bytes() for pasta in (PILOTO, COMPLETA) for p in pasta.rglob("*") if p.is_file()}
    # O resumo publicado não deve substituir a leitura das medições brutas.
    read_text = Path.read_text

    def sem_resumo_publicado(caminho, *args, **kwargs):
        assert caminho.name not in {"resumo.csv", "resumo.json"}
        return read_text(caminho, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", sem_resumo_publicado)
    monkeypatch.setattr(benchmark, "coletar", lambda *a, **k: pytest.fail("Dashboard iniciou uma coleta"))
    app = executar()
    bruto = pd.read_csv(COMPLETA / "resultados.csv")
    assert app.selectbox(key="coleta").value == "Coleta completa"
    assert metrica_de(app, "Medições validadas") == str(len(bruto)) == "360"
    assert metrica_de(app, "Repetições") == "30"
    resumo = tabela(app, "Configuração", "Mediana")
    assert len(resumo) == 4
    for _, linha in resumo.iterrows():
        grupo = bruto[(bruto.configuracao == linha["Configuração"]) & (bruto.carga == "escrita")]
        assert linha["n"] == len(grupo) == 30
        assert linha["Mediana"] == pytest.approx(grupo.tempo_total_s.median())
    pd.testing.assert_frame_equal(tabela(app, "semente_carga", "vazao_ops_s"), bruto[bruto.carga == "escrita"])
    ajuda = next(m.help for m in app.metric if m.label == "Medições validadas")
    assert "23 observações sinalizadas" in ajuda and "nenhuma exclusão" in ajuda
    assert not app.warning
    todas = tabela(app, "Métrica", "Unidade", "Mediana")
    assert len(todas) == 24
    assert set(todas["n"]) == {30}
    assert todas.groupby("Métrica")["n"].sum().tolist() == [360, 360]
    assert all(p.read_bytes() == conteudo for p, conteudo in originais.items())


@pytest.mark.parametrize("carga", ["escrita", "leitura", "mista"])
@pytest.mark.parametrize("metrica,coluna", [("Tempo total (M1)", "tempo_total_s"), ("Vazão (M2)", "vazao_ops_s")])
@pytest.mark.parametrize("fonte,pasta,n", [("Coleta completa", COMPLETA, 120), ("Piloto", PILOTO, 12)])
def test_filtros_atualizam_graficos_tabelas_e_comparacoes(carga, metrica, coluna, fonte, pasta, n):
    app = executar()
    app.selectbox(key="coleta").select(fonte)
    app.selectbox(key="carga").select(carga)
    app.selectbox(key="metrica").select(metrica).run()
    assert not app.exception
    bruto = pd.read_csv(pasta / "resultados.csv")
    bruto = bruto[bruto.carga == carga]
    assert len(app.get("plotly_chart")) == (11 if fonte == "Coleta completa" else 7)
    figuras = [figura(app, t) for t in ("Distribuição", "Mediana e Q1", "Interação", "ordem de execução")]
    assert all(carga in f["layout"]["title"]["text"] for f in figuras)
    assert sum(len(t["y"][0]) for t in figuras[0]["data"]) == n
    for trace in figuras[0]["data"]:
        esperado = bruto[bruto.configuracao == trace["name"]][coluna].tolist()
        assert trace["y"][0] == pytest.approx(esperado)
        assert trace["q1"] == pytest.approx([bruto[bruto.configuracao == trace["name"]][coluna].quantile(0.25)])
        assert trace["q3"] == pytest.approx([bruto[bruto.configuracao == trace["name"]][coluna].quantile(0.75)])
    resumo_grafico = figuras[1]["data"][0]
    for indice, cfg in enumerate(resumo_grafico["x"]):
        valores = bruto[bruto.configuracao == cfg][coluna]
        mediana = valores.median()
        assert resumo_grafico["y"][indice] == pytest.approx(mediana)
        assert resumo_grafico["error_y"]["array"][indice] == pytest.approx(valores.quantile(0.75) - mediana)
        assert resumo_grafico["error_y"]["arrayminus"][indice] == pytest.approx(mediana - valores.quantile(0.25))
    for trace in figuras[2]["data"]:
        assert trace["x"] == ["DELETE", "WAL"]
        for journal, mediana in zip(trace["x"], trace["y"]):
            grupo = bruto[(bruto.journal_mode == journal) & (bruto.synchronous == trace["name"])]
            assert mediana == pytest.approx(grupo[coluna].median())
    assert tabela(app, "semente_carga", "carga").carga.unique().tolist() == [carga]
    for _, linha in tabela(app, "Configuração", "Mediana").iterrows():
        assert linha["Mediana"] == pytest.approx(bruto[bruto.configuracao == linha["Configuração"]][coluna].median())
    medianas = bruto.groupby("configuracao").vazao_ops_s.median()
    for rotulo, trat, ref in (("H1", "WAL-FULL", "DELETE-FULL"), ("H2", "WAL-NORMAL", "WAL-FULL"),
                              ("H3", "DELETE-NORMAL", "DELETE-FULL")):
        razao = numero_pt(metrica_de(app, rotulo).rstrip("×"))
        assert razao == pytest.approx(medianas[trat] / medianas[ref], abs=0.00501)


def test_escala_logaritmica_atualiza_distribuicao_e_interacao():
    app = executar()
    app.toggle(key="logaritmica").set_value(True).run()
    assert not app.exception
    figuras = [figura(app, t) for t in ("Distribuição", "Mediana e Q1", "Interação", "ordem de execução")]
    assert [f["layout"]["yaxis"]["type"] for f in figuras] == ["log", "log", "log", "linear"]


def test_conteudo_documental_e_ambiente_da_coleta():
    app = executar()
    ambiente = tabela(app, "Item", "Valor")
    assert dict(zip(ambiente.Item, ambiente.Valor))["Python da coleta"] == "3.12.14"
    assert len(tabela(app, "Categoria", "Por quê")) == 7
    assert list(tabela(app, "Lab").Lab) == ["Lab01", "Lab02", "Lab03", "Lab04"]
    assert len(tabela(app, "Configuração", "Garantia")) == 4
    assert {m.label: m.value for m in app.metric if m.value.endswith("ameaças")} == {
        "Conclusão": "5 ameaças", "Interna": "3 ameaças", "Construto": "5 ameaças", "Externa": "4 ameaças"}
    assert set(tabela(app, "Ameaça").Validade) == {"Interna"}
    assert any(b.proto.label == "Baixar roteiro da apresentação" for b in app.get("download_button"))


def test_categorias_e_ameacas_acompanham_os_documentos():
    oficiais = documentacao.tabela("11-categorias-revisadas-conclusoes.md", "1. As 7 categorias, revisadas")
    assert list(tabela(executar(), "Categoria").Categoria) == [l["Categoria"] for l in oficiais]
    assert len(documentacao.tabela("10-ameacas-validade.md", "Resumo")) == 17


@pytest.mark.parametrize("carga", ["escrita", "leitura"])
def test_dashboard_so_tem_frases_curtas(carga):
    app = executar()
    app.selectbox(key="carga").select(carga)
    app.selectbox(key="impacto_carga").select(carga).run()
    blocos = [*app.markdown, *app.caption, *app.info, *app.warning]
    for bloco in blocos:
        visivel = re.sub(r"\]\([^)]*\)", "]", bloco.value)
        assert len(visivel) <= 100, visivel


def test_eixos_de_categorias_nao_sao_numericos():
    app = executar()
    for trecho in ("Operações por execução", "Ganho de vazão", "Rodadas em que", "Horas equivalentes"):
        assert figura(app, trecho)["layout"]["yaxis"]["type"] == "category"


def test_mapa_de_ganho_exibe_as_nove_razoes():
    mapa = figura(executar(), "Ganho de vazão")["data"][0]
    bruto = pd.read_csv(COMPLETA / "resultados.csv")
    medianas = bruto.groupby(["carga", "configuracao"]).vazao_ops_s.median()
    h1 = mapa["y"].index("H1")
    for coluna, carga in enumerate(mapa["x"]):
        assert mapa["customdata"][h1][coluna] == pytest.approx(
            medianas[carga.lower(), "WAL-FULL"] / medianas[carga.lower(), "DELETE-FULL"])


@pytest.mark.parametrize("fonte,pasta,nome", [("Coleta completa", COMPLETA, "coleta-completa-01"), ("Piloto", PILOTO, "piloto")])
@pytest.mark.parametrize("falha", ["ausente", "csv_invalido"])
def test_falha_da_coleta_mantem_roteiro_sem_troca_silenciosa(tmp_path, monkeypatch, falha, fonte, pasta, nome):
    if falha == "csv_invalido":
        import shutil
        shutil.copytree(pasta, tmp_path / nome)
        (tmp_path / nome / "resultados.csv").write_text("configuracao,carga\n", encoding="utf-8")
    monkeypatch.setattr(config, "DIR_DADOS", tmp_path)
    app = executar()
    app.selectbox(key="coleta").select(fonte).run(timeout=60)
    assert not app.exception
    assert abas_principais(app) == ABAS_ESPERADAS
    assert len(app.error) == 1
    assert f"Não foi possível ler {fonte.lower()}" in app.error[0].value
    assert not any(m.label.startswith(("Medições", "H1", "Horas")) for m in app.metric)


def test_inferencia_mantem_nove_testes_apos_filtrar_carga_e_metrica():
    app = executar()
    testes = tabela(app, "p Holm").copy()
    assert len(testes) == 9
    assert list(testes["n efetivo"]) == [30] * 9
    assert testes["p Holm < 0,05"].sum() == 7
    assert testes["Decisão"].str.contains("condicional").all()
    app.selectbox(key="carga").select("leitura")
    app.selectbox(key="metrica").select("Vazão (M2)").run()
    assert not app.exception
    pd.testing.assert_frame_equal(tabela(app, "p Holm"), testes)
    assert any("autocommit" in i.value for i in app.info)


def test_piloto_nao_recebe_testes_ou_intervalos_inferenciais():
    app = executar()
    app.selectbox(key="coleta").select("Piloto").run()
    assert not app.exception
    assert not any("p Holm" in t.value.columns for t in app.dataframe)
    assert not any(m.label == "Testes que rejeitam H0" for m in app.metric)
    assert any("sem testes nem IC" in w.value for w in app.warning)


def test_graficos_de_ic_e_series_refletem_os_resultados_exibidos():
    app = executar()
    m3 = tabela(app, "efeito", "ic_inf")
    m3 = m3[(m3.efeito == "M3") & (m3.carga == "escrita")]
    pontos = figura(app, "M3 e IC")["data"][0]
    assert pontos["y"] == pytest.approx(m3.estimativa.tolist())
    assert pontos["error_y"]["array"] == pytest.approx((m3.ic_sup - m3.estimativa).tolist())
    assert pontos["error_y"]["arrayminus"] == pytest.approx((m3.estimativa - m3.ic_inf).tolist())
    placar = figura(app, "Rodadas em que")["data"]
    assert sum(placar[0]["x"]) + sum(placar[1]["x"]) == 270
    app.selectbox(key="auditoria_hipotese").select("H3").run()
    assert not app.exception
    serie = figura(app, "Diferenças pareadas")
    assert "H3" in serie["layout"]["title"]["text"]
    assert serie["data"][0]["x"] == list(range(1, 31))
    assert len(serie["data"][0]["customdata"]) == 30


def numero_pt(valor):
    return float(valor.replace(".", "").replace(",", "."))


def test_impacto_tem_fontes_datas_limites_e_calculo_pareado():
    app = executar()
    legendas = "\n".join(c.value for c in app.caption)
    for trecho in ("Cenário hipotético", "blog.google", "sqlite.org/mostdeployed.html"):
        assert trecho in legendas
    assert metrica_de(app, "Bancos em uso") == "> 1 trilhão"
    assert metrica_de(app, "Dispositivos Android") == "> 3 bilhões"
    assert any(m.value == "**O que não é possível afirmar**" for m in app.markdown)
    bruto = pd.read_csv(COMPLETA / "resultados.csv")
    tempos = bruto[bruto.carga == "escrita"].pivot(index="repeticao", columns="configuracao", values="tempo_total_s")
    reducao = -(tempos["WAL-FULL"] - tempos["DELETE-FULL"]).median()
    assert numero_pt(metrica_de(app, "Redução por lote")) == pytest.approx(reducao, abs=0.0000005)
    assert numero_pt(metrica_de(app, "Horas equivalentes")) == pytest.approx(reducao * 10_000 / 3600, abs=0.0005)
    assert len(figura(app, "Horas equivalentes")["data"][0]["x"]) == 9


def test_impacto_atualiza_volume_sem_alterar_estimativa_local():
    app = executar()
    local = metrica_de(app, "Redução por lote")
    app.number_input(key="impacto_dispositivos").set_value(20_000)
    app.number_input(key="impacto_lotes").set_value(2).run()
    assert not app.exception
    assert metrica_de(app, "Redução por lote") == local
    esperado = numero_pt(local) * 20_000 * 2 / 3600
    assert numero_pt(metrica_de(app, "Horas equivalentes")) == pytest.approx(esperado, abs=0.001)


def test_piloto_nao_produz_estimativa_de_impacto():
    app = executar()
    app.selectbox(key="coleta").select("Piloto").run()
    assert not app.exception
    assert not app.number_input
    assert any("estimativa exige a coleta completa" in i.value for i in app.info)


def test_cenario_leitura_informa_limite_e_preserva_sinal_dos_resultados():
    app = executar()
    app.selectbox(key="impacto_carga").select("leitura")
    app.selectbox(key="impacto_hipotese").select("H3").run()
    assert not app.exception
    assert any("SELECTs isolados em autocommit" in i.value for i in app.info)
    assert any("faixa inclui zero" in i.value for i in app.info)
    assert numero_pt(metrica_de(app, "Redução por lote")) < 0
