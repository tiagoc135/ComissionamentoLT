"""Teste de fumaça da interface: monta dados de exemplo, abre todas as telas e salva capturas.

Uso: python tests/smoke_ui.py <pasta_saida>
(em servidor sem tela: xvfb-run -s "-screen 0 1366x768x24" python tests/smoke_ui.py saida)
"""
import random
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageDraw  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from comissionamento.data.repositories.pendencias import Pendencia, Solucao  # noqa: E402
from comissionamento.services.contexto import Contexto  # noqa: E402
from comissionamento.ui.theme.qss_builder import construir_qss  # noqa: E402


def d(n):
    return (date.today() + timedelta(days=n)).isoformat()


def popular(ctx, pasta_fotos: Path):
    campos = {c.chave: c.id for c in ctx.campos.listar()}
    ctx.torres.criar_em_lote("T-", 1, 230, 3)
    random.seed(1)
    fotos = []
    for i, cor in enumerate(["#8D6E63", "#78909C", "#A1887F"]):
        f = pasta_fotos / f"foto_{i}.jpg"
        im = Image.new("RGB", (640, 480), cor)
        ImageDraw.Draw(im).rectangle([200, 120, 440, 360], outline="white", width=12)
        im.save(f)
        fotos.append(str(f))
    doc = pasta_fotos / "relatorio_inspecao.pdf"
    doc.write_bytes(b"%PDF-1.4 exemplo")
    torres = ctx.torres.listar_resumo()
    seg = ctx.tipos_pendencia.adicionar("Segurança", "IMPEDITIVA", "#6A1B9A", "losango")
    docu = ctx.tipos_pendencia.adicionar("Documentação", "NAO_IMPEDITIVA", "#1565C0", "quadrado")
    siglas = {"Autoportante": "AP", "Estaiada monomastro": "EM", "Estaiada dois mastros em V": "EV"}
    for r in torres:
        t = ctx.torres.obter(r.id)
        n = int(r.identificacao[2:])
        t.valores[campos["trecho"]] = f"Trecho {(n - 1) // 60 + 1}"
        t.valores[campos["tipo_torre"]] = random.choice(ctx.tipos_torre.nomes())
        t.sigla = siglas.get(t.valores[campos["tipo_torre"]], "") + ("-ANC" if n % 15 == 0 else "")
        if n < 150:
            t.status_inspecao, t.data_inspecao = "INSPECIONADA", d(-20)
        ctx.torres.atualizar(t)
        if n < 150 and random.random() < 0.3:
            for k in range(random.randint(1, 2)):
                ctx.pendencias.salvar(Pendencia(
                    None, r.id, titulo=random.choice(["Parafuso faltante na perna B",
                                                      "Aterramento sem conexão",
                                                      "Placa de sinalização ausente",
                                                      "Erosão junto à fundação"]),
                    classificacao=random.choice(["IMPEDITIVA", "NAO_IMPEDITIVA", "IMPEDITIVA",
                                                 "NAO_IMPEDITIVA", seg.id, docu.id]),
                    categoria="Estrutura metálica", local="Pé B",
                    gravidade=random.choice(["Baixa", "Média", "Alta", "Crítica"]),
                    data_identificacao=d(-15), identificado_por="Eng. Carlos",
                    responsavel="Montadora XYZ",
                    data_prevista_resolucao=d(random.choice([-5, -1, 1, 2, 10, 20]))))
    # torre 1 completa: pendência com evidências + solução
    t1 = torres[0].id
    pid = ctx.pendencias.salvar(Pendencia(
        None, t1, titulo="Falta de parafusos na conexão da diagonal (perna B)",
        classificacao="IMPEDITIVA", categoria="Estrutura metálica", local="Pé B",
        descricao="Identificados 3 parafusos faltantes na conexão da diagonal principal, "
                  "nível 2. Ver foto e relatório de inspeção.",
        data_identificacao=d(-12), identificado_por="Eng. Carlos", responsavel="Montadora XYZ",
        data_prevista_resolucao=d(-2)), fotos[:2] + [str(doc)])
    ctx.pendencias.salvar(Pendencia(
        None, t1, titulo="Placa de identificação da torre ausente", classificacao="NAO_IMPEDITIVA",
        data_identificacao=d(-12), identificado_por="Eng. Carlos",
        data_prevista_resolucao=d(-6)), [fotos[2]])
    p3 = ctx.pendencias.salvar(Pendencia(
        None, t1, titulo="Cabo de aterramento solto no pé D", classificacao="IMPEDITIVA",
        data_identificacao=d(-12), identificado_por="Téc. Ana", data_prevista_resolucao=d(-4)))
    ctx.pendencias.registrar_solucao(Solucao(None, p3, descricao="Conector reapertado e "
                                             "resistência medida: 8 Ω.", data_solucao=d(-3),
                                             executado_por="Montadora XYZ",
                                             verificado_por="Téc. Ana"),
                                     "SANADA", [fotos[1]])
    ids = [t.id for t in torres]
    ctx.programacao.programar_lote(ids[:80], "COMPLETACAO_MECANICA", d(-10), "Equipe CM 1")
    ctx.programacao.programar_lote(ids[80:100], "COMPLETACAO_MECANICA", d(3), "Equipe CM 2",
                                   hora="07:30")
    ctx.programacao.programar_lote(ids[100:120], "COMPLETACAO_MECANICA", d(0), "Equipe CM 3",
                                   hora="13:00")
    ctx.programacao.programar_lote(ids[:30], "COMISSIONAMENTO", d(5), "Equipe COM")
    for p in ctx.programacao.listar()[:60]:
        ctx.programacao.marcar_executada(p.id, d(-random.randint(1, 9)))
    ctx.notificacoes.verificar()
    from comissionamento.services.agenda_service import Evento
    from comissionamento.services.equipamento_service import Equipamento
    for n, (tit, tipo, dd) in enumerate([("Energização do trecho 1", "Marco", 12),
                                         ("Reunião de liberação com o cliente", "Reunião", 3),
                                         ("Auditoria de qualidade", "Auditoria", -2),
                                         ("Início do comissionamento", "Marco", 5),
                                         ("Entrega da documentation as built", "Entrega", 25)]):
        ctx.agenda.salvar(Evento(None, tit, d(dd), "09:00" if n % 2 else None, tipo=tipo,
                                 responsavel="Eng. Carlos", concluido=(n == 2 and False)))
    fases = ctx.fases.ids()
    for nome, cod, est, val, f in [("Megômetro 5 kV", "EQ-001", "Calibrado", d(200), fases[:1]),
                                   ("Terrômetro digital", "EQ-002", "Calibrado", d(15), fases),
                                   ("Torquímetro 50–300 N·m", "EQ-003", "Calibrado", d(-3), fases[:1]),
                                   ("Microhmímetro 100 A", "EQ-004", "Em calibração", None, fases[1:]),
                                   ("Binóculo", "EQ-005", "Não se aplica", None, fases)]:
        ctx.equipamentos.salvar(Equipamento(None, nome, cod, f, estado_calibracao=est,
                                            validade_calibracao=val, responsavel="Téc. Ana",
                                            local_guarda="Almoxarifado canteiro 1",
                                            previsao_inicio=d(-5), previsao_fim=d(40)),
                                [fotos[0]] if cod == "EQ-001" else None)
    for i, (cor, txt) in enumerate((("#1F4E79", "ENGENHARIA"), ("#2E7D32", "TRANSMISSORA"))):
        im = Image.new("RGB", (420, 140), "white")
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, 140, 140], fill=cor)
        dr.text((160, 55), txt, fill=cor)
        im.save(ctx.paths.logos / f"logo_{i + 1}.png")
    ctx.config.definir("logos", [{"arquivo": "logos/logo_1.png", "na_interface": True, "no_pdf": True},
                                 {"arquivo": "logos/logo_2.png", "na_interface": True, "no_pdf": True},
                                 {"arquivo": None, "na_interface": True, "no_pdf": True}])
    ctx.config.definir("projeto", {"nome_lt": "LT 500 kV SE Norte – SE Sul", "empresa": "Exemplo"})
    return pid


