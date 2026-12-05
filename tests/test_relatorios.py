"""Dashboard, relatório PDF e exportação Excel."""
from datetime import date, timedelta

import pytest
from PIL import Image

from comissionamento.data.repositories.pendencias import Pendencia, Solucao
from comissionamento.services.contexto import Contexto
from comissionamento.services.dashboard_service import DashboardService
from comissionamento.services.exportacao_excel import ExportadorExcel
from comissionamento.services.relatorio_pdf import GeradorRelatorio

HOJE = date.today()


def d(n):
    return (HOJE + timedelta(days=n)).isoformat()


@pytest.fixture
def ctx(tmp_path):
    c = Contexto(str(tmp_path / "dados"))
    popular(c, tmp_path)
    yield c
    c.fechar()


def popular(c, tmp_path):
    campos = {x.chave: x.id for x in c.campos.listar()}
    c.torres.criar_em_lote("T-", 1, 6, 3)
    ts = c.torres.listar_resumo()
    for i, t in enumerate(ts):
        tt = c.torres.obter(t.id)
        tt.valores[campos["trecho"]] = "Trecho 1" if i < 3 else "Trecho 2"
        tt.valores[campos["tipo_torre"]] = "Estaiada monomastro"
        tt.componentes = {"ESTAI:A": ("Grelha", ""), "MASTRO:1": ("Tubulão", "Ø 1,2 m")}
        if i < 4:
            tt.status_inspecao, tt.data_inspecao = "INSPECIONADA", d(-30)
        c.torres.atualizar(tt)
    foto = tmp_path / "foto.jpg"
    Image.new("RGB", (900, 600), "#8D6E63").save(foto)
    doc = tmp_path / "laudo técnico.pdf"
    doc.write_bytes(b"%PDF-1.4 x")
    # T-001: impeditiva vencida c/ evidências; T-002: sanada em 4 dias; T-003: não imp a vencer
    p1 = c.pendencias.salvar(Pendencia(None, ts[0].id, titulo="Parafusos faltantes na diagonal",
                                       classificacao="IMPEDITIVA", categoria="Estrutura metálica",
                                       descricao="Três parafusos faltantes.\nVer fotos.",
                                       data_identificacao=d(-10), identificado_por="Eng. Carlos",
                                       responsavel="Montadora", data_prevista_resolucao=d(-2)),
                             [str(foto), str(foto), str(foto), str(foto), str(doc)])
    p2 = c.pendencias.salvar(Pendencia(None, ts[0].id, titulo="Aterramento solto",
                                       classificacao="IMPEDITIVA", categoria="Aterramento",
                                       data_identificacao=d(-10), identificado_por="Ana",
                                       data_prevista_resolucao=d(-5)))
    c.pendencias.registrar_solucao(Solucao(None, p2, descricao="Reapertado; 8 ohms.",
                                           data_solucao=d(-6), executado_por="Montadora",
                                           verificado_por="Ana"), "SANADA", [str(foto)])
    c.pendencias.salvar(Pendencia(None, ts[2].id, titulo="Placa ausente",
                                  classificacao="NAO_IMPEDITIVA", data_identificacao=d(-3),
                                  identificado_por="Ana", data_prevista_resolucao=d(1)))
    ids = [t.id for t in ts]
    c.programacao.programar_lote(ids[:4], "COMPLETACAO_MECANICA", d(-5), "Equipe 1")
    c.programacao.marcar_executada(c.programacao.por_torre(ids[1])["COMPLETACAO_MECANICA"].id, d(-4))
    c.programacao.programar_lote(ids[:2], "COMISSIONAMENTO", d(10), "Equipe 2")
    # logos e cabeçalho
    for i, cor in enumerate(["#1F4E79", "#C62828"]):
        logo = c.paths.logos / f"logo_{i + 1}.png"
        Image.new("RGB", (400, 160), cor).save(logo)
    c.config.definir("logos", [{"arquivo": "logos/logo_1.png", "na_interface": True, "no_pdf": True},
                               {"arquivo": "logos/logo_2.png", "na_interface": False, "no_pdf": True},
                               {"arquivo": None, "na_interface": True, "no_pdf": True}])
    cab = c.config.obter("pdf.cabecalho")
    cab.update({"codigo": "RT-LT500-COM-001", "revisao": "02", "mostrar_revisao": True})
    c.config.definir("pdf.cabecalho", cab)
    c.config.definir("projeto", {"nome_lt": "LT 500 kV Exemplo", "empresa": "Transmissora X"})


