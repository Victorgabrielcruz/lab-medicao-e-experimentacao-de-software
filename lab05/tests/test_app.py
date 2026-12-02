import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from experimento import benchmark, config

APP = Path(__file__).resolve().parents[1] / "app.py"
PILOTO = config.DIR_DADOS / "piloto"
COMPLETA = config.DIR_DADOS / "coleta-completa-01"
SECOES_ESPERADAS = [
    "1. Software", "2. Pergunta de pesquisa", "3. Método", "4. Resultados",
    "5. Ameaças à validade", "6. Impacto para empresas e usuários",
]


def executar():
    app = AppTest.from_file(str(APP)).run(timeout=60)
    assert not app.exception
    return app


def test_secoes_na_ordem_do_documento_final_fora_do_diretorio_do_app(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert [h.value for h in executar().header] == SECOES_ESPERADAS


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
    assert app.metric[0].value == str(len(bruto)) == "360"
    assert app.metric[2].value == "30"
    tabela = app.dataframe[0].value
    assert len(tabela) == 4
    for _, linha in tabela.iterrows():
        grupo = bruto[(bruto.configuracao == linha["Configuração"]) & (bruto.carga == "escrita")]
        assert linha["n"] == len(grupo) == 30
        assert linha["Mediana"] == pytest.approx(grupo.tempo_total_s.median())
    pd.testing.assert_frame_equal(app.dataframe[2].value, bruto[bruto.carga == "escrita"])
    assert "23 observações sinalizadas" in app.success[0].value
    assert "Nenhuma exclusão" in app.success[0].value
    assert not app.warning
    todas = app.dataframe[3].value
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
    todas_figuras = [json.loads(g.proto.spec) for g in app.get("plotly_chart")]
    assert len(todas_figuras) == (6 if fonte == "Coleta completa" else 4)
    figuras = todas_figuras[:4]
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
    assert app.dataframe[2].value.carga.unique().tolist() == [carga]
    for _, linha in app.dataframe[0].value.iterrows():
        assert linha["Mediana"] == pytest.approx(bruto[bruto.configuracao == linha["Configuração"]][coluna].median())
    for _, linha in app.dataframe[1].value.iterrows():
        trat = bruto[bruto.configuracao == linha["Tratamento"]].vazao_ops_s.median()
        ref = bruto[bruto.configuracao == linha["Referência"]].vazao_ops_s.median()
        assert linha["M3 (×)"] == pytest.approx(trat / ref)


def test_escala_logaritmica_atualiza_distribuicao_e_interacao():
    app = executar()
    app.toggle(key="logaritmica").set_value(True).run()
    assert not app.exception
    figuras = [json.loads(g.proto.spec) for g in app.get("plotly_chart")][:4]
    assert [f["layout"]["yaxis"]["type"] for f in figuras] == ["log", "log", "log", "linear"]


def test_conteudo_documental_e_ambiente_da_coleta():
    app = executar()
    texto = "\n".join(m.value for m in app.markdown)
    for trecho in ("Como usar esta evidência", "Alcance dos resultados", "Holm", "bootstrap", "GQM"):
        assert trecho in texto
    tabelas = [t.value for t in app.table]
    ambiente = next(t for t in tabelas if "Item" in t.columns)
    assert dict(zip(ambiente.Item, ambiente.Valor))["Python da coleta"] == "3.12.14"
    categorias = next(t for t in tabelas if "Categoria" in t.columns)
    assert len(categorias) == 7
    revisao = categorias.set_index("Categoria")["Versão revisada"]
    assert revisao["Nível de evidência"] == "Moderado para escrita e mista; fraco para leitura"
    labs = next(t for t in tabelas if "Lab" in t.columns)
    assert len(labs) == 4
    assert all(nome.startswith(f"Lab{i:02}") for i, nome in enumerate(labs.Lab, 1))
    ameacas = next(t for t in tabelas if "Validade" in t.columns)
    assert set(ameacas.Validade) == {"Interna", "Externa", "Construto", "Conclusão"}
    detalhadas = next(t for t in tabelas if "Efeito na conclusão" in t.columns)
    assert len(detalhadas) == 17
    assert set(detalhadas.Validade) == set(ameacas.Validade)
    assert any("Conclusões da coleta completa" == s.value for s in app.subheader)
    assert any(
        b.proto.label == "Baixar roteiro da apresentação final (9 min 45 s)"
        for b in app.get("download_button")
    )
    assert [aba.label for aba in app.tabs] == ["Software", "Pergunta", "Método", "Resultados", "Ameaças", "Impacto"]
    assert [aba.header[0].value for aba in app.tabs] == SECOES_ESPERADAS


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
    assert [h.value for h in app.header] == SECOES_ESPERADAS
    assert len(app.error) == 1
    assert f"Não foi possível ler {fonte.lower()}" in app.error[0].value
    assert not app.metric


def test_inferencia_mantem_nove_testes_apos_filtrar_carga_e_metrica():
    app = executar()
    testes = app.dataframe[4].value.copy()
    assert len(testes) == 9
    assert list(testes["n efetivo"]) == [30] * 9
    assert testes["p Holm < 0,05"].sum() == 7
    assert testes["Decisão"].str.contains("condicional").all()
    app.selectbox(key="carga").select("leitura")
    app.selectbox(key="metrica").select("Vazão (M2)").run()
    assert not app.exception
    pd.testing.assert_frame_equal(app.dataframe[4].value, testes)
    efeitos = app.dataframe[5].value
    assert set(efeitos.Carga) == {"leitura"}
    assert len(efeitos) == 9
    assert set(efeitos.Efeito) == {"M3", "Probabilidade de ganho", "Efeito dos sinais (2p−1)"}


def test_piloto_nao_recebe_testes_ou_intervalos_inferenciais():
    app = executar()
    app.selectbox(key="coleta").select("Piloto").run()
    assert not app.exception
    assert len(app.dataframe) == 4
    assert not any("Testes de hipótese e tamanho do efeito" in s.value for s in app.subheader)
    assert any("sem testes de hipótese ou IC inferenciais" in i.value for i in app.info)


def test_graficos_de_ic_e_series_refletem_os_resultados_exibidos():
    app = executar()
    figuras = [json.loads(g.proto.spec) for g in app.get("plotly_chart")]
    m3 = app.dataframe[5].value
    m3 = m3[m3.Efeito == "M3"]
    pontos = figuras[4]["data"][0]
    assert pontos["y"] == pytest.approx(m3.Estimativa.tolist())
    assert pontos["error_y"]["array"] == pytest.approx((m3["IC superior"] - m3.Estimativa).tolist())
    assert pontos["error_y"]["arrayminus"] == pytest.approx((m3.Estimativa - m3["IC inferior"]).tolist())
    app.selectbox(key="auditoria_hipotese").select("H3").run()
    assert not app.exception
    figura = json.loads(app.get("plotly_chart")[-1].proto.spec)
    assert "H3" in figura["layout"]["title"]["text"]
    assert figura["data"][0]["x"] == list(range(1, 31))
    assert len(figura["data"][0]["customdata"]) == 30


def numero_pt(valor):
    return float(valor.replace(".", "").replace(",", "."))


def test_impacto_tem_fontes_datas_limites_e_calculo_pareado():
    app = executar()
    texto = "\n".join(m.value for m in app.markdown)
    for trecho in ("cenário hipotético", "3 bilhões", "1 trilhão", "não é intervalo de predição",
                   "horas de pessoas", "autocommit"):
        assert trecho in texto or any(trecho in c.value for c in app.caption) or trecho in "\n".join(s.value for s in app.subheader)
    fontes = next(t.value for t in app.table if "Número ou papel" in t.value.columns)
    assert set(fontes.Acesso) == {"2026-11-25"}
    assert any("blog.google" in f for f in fontes.Fonte)
    assert any("sqlite.org/mostdeployed.html" in f for f in fontes.Fonte)
    bruto = pd.read_csv(COMPLETA / "resultados.csv")
    tempos = bruto[bruto.carga == "escrita"].pivot(index="repeticao", columns="configuracao", values="tempo_total_s")
    reducao = -(tempos["WAL-FULL"] - tempos["DELETE-FULL"]).median()
    assert numero_pt(app.metric[-3].value) == pytest.approx(reducao, abs=0.0000005)
    assert numero_pt(app.metric[-1].value) == pytest.approx(reducao * 10_000 / 3600, abs=0.0005)
    assert len(app.dataframe[-1].value) == 9


def test_impacto_atualiza_volume_sem_alterar_estimativa_local():
    app = executar()
    local = app.metric[-3].value
    app.number_input(key="impacto_dispositivos").set_value(20_000)
    app.number_input(key="impacto_lotes").set_value(2).run()
    assert not app.exception
    assert app.metric[-3].value == local
    esperado = numero_pt(local) * 20_000 * 2 / 3600
    assert numero_pt(app.metric[-1].value) == pytest.approx(esperado, abs=0.001)


def test_piloto_nao_produz_estimativa_de_impacto():
    app = executar()
    app.selectbox(key="coleta").select("Piloto").run()
    assert not app.exception
    assert not app.number_input
    assert len(app.dataframe) == 4
    assert any("estimativa quantitativa exige a coleta completa" in i.value for i in app.info)


def test_cenario_leitura_informa_limite_e_preserva_sinal_dos_resultados():
    app = executar()
    app.selectbox(key="impacto_carga").select("leitura")
    app.selectbox(key="impacto_hipotese").select("H3").run()
    assert not app.exception
    assert any("SELECTs isolados em autocommit" in i.value for i in app.info)
    assert any("faixa local escalada inclui zero" in i.value for i in app.info)
    assert numero_pt(app.metric[-3].value) < 0
