"""Janela principal."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton,
                               QSystemTrayIcon, QTabWidget, QVBoxLayout, QWidget)

from .. import APP_NAME, __version__
from ..services.backup_service import fazer_backup
from .dialogs.campos_manager_dialog import CamposManagerDialog
from .dialogs.torre_form_dialog import TorreFormDialog
from .dialogs.torre_lote_dialog import TorreLoteDialog
from .dialogs.torre_resumo_dialog import TorreResumoDialog
from .icones import icon, pixmap
from .layout_util import ajustar_a_tela
from .edicao import requer_edicao
from .mensagens import info
from .pages.agenda_page import AgendaPage
from .pages.configuracoes_page import ConfiguracoesPage
from .pages.equipamentos_page import EquipamentosPage
from .pages.dashboard_page import DashboardPage
from .pages.notificacoes_page import NotificacoesPage
from .pages.pendencias_page import PendenciasPage
from .pages.programacao_page import ProgramacaoPage
from .pages.placeholder_page import PlaceholderPage
from .pages.torres_page import TorresPage
from .theme.qss_builder import ESCALA_MAX, ESCALA_MIN, acessibilidade_de, texto_sobre
from .widgets.indicador_sinal import IndicadorSinal
from .widgets.torre_grid import definir_escala


class MainWindow(QMainWindow):
    pedir_troca_diretorio = Signal()
    pedir_exemplo = Signal()
    pedir_assumir = Signal()
    pedir_solicitar = Signal()
    pedir_liberar = Signal()
    pedir_atualizar = Signal()
    pedir_alterar_usuario = Signal()
    pedir_reconstruir = Signal()
    fechando = Signal()

    def __init__(self, ctx, controlador=None, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.controlador = controlador
        self.reconstruindo = False
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(720, 480)
        ajustar_a_tela(self, 1320, 860, fracao=0.95)
        tema = ctx.config.obter("tema.interface")["cores"]
        definir_escala(acessibilidade_de(ctx).get("escala", 1.0))
        self.setWindowIcon(icon("torre", tema["primaria"], 64))

        central = QWidget()
        central.setObjectName("Pagina")
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self._cabecalho(tema))
        self.barra_sessao = None
        if controlador is not None:
            from .widgets.barra_sessao import BarraSessao
            self.barra_sessao = BarraSessao(controlador)
            self.barra_sessao.assumir.connect(self.pedir_assumir)
            self.barra_sessao.solicitar.connect(self.pedir_solicitar)
            self.barra_sessao.liberar.connect(self.pedir_liberar)
            self.barra_sessao.atualizar.connect(self.pedir_atualizar)
            lay.addWidget(self.barra_sessao)

        self.abas = QTabWidget()
        self.abas.setDocumentMode(True)
        self._tray = None
        self.pg_torres = TorresPage(ctx)
        self.pg_pend = PendenciasPage(ctx)
        self.pg_prog = ProgramacaoPage(ctx)
        self.pg_notif = NotificacoesPage(ctx, self.mostrar_notificacao_windows)
        self.pg_config = ConfiguracoesPage(ctx)
        self.abas.addTab(self.pg_torres, "Torres")
        self.abas.addTab(self.pg_pend, "Pendências")
        self.abas.addTab(self.pg_prog, "Programação")
        self.idx_notif = self.abas.addTab(self.pg_notif, "Notificações")
        self.pg_dash = DashboardPage(ctx)
        self.idx_dash = self.abas.addTab(self.pg_dash, "Dashboard")
        self.pg_agenda = AgendaPage(ctx)
        self.abas.addTab(self.pg_agenda, "Agenda")
        self.pg_equip = EquipamentosPage(ctx)
        self.abas.addTab(self.pg_equip, "Equipamentos")
        self.abas.addTab(self.pg_config, "Configurações")
        lay.addWidget(self.abas, 1)
        self.setCentralWidget(central)

        self._menus()
        self.pg_torres.abrir_torre.connect(self.abrir_torre)
        self.pg_torres.nova_torre.connect(self.nova_torre)
        self.pg_torres.lote.connect(self.torres_em_lote)
        self.pg_torres.importar.connect(self.importar_torres)
        self.pg_torres.gerenciar_campos.connect(self.gerenciar_campos)
        self.pg_config.trocar_diretorio.connect(self.pedir_troca_diretorio)
        self.pg_config.backup_agora.connect(self.backup_manual)
        self.pg_pend.abrir_torre.connect(self.abrir_torre)
        self.pg_torres.relatorios_pdf.connect(self.relatorios_pdf)
        self.pg_torres.exportar_excel.connect(self.exportar_excel)
        self.pg_dash.ir_para_pendencias.connect(self._ir_para_pendencias)
        self.pg_config.aparencia_alterada.connect(self._aparencia_alterada)
        self.pg_notif.abrir_torre.connect(self.abrir_torre)
        self.pg_notif.alterado.connect(self._atualizar_sino)
        self.abas.currentChanged.connect(self._aba_mudou)
        if controlador is not None:
            controlador.sinal_mudou.connect(self.sinal.definir)
            if controlador.ultimo_resultado is not None:
                self.sinal.definir(controlador.ultimo_resultado)
        else:
            self.sinal.hide()
        self.recarregar()
        if controlador is not None and not ctx.preferencias.interface().get("tutorial_visto"):
            QTimer.singleShot(1500, self._oferecer_tutorial)

        # verificação periódica (quando o agente da bandeja não estiver rodando)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._verificacao_periodica)
        self._timer.start(60_000)
        QTimer.singleShot(4000, self._iniciar_notificacoes)

    # ------------------------------------------------------------------ montagem
    def _cabecalho(self, tema) -> QWidget:
        w = QWidget()
        w.setObjectName("Cabecalho")
        w.setFixedHeight(64)
        h = QHBoxLayout(w)
        h.setContentsMargins(16, 6, 16, 6)
        ic = QLabel()
        ic.setPixmap(pixmap("torre", texto_sobre(tema["primaria"]), 36))
        h.addWidget(ic)
        col = QVBoxLayout()
        col.setSpacing(0)
        t = QLabel(APP_NAME)
        t.setObjectName("TituloApp")
        projeto = self.ctx.config.obter("projeto") or {}
        s = QLabel(projeto.get("nome_lt") or "Gestão de pendências e comissionamento")
        s.setObjectName("SubtituloApp")
        col.addWidget(t)
        col.addWidget(s)
        h.addLayout(col)
        h.addStretch()
        self.b_sino = QPushButton()
        self.b_sino.setCursor(Qt.PointingHandCursor)
        self.b_sino.setToolTip("Central de notificações")
        self.b_sino.setIconSize(QSize(22, 22))
        self.b_sino.setStyleSheet(f"QPushButton {{ background: transparent; border: none;"
                                  f"color: {texto_sobre(tema['primaria'])}; font-weight: 700;"
                                  f"font-size: 11pt; padding: 4px 10px; }}"
                                  f"QPushButton:hover {{ background: rgba(255,255,255,0.15);"
                                  f"border-radius: 6px; }}")
        self.b_sino.clicked.connect(self.abrir_notificacoes)
        self.sinal = IndicadorSinal(texto_sobre(tema["primaria"]))
        self.caixa_status = QWidget()
        cs = QHBoxLayout(self.caixa_status)
        cs.setContentsMargins(0, 0, 0, 0)
        cs.setSpacing(2)
        cs.addWidget(self.sinal)
        cs.addWidget(self.b_sino)
        h.addWidget(self.caixa_status)
        for logo in self.ctx.config.obter("logos") or []:
            arq = logo.get("arquivo")
            if arq and logo.get("na_interface"):
                caminho = self.ctx.paths.absoluto(arq)
                px = QPixmap(str(caminho))
                if not px.isNull():
                    lbl = QLabel()
                    lbl.setPixmap(px.scaledToHeight(44, Qt.SmoothTransformation))
                    h.addWidget(lbl)
        return w

    def _menus(self):
        mb = self.menuBar()
        m_arq = mb.addMenu("&Arquivo")
        self._acao(m_arq, "Trocar pasta de dados / modo de uso…", self.pedir_troca_diretorio.emit)
        self._acao(m_arq, "Abrir pasta de dados", lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(self.ctx.paths.raiz))))
        self._acao(m_arq, "Atualizar dados da pasta compartilhada", self.pedir_atualizar.emit,
                   QKeySequence.Refresh)
        requer_edicao(self._acao(m_arq, "Fazer backup agora", self.backup_manual))
        m_arq.addSeparator()
        self._acao(m_arq, "Sair", self.close, QKeySequence.Quit)

        m_cad = mb.addMenu("&Cadastros")
        requer_edicao(self._acao(m_cad, "Nova torre…", self.nova_torre, QKeySequence.New))
        requer_edicao(self._acao(m_cad, "Cadastrar torres em lote…", self.torres_em_lote))
        requer_edicao(self._acao(m_cad, "Importar torres de planilha Excel…", self.importar_torres))
        m_cad.addSeparator()
        requer_edicao(self._acao(m_cad, "Gerenciar campos da torre…", self.gerenciar_campos))
        self._acao(m_cad, "Pré-definições (listas suspensas)…", lambda: self.predefinicoes(0))
        self._acao(m_cad, "Tipos de torre…", lambda: self.predefinicoes(1))
        self._acao(m_cad, "Fases do projeto…", lambda: self.predefinicoes(2))
        self._acao(m_cad, "Tipos de pendência…", lambda: self.predefinicoes(3))

        m_ed = mb.addMenu("&Edição")
        m_ed.menuAction().setVisible(self.controlador is not None)   # só no modo equipe
        self._acao(m_ed, "Assumir edição", self.pedir_assumir.emit)
        self._acao(m_ed, "Solicitar edição a quem está editando…", self.pedir_solicitar.emit)
        self._acao(m_ed, "Liberar edição", self.pedir_liberar.emit)
        m_us = mb.addMenu("&Usuário")
        self._acao(m_us, "Alterar meu nome de usuário…", self.pedir_alterar_usuario.emit)

        m_ex = mb.addMenu("E&xibir")
        self._acao(m_ex, "Aumentar fonte", lambda: self._escala(+0.1), QKeySequence.ZoomIn)
        self._acao(m_ex, "Diminuir fonte", lambda: self._escala(-0.1), QKeySequence.ZoomOut)
        self._acao(m_ex, "Tamanho de fonte padrão", lambda: self._escala(None), "Ctrl+0")
        m_ex.addSeparator()
        a = self.acessib = acessibilidade_de(self.ctx)
        self.a_inv = self._acao(m_ex, "Inverter cores", lambda c: self._acessib(inverter=c))
        self.a_inv.setCheckable(True)
        self.a_inv.setChecked(bool(a.get("inverter")))
        self.a_neg = self._acao(m_ex, "Texto em negrito", lambda c: self._acessib(negrito=c))
        self.a_neg.setCheckable(True)
        self.a_neg.setChecked(bool(a.get("negrito")))

        m_rel = mb.addMenu("&Relatórios")
        self._acao(m_rel, "Diário (hoje)…", lambda: self.resumo_periodo("DIA"), "Ctrl+D")
        self._acao(m_rel, "Semanário (semana)…", lambda: self.resumo_periodo("SEMANA"))
        self._acao(m_rel, "Mês…", lambda: self.resumo_periodo("MES"))
        m_rel.addSeparator()
        self._acao(m_rel, "Exportar torres em lote (PDF ou Excel)…", self.relatorios_pdf)
        self._acao(m_rel, "Exportar tudo para Excel…", self.exportar_excel)
        m_rel.addSeparator()
        self._acao(m_rel, "Abrir pasta de relatórios", lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(self.ctx.paths.relatorios))))
        self._acao(m_rel, "Abrir pasta de exportações", lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(self.ctx.paths.exportacoes))))

        m_fer = mb.addMenu("&Ferramentas")
        self._acao(m_fer, "Auditoria dos dados (procurar erros e inconsistências)…",
                   self.auditoria, "Ctrl+Shift+A")
        self._acao(m_fer, "Diário / Semanário / Mês…", lambda: self.resumo_periodo("DIA"))

        m_aj = mb.addMenu("A&juda")
        self._acao(m_aj, "Tutorial…", self.tutorial, QKeySequence.HelpContents)
        self._acao(m_aj, "Tour guiado pelas principais funções", self.tour)
        self._acao(m_aj, "Abrir o projeto de exemplo…", self.pedir_exemplo.emit)
        m_aj.addSeparator()
        self._acao(m_aj, "Leia-me: instalação e solução de problemas", self.leia_me)
        self._acao(m_aj, "Sobre", self.sobre)

    def _acao(self, menu, texto, slot, atalho=None):
        a = QAction(texto, self)
        if atalho:
            a.setShortcut(atalho)
        a.triggered.connect(slot)
        menu.addAction(a)
        return a

    # ------------------------------------------------------------------ ações
    def recarregar(self):
        self.ctx.tipos_pendencia.sincronizar()
        self.pg_torres.recarregar()
        self.pg_dash.recarregar()
        self.pg_pend.recarregar()
        self.pg_prog.recarregar()
        self.pg_notif.recarregar()
        self.pg_agenda.recarregar()
        self.pg_equip.recarregar()
        self.pg_config.recarregar()
        self._atualizar_sino()
        modo = "Modo equipe — " if self.controlador is not None else ""
        self.statusBar().showMessage(f"{modo}Dados em: {self.ctx.paths.raiz}")

    def abrir_torre(self, torre_id: int):
        if torre_id is None or not self.ctx.torres.obter(torre_id):
            return
        dlg = TorreResumoDialog(self.ctx, torre_id, self)
        dlg.exec()
        if dlg.alterado:
            self.recarregar()

    # ------------------------------------------------------------------ relatórios
    def relatorios_pdf(self):
        from .relatorios_ui import gerar_pdfs_varias
        gerar_pdfs_varias(self, self.ctx, self.pg_torres.ids_visiveis())

    def exportar_excel(self):
        from .relatorios_ui import exportar_excel
        exportar_excel(self, self.ctx)

    # ------------------------------------------------------------------ ferramentas
    def auditoria(self):
        from .dialogs.auditoria_dialog import AuditoriaDialog
        dlg = AuditoriaDialog(self.ctx, self)
        dlg.exec()
        if dlg.alterou:
            self.recarregar()

    def resumo_periodo(self, tipo: str = "DIA"):
        from .dialogs.resumo_periodo_dialog import ResumoPeriodoDialog
        ResumoPeriodoDialog(self.ctx, tipo, self).exec()

    # ------------------------------------------------------------------ pré-definições
    def predefinicoes(self, aba: int = 0):
        from .dialogs.predefinicoes_dialog import PredefinicoesDialog
        dlg = PredefinicoesDialog(self.ctx, aba, self)
        dlg.exec()
        if dlg.alterado:
            if self.controlador is not None:
                self.pedir_reconstruir.emit()      # tipos/fases mudam abas, legendas e cores
            else:
                self.recarregar()

    # ------------------------------------------------------------------ acessibilidade
    def _escala(self, delta):
        a = acessibilidade_de(self.ctx)
        atual = float(a.get("escala") or 1.0)
        novo = 1.0 if delta is None else round(max(ESCALA_MIN, min(ESCALA_MAX, atual + delta)), 2)
        if novo != atual:
            self._acessib(escala=novo)
        self.statusBar().showMessage(f"Tamanho da fonte: {round(novo * 100)}%", 4000)

    def _acessib(self, **valores):
        a = acessibilidade_de(self.ctx)
        a.update(valores)
        self.ctx.preferencias.definir_interface(acessibilidade=a)
        self._aplicar_acessibilidade()

    def _aplicar_acessibilidade(self):
        if self.controlador is not None:
            self.pedir_reconstruir.emit()
            return
        from PySide6.QtWidgets import QApplication
        from .theme.qss_builder import aplicar_na_aplicacao
        definir_escala(acessibilidade_de(self.ctx).get("escala", 1.0))
        aplicar_na_aplicacao(QApplication.instance(), self.ctx)

    # ------------------------------------------------------------------ ajuda
    def tutorial(self):
        from .tutorial import TutorialDialog
        TutorialDialog(self, iniciar_tour=self.tour).exec()

    def tour(self):
        from .tutorial import iniciar_tour
        self._tour = iniciar_tour(self)

    def leia_me(self):
        import sys
        from pathlib import Path
        base = Path(sys.executable).parent if getattr(sys, "frozen", False) \
            else Path(__file__).resolve().parents[2]
        arq = base / "LEIA-ME_INSTALACAO.txt"
        if arq.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(arq)))
        else:
            QMessageBox.information(self, "Leia-me", f"Arquivo não encontrado:\n{arq}")

    def _oferecer_tutorial(self):
        self.ctx.preferencias.definir_interface(tutorial_visto=True)
        box = QMessageBox(self)
        box.setWindowTitle("Bem-vindo")
        box.setIcon(QMessageBox.Information)
        box.setText("Quer conhecer as principais funções do programa?\n\nVocê pode fazer um "
                    "tour guiado agora ou abrir o tutorial completo. Ambos ficam sempre "
                    "disponíveis no menu Ajuda.")
        b_tour = box.addButton("Fazer o tour", QMessageBox.AcceptRole)
        b_tut = box.addButton("Abrir o tutorial", QMessageBox.ActionRole)
        box.addButton("Agora não", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is b_tour:
            self.tour()
        elif box.clickedButton() is b_tut:
            self.tutorial()

    def _ir_para_pendencias(self, situacao: str):
        self.abas.setCurrentWidget(self.pg_pend)
        self.pg_pend.filtrar_prazo(situacao or None)

    def _aparencia_alterada(self):
        if self.controlador is not None:
            self.pedir_reconstruir.emit()        # a aplicação remonta a janela com o novo tema
        else:
            self._aplicar_acessibilidade()
            self.recarregar()

    # ------------------------------------------------------------------ notificações
    def _aba_mudou(self, i):
        w = self.abas.widget(i)
        if hasattr(w, "recarregar") and w is not self.pg_torres:
            w.recarregar()

    def abrir_notificacoes(self):
        self.abas.setCurrentIndex(self.idx_notif)
        self.pg_notif.abas.setCurrentIndex(0)

    def _atualizar_sino(self):
        n = self.ctx.notificacoes.contar_nao_lidas()
        alertas = len(self.ctx.notificacoes.alertas_atuais())
        tema = self.ctx.config.obter("tema.interface")["cores"]
        cor = "#FFD54F" if n else texto_sobre(tema["primaria"])
        self.b_sino.setIcon(icon("sino", cor, 22))
        self.b_sino.setText(f" {n}" if n else "")
        self.b_sino.setToolTip(f"{n} notificação(ões) não lida(s) · {alertas} pendência(s) com "
                               "prazo vencido ou próximo")
        self.abas.setTabText(self.idx_notif, f"Notificações ({n})" if n else "Notificações")

    def mostrar_notificacao_windows(self, titulo: str, corpo: str):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            QMessageBox.information(self, titulo, corpo)
            return
        if self._tray is None:
            tema = self.ctx.config.obter("tema.interface")["cores"]
            self._tray = QSystemTrayIcon(QIcon(pixmap("torre", tema["primaria"], 32)), self)
            self._tray.setToolTip("Comissionamento LT")
            self._tray.messageClicked.connect(self._trazer_para_frente)
        self._tray.show()
        self._tray.showMessage(titulo, corpo, QSystemTrayIcon.Warning, 15_000)

    def _trazer_para_frente(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.abrir_notificacoes()

    def _iniciar_notificacoes(self):
        from ..app import autostart
        from ..app.agente import iniciar_agente_em_segundo_plano
        pref = self.ctx.notificacoes.preferencias()
        ativo = pref.get("windows") and pref.get("iniciar_com_windows")
        try:
            if autostart.suportado():
                autostart.definir(bool(ativo))
            if ativo and autostart.suportado():
                iniciar_agente_em_segundo_plano()
        except Exception:
            pass
        self._verificacao_periodica(forcar=True)

    def _verificacao_periodica(self, forcar: bool = False):
        from ..app.agente import agente_em_execucao
        from ..services.verificacao import executar_verificacao
        self._minutos = getattr(self, "_minutos", 0) + (0 if forcar else 1)
        intervalo = int(self.ctx.notificacoes.preferencias().get("intervalo_minutos", 60))
        if forcar or self._minutos >= intervalo:
            self._minutos = 0
            if not agente_em_execucao():
                try:
                    executar_verificacao(self.ctx, None, self.mostrar_notificacao_windows)
                except Exception:
                    pass
        self._atualizar_sino()

    def nova_torre(self):
        dlg = TorreFormDialog(self.ctx, parent=self)
        if dlg.exec() or dlg.campos_alterados:
            self.recarregar()

    def importar_torres(self):
        from .dialogs.importar_torres_dialog import ImportarTorresDialog
        dlg = ImportarTorresDialog(self.ctx, self)
        dlg.exec()
        if dlg.importou:
            self.recarregar()

    def torres_em_lote(self):
        if TorreLoteDialog(self.ctx, self).exec():
            self.recarregar()

    def gerenciar_campos(self):
        dlg = CamposManagerDialog(self.ctx, self)
        dlg.exec()
        if dlg.alterado:
            self.recarregar()

    def backup_manual(self):
        from .edicao import pode_editar
        if not pode_editar(self):
            return
        destino = fazer_backup(self.ctx.db, self.ctx.paths.backups, motivo="manual")
        info(self, f"Backup salvo em:\n{destino}")

    def closeEvent(self, evento):
        if not self.reconstruindo:
            self.fechando.emit()
        self._timer.stop()
        super().closeEvent(evento)

    def sobre(self):
        from .. import AUTOR, REPO_URL
        QMessageBox.about(
            self, "Sobre",
            f"<b>{APP_NAME}</b><br>Versão {__version__}<br><br>"
            "Gestão de comissionamento de linhas de transmissão.<br><br>"
            f"Copyright © 2026 {AUTOR}.<br>Software livre sob a <b>licença MIT</b>, fornecido "
            "“como está”, sem garantia de qualquer tipo.<br>Inclui componentes de terceiros "
            "(Qt/PySide6 — LGPL v3, ReportLab, openpyxl, Pillow e outros): veja "
            "AVISOS_DE_TERCEIROS.txt na pasta do programa.<br><br>"
            f"Código-fonte, novas versões e relato de problemas:<br>"
            f"<a href='{REPO_URL}'>{REPO_URL}</a>")