def test_dashboard(ctx):
    ind = DashboardService(ctx).calcular(hoje=HOJE)
    assert ind.torres_total == 6 and ind.torres_inspecionadas == 4
    assert ind.pend_total == 3 and ind.pend_abertas == 2 and ind.pend_sanadas == 1
    assert ind.pend_abertas_imp == 1 and ind.pend_abertas_nimp == 1
    assert ind.pend_vencidas == 1 and ind.pend_a_vencer == 1
    assert ind.tempo_medio == 4 and ind.tempo_medio_imp == 4 and ind.no_prazo_pct == 100
    assert ind.torres_por_status["IMPEDITIVA"] == 1 and ind.torres_por_status["NAO_IMPEDITIVA"] == 1
    assert dict((t, (a, b)) for t, a, b in ind.abertas_por_trecho) == {"Trecho 1": (1, 1)}
    assert {k: v for k, v in ind.fases["COMPLETACAO_MECANICA"].items()
            if k not in ("nome", "cor")} == {"executadas": 1, "programadas": 0,
                                             "atrasadas": 3, "canceladas": 0, "sem": 2}
    assert ind.fases["COMISSIONAMENTO"]["programadas"] == 2
    assert sum(s for _, s, _, _ in [(0, x[1], 0, 0) for x in ind.evolucao_semanal]) == 3
    assert ind.evolucao_semanal[-1][3] == 2           # saldo de abertas = 2
    so_t2 = DashboardService(ctx).calcular(trecho="Trecho 2", hoje=HOJE)
    assert so_t2.torres_total == 3 and so_t2.pend_total == 0


def test_pdf_torre(ctx):
    import pypdf
    t1 = ctx.torres.listar_resumo()[0].id
    arq = GeradorRelatorio(ctx).gerar_torre(t1)
    assert arq.exists() and arq.parent == ctx.paths.relatorios
    leitor = pypdf.PdfReader(str(arq))
    texto = "\n".join(p.extract_text() for p in leitor.pages)
    for esperado in ("RT-LT500-COM-001", "Revisão", HOJE.strftime("%d/%m/%Y"), "Torre T-001",
                     "Parafusos faltantes", "Aterramento solto", "Solução registrada",
                     "laudo técnico.pdf", "LT 500 kV Exemplo", "Página 1 de", "Completação mecânica",
                     "Estai A", "Grelha", "Mastro central", "Tubulão"):
        assert esperado in texto, esperado
    assert len(leitor.pages) >= 2
    imagens = sum(len(p.images) for p in leitor.pages)
    assert imagens >= 5 + 2 * len(leitor.pages)      # 5 evidências + 2 logos por página


def test_pdf_cabecalho_configuravel(ctx):
    import pypdf
    cab = ctx.config.obter("pdf.cabecalho")
    cab.update({"mostrar_codigo": False, "mostrar_revisao": False, "data": "2026-01-31"})
    ctx.config.definir("pdf.cabecalho", cab)
    arq = GeradorRelatorio(ctx).gerar_torre(ctx.torres.listar_resumo()[1].id)
    texto = pypdf.PdfReader(str(arq)).pages[0].extract_text()
    assert "RT-LT500-COM-001" not in texto and "Revisão" not in texto and "31/01/2026" in texto


def test_pdf_varias_torres(ctx):
    import pypdf
    ids = [t.id for t in ctx.torres.listar_resumo()]
    [cons] = GeradorRelatorio(ctx).gerar_varias(ids, consolidado=True)
    texto = "\n".join(p.extract_text() for p in pypdf.PdfReader(str(cons)).pages)
    assert all(f"Torre T-00{i}" in texto for i in range(1, 7))
    separados = GeradorRelatorio(ctx).gerar_varias(ids[:3], consolidado=False)
    assert len(separados) == 3 and all(p.exists() for p in separados)


def test_excel(ctx):
    from openpyxl import load_workbook
    arq = ExportadorExcel(ctx).exportar()
    wb = load_workbook(arq)
    assert wb.sheetnames == ["Resumo", "Torres", "Pendências", "Componentes", "Soluções",
                             "Anexos", "Programação", "Agenda", "Equipamentos", "Campos"]
    assert wb["Torres"].max_row == 7 and wb["Torres"]["A2"].value == "T-001"
    cab = [c.value for c in wb["Torres"][1]]
    assert "Trecho da torre" in cab and "Tipo de torre" in cab
    comp = [[c.value for c in r] for r in wb["Componentes"].iter_rows(min_row=2)]
    assert ["T-001", "Estaiada monomastro", "Mastro central", "Fundação", "Tubulão",
            "Ø 1,2 m"] in comp
    assert len(comp) == 6 * 10           # 4 estais + 1 mastro + 3 fases + 2 cabos por torre
    assert wb["Pendências"].max_row == 4
    assert wb["Pendências"]["J2"].is_date
    assert wb["Soluções"].max_row == 2
    assert wb["Anexos"].max_row == 1 + 5 + 1        # 5 da pendência + 1 da solução
    assert wb["Anexos"]["D2"].hyperlink is not None
    assert wb["Programação"].max_row == 7
    resumo = {r[0].value: r[1].value for r in wb["Resumo"].iter_rows(min_row=4) if r[0].value}
    assert resumo["Pendências abertas"] == 2 and resumo["Tempo médio de resolução (dias)"] == 4


def test_somente_leitura_pode_gerar_relatorios(ctx, tmp_path):
    ctx.definir_somente_leitura(True, "Ana está editando")
    assert GeradorRelatorio(ctx).gerar_torre(ctx.torres.listar_resumo()[0].id).exists()
    assert ExportadorExcel(ctx).exportar().exists()
    assert DashboardService(ctx).calcular().torres_total == 6