def main(saida: Path):
    saida.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    from comissionamento.app.app_config import PreferenciasMemoria
    ctx = Contexto(tempfile.mkdtemp(), preferencias=PreferenciasMemoria())
    app.setStyleSheet(construir_qss(ctx.config.obter("tema.interface")["cores"]))
    pid = popular(ctx, Path(tempfile.mkdtemp()))
    t1 = ctx.torres.listar_resumo()[0].id
    tela = app.primaryScreen().availableGeometry()
    print("tela:", tela.width(), "x", tela.height())

    from comissionamento.ui.main_window import MainWindow
    from comissionamento.ui.dialogs.pendencia_form_dialog import PendenciaFormDialog
    from comissionamento.ui.dialogs.solucao_form_dialog import SolucaoFormDialog
    from comissionamento.ui.dialogs.torre_form_dialog import TorreFormDialog
    from comissionamento.ui.dialogs.torre_resumo_dialog import TorreResumoDialog
    from comissionamento.ui.dialogs.programacao_dialogs import (ProgramacaoFormDialog,
                                                               ProgramacaoLoteDialog)

    w = MainWindow(ctx)
    w.show()
    app.processEvents()
    problemas = []

    def cap(widget, nome):
        for _ in range(4):
            app.processEvents()
        widget.grab().save(str(saida / f"{nome}.png"))
        g = widget.frameGeometry()
        if g.width() > tela.width() or g.height() > tela.height():
            problemas.append(f"{nome}: {g.width()}x{g.height()} maior que a tela")

    for i, nome in enumerate(["01_torres", "02_pendencias", "03_programacao", "04_notificacoes"]):
        w.abas.setCurrentIndex(i)
        cap(w, nome)
    w.pg_notif.abas.setCurrentIndex(1)
    cap(w, "05_notif_config")
    w.abas.setCurrentWidget(w.pg_dash)
    cap(w, "13_dashboard")
    from PySide6.QtWidgets import QScrollArea
    sa = w.pg_dash.findChild(QScrollArea)
    sa.verticalScrollBar().setValue(sa.verticalScrollBar().maximum())
    cap(w, "13b_dashboard_baixo")
    # dashboard: todos os itens do catálogo, com visuais alternativos
    from comissionamento.ui.pages.dashboard_page import CATALOGO, PersonalizarDashboardDialog
    todos = [{"id": k, "visual": (v[2][1] if len(v[2]) > 1 else (v[2] or [None])[0])}
             for k, v in CATALOGO.items()]
    w.pg_dash._salvar_itens(todos)
    cap(w, "13c_dashboard_catalogo")
    pdlg = PersonalizarDashboardDialog(w.pg_dash.itens(), w)
    pdlg.show()
    cap(pdlg, "13d_personalizar_dashboard")
    pdlg.close()
    w.pg_dash._salvar_itens([])
    w.ctx.preferencias.definir_interface(dashboard=None)
    w.pg_dash._montar()
    w.abas.setCurrentWidget(w.pg_agenda)
    cap(w, "16_agenda")
    w.abas.setCurrentWidget(w.pg_equip)
    cap(w, "17_equipamentos")
    w.abas.setCurrentWidget(w.pg_config)
    cap(w, "14_configuracoes")
    from comissionamento.ui.relatorios_ui import RelatoriosLoteDialog
    dl = RelatoriosLoteDialog(ctx, w.pg_torres.ids_visiveis(), w)
    dl.show()
    cap(dl, "15_relatorios_lote")
    dl.close()

    from comissionamento.ui.dialogs.predefinicoes_dialog import PredefinicoesDialog
    from comissionamento.ui.dialogs.programacao_dialogs import EdicaoLoteDialog, PeriodoDialog
    from comissionamento.ui.dialogs.whatsapp_dialog import WhatsAppDialog
    from comissionamento.ui.pages.agenda_page import EventoDialog
    from comissionamento.ui.pages.equipamentos_page import EquipamentoDialog
    from comissionamento.ui.tutorial import TutorialDialog
    from comissionamento.services.compartilhar import texto_torre
    from comissionamento.ui.dialogs.auditoria_dialog import AuditoriaDialog
    from comissionamento.ui.dialogs.resumo_periodo_dialog import ResumoPeriodoDialog
    from comissionamento.ui.dialogs.importar_torres_dialog import ImportarTorresDialog
    from comissionamento.ui.dialogs.pedido_edicao import PedidoRecebidoDialog
    from comissionamento.services.importacao_torres import ImportadorTorres
    from comissionamento.services.sessao import Pedido
    from openpyxl import load_workbook
    modelo = ImportadorTorres(ctx).gerar_modelo(Path(tempfile.mkdtemp()) / "modelo.xlsx")
    wbm = load_workbook(modelo)
    wsm = wbm["Torres"]
    for i in range(1, 6):
        wsm.append([f"T-{240 + i:03d}", "AP", None, "Trecho 4", "Autoportante", None, None,
                    None, None, "Tubulão", "Tubulão", "Sapata", "Sapata"])
    wsm.append(["T-001", "AP-X"])
    wsm.append([None, "sem identificação"])
    wsm.append(["T-250", None, None, "Trecho 9", "Torre de ancoragem"])
    wbm.save(modelo)
    imp_dlg = ImportarTorresDialog(ctx, w)
    imp_dlg.carregar(str(modelo))
    pedido_falso = Pedido("x1", "s2", "Beto Souza", "NOTE-CAMPO-07", "s1", "2026-12-01T10:00:00+00:00")
    for nome, dlg in [("06_resumo", TorreResumoDialog(ctx, t1, w)),
                      ("07_form_torre", TorreFormDialog(ctx, t1, w)),
                      ("08_form_pendencia", PendenciaFormDialog(ctx, t1, pid, w)),
                      ("09_form_solucao", SolucaoFormDialog(ctx, pid, parent=w)),
                      ("10_prog_form", ProgramacaoFormDialog(ctx, torre_id=t1, parent=w)),
                      ("11_prog_lote", ProgramacaoLoteDialog(ctx, parent=w)),
                      ("19_predef_listas", PredefinicoesDialog(ctx, 0, w)),
                      ("20_predef_tipos", PredefinicoesDialog(ctx, 1, w)),
                      ("21_predef_fases", PredefinicoesDialog(ctx, 2, w)),
                      ("22_prog_edicao_lote", EdicaoLoteDialog(
                          ctx, [p.id for p in ctx.programacao.listar()[:5]], w)),
                      ("23_periodo", PeriodoDialog(ctx, "Compartilhar programação", parent=w)),
                      ("24_whatsapp_torre", WhatsAppDialog(
                          "Compartilhar T-001", lambda b: texto_torre(ctx, t1, b),
                          "Incluir pendências sanadas", w)),
                      ("25_evento", EventoDialog(ctx, parent=w)),
                      ("26_equipamento", EquipamentoDialog(ctx, ctx.equipamentos.listar()[0].id, parent=w)),
                      ("27_tutorial", TutorialDialog(w, iniciar_tour=lambda: None)),
                      ("32_predef_tipos_pendencia", PredefinicoesDialog(ctx, 3, w)),
                      ("33_auditoria", AuditoriaDialog(ctx, w)),
                      ("34_diario", ResumoPeriodoDialog(ctx, "DIA", w)),
                      ("35_semanario", ResumoPeriodoDialog(ctx, "SEMANA", w)),
                      ("36_importar", imp_dlg),
                      ("37_pedido_recebido", PedidoRecebidoDialog(pedido_falso, w))]:
        dlg.show()
        cap(dlg, nome)
        if nome == "06_resumo":
            dlg._scroll.verticalScrollBar().setValue(dlg._scroll.verticalScrollBar().maximum())
            cap(dlg, "06b_resumo_pendencias")
        dlg.close()

    # tour guiado
    w.abas.setCurrentIndex(0)
    w.tour()
    app.processEvents()
    cap(w, "28_tour_1")
    w._tour.ir(3)
    cap(w, "28_tour_torres")
    w._tour.ir(8)
    cap(w, "28_tour_agenda")
    w._tour.close()

    # agrupamento por trecho
    w.pg_torres.c_agrupar.setChecked(True)
    cap(w, "29_torres_por_trecho")
    w.pg_torres.c_agrupar.setChecked(False)

    # acessibilidade
    w._acessib(escala=1.3, negrito=True)
    cap(w, "30_acessib_fonte_negrito")
    w._acessib(escala=1.0, negrito=False, inverter=True)
    cap(w, "31_acessib_invertido")
    w._acessib(inverter=False)

    # janela estreita: botões continuam visíveis (barra quebra linha)
    w.abas.setCurrentIndex(0)
    w.resize(760, 560)
    cap(w, "12_janela_estreita")
    print("problemas de tamanho:", problemas or "nenhum")
    print("OK")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "capturas"))
