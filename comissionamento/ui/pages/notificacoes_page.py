"""Aba Notificações: central de avisos + configuração (prazos, Windows, e-mail)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QFormLayout,
                               QFrame, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QPlainTextEdit, QScrollArea, QSpinBox, QSplitter, QTabWidget,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ...core import tipos_pendencia as tp
from ...app import autostart
from ...app.agente import agente_em_execucao, iniciar_agente_em_segundo_plano
from ...app.app_config import AppConfig
from ...core.enums import Classificacao, SituacaoPrazo
from ...core.regras import formatar_data
from ...services import email_service, segredos
from ...services.erros import ErroValidacao
from ...services.verificacao import executar_verificacao
from ..icones import icon
from ..layout_util import LinhaFluxo
from ..mensagens import botao, erro, info
from ..widgets.pendencia_card import CORES_PRAZO, texto_prazo


def _tabela(colunas) -> QTableWidget:
    t = QTableWidget(0, len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setStretchLastSection(True)
    t.setWordWrap(False)
    return t


class NotificacoesPage(QWidget):
    abrir_torre = Signal(int)
    alterado = Signal()

    def __init__(self, ctx, mostrar_windows, parent=None):
        super().__init__(parent)
        self.setObjectName("Pagina")
        self.ctx = ctx
        self.mostrar_windows = mostrar_windows
        self.abas = QTabWidget()
        self.abas.addTab(self._central(), "Central de notificações")
        self.abas.addTab(self._configuracao(), "Configurar avisos (Windows e e-mail)")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 8)
        lay.addWidget(self.abas)

    # ================================================================== central
    def _central(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        self.lbl_cont = QLabel()
        self.lbl_cont.setTextFormat(Qt.RichText)
        b_verif = botao("Verificar prazos agora", primario=True)
        b_verif.setIcon(icon("sino", "#FFFFFF", 16))
        b_verif.clicked.connect(self.verificar_agora)
        b_lidas = botao("Marcar todas como lidas")
        b_lidas.clicked.connect(self._todas_lidas)
        b_limpar = botao("Limpar lidas do histórico")
        b_limpar.clicked.connect(self._limpar_lidas)
        self.so_nao_lidas = QCheckBox("Histórico: só não lidas")
        self.so_nao_lidas.toggled.connect(self._preencher_historico)
        barra = LinhaFluxo()
        barra.add(self.lbl_cont, b_verif, b_lidas, b_limpar, self.so_nao_lidas)
        lay.addWidget(barra)

        g1 = QGroupBox("Situação atual — pendências abertas com prazo vencido ou próximo")
        l1 = QVBoxLayout(g1)
        self.t_atual = _tabela(["Torre", "Pendência", "Classificação", "Prazo", "Situação",
                                "Responsável"])
        self.t_atual.doubleClicked.connect(lambda i: self._abrir(self.t_atual, i))
        l1.addWidget(self.t_atual)

        g2 = QGroupBox("Histórico de notificações enviadas")
        l2 = QVBoxLayout(g2)
        self.t_hist = _tabela(["Gerada em", "Aviso", "Detalhes", "Windows", "E-mail", "Lida"])
        self.t_hist.doubleClicked.connect(lambda i: self._abrir(self.t_hist, i, marcar=True))
        l2.addWidget(self.t_hist)
        dica = QLabel("Duplo clique abre a torre (e marca a notificação como lida).")
        dica.setProperty("secundario", True)
        l2.addWidget(dica)

        div = QSplitter(Qt.Vertical)
        div.addWidget(g1)
        div.addWidget(g2)
        div.setChildrenCollapsible(False)
        lay.addWidget(div, 1)
        return w

    def recarregar(self):
        self._preencher_atual()
        self._preencher_historico()
        self._carregar_config()

    def _preencher_atual(self):
        alertas = self.ctx.notificacoes.alertas_atuais()
        venc = sum(1 for _, s in alertas if s == SituacaoPrazo.VENCIDA)
        prox = len(alertas) - venc
        nao_lidas = self.ctx.notificacoes.contar_nao_lidas()
        self.lbl_cont.setText(f"<span style='color:#C62828'><b>{venc}</b> vencida(s)</span> · "
                              f"<span style='color:#EF6C00'><b>{prox}</b> perto do prazo</span> · "
                              f"<b>{nao_lidas}</b> não lida(s)")
        sinal = self.ctx.config.obter("sinalizacao")
        t = self.t_atual
        t.setRowCount(len(alertas))
        for i, (p, sit) in enumerate(alertas):
            vals = [p.torre_identificacao, f"{p.codigo} · {p.titulo}",
                    tp.rotulo(p.classificacao), formatar_data(p.data_prevista_resolucao),
                    texto_prazo(p, sit), p.responsavel or "—"]
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if j == 0:
                    it.setData(Qt.UserRole, p.torre_id)
                if j == 2:
                    it.setForeground(QColor(sinal.get(p.classificacao, {}).get("cor", "#000")))
                if j == 4:
                    it.setForeground(QColor(CORES_PRAZO[sit.value]))
                t.setItem(i, j, it)
        t.resizeColumnsToContents()

    def _preencher_historico(self, *_):
        itens = self.ctx.notificacoes.listar(self.so_nao_lidas.isChecked())
        t = self.t_hist
        t.setRowCount(len(itens))
        for i, n in enumerate(itens):
            vals = [n.criada_em[:16].replace("-", "/"), n.titulo, n.mensagem,
                    "✔" if n.enviada_windows else "", "✔" if n.enviada_email else "",
                    "sim" if n.lida else "não"]
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if j == 0:
                    it.setData(Qt.UserRole, n.torre_id)
                    it.setData(Qt.UserRole + 1, n.id)
                if not n.lida:
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                if j == 1:
                    it.setForeground(QColor(CORES_PRAZO.get(n.tipo, "#000")))
                if j >= 3:
                    it.setTextAlignment(Qt.AlignCenter)
                t.setItem(i, j, it)
        t.resizeColumnsToContents()

    def _abrir(self, tabela, index, marcar=False):
        it = tabela.item(index.row(), 0)
        if marcar and it.data(Qt.UserRole + 1):
            self.ctx.notificacoes.marcar_lida(it.data(Qt.UserRole + 1))
            self.alterado.emit()
        if it.data(Qt.UserRole):
            self.abrir_torre.emit(it.data(Qt.UserRole))
        self.recarregar()

    def _todas_lidas(self):
        self.ctx.notificacoes.marcar_todas_lidas()
        self.alterado.emit()
        self.recarregar()

    def _limpar_lidas(self):
        self.ctx.notificacoes.limpar_lidas()
        self.recarregar()

    def verificar_agora(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            novas, erro_email = executar_verificacao(self.ctx, None, self.mostrar_windows)
        finally:
            QApplication.restoreOverrideCursor()
        self.alterado.emit()
        self.recarregar()
        if erro_email:
            erro(self, f"As notificações foram geradas, mas o e-mail não foi enviado:\n\n"
                       f"{erro_email}")
        elif not novas:
            info(self, "Nenhum aviso novo. As pendências com prazo vencido ou próximo já foram "
                       "notificadas no período de repetição configurado.")

    # ================================================================== config
    def _configuracao(self) -> QWidget:
        externo = QWidget()
        le = QVBoxLayout(externo)
        le.setContentsMargins(0, 8, 0, 0)
        conteudo = QWidget()
        conteudo.setObjectName("Pagina")
        lay = QVBoxLayout(conteudo)

        aviso_local = QLabel("Estas preferências são suas (ficam neste computador) e podem ser "
                             "alteradas mesmo em modo somente leitura.")
        aviso_local.setWordWrap(True)
        aviso_local.setProperty("secundario", True)
        lay.addWidget(aviso_local)
        g1 = QGroupBox("Quando avisar")
        f1 = QFormLayout(g1)
        self.c_vencidas = QCheckBox("Avisar pendências com prazo de resolução VENCIDO")
        self.c_avencer = QCheckBox("Avisar pendências PRÓXIMAS do prazo")
        self.s_dias = QSpinBox()
        self.s_dias.setRange(0, 90)
        self.s_dias.setSuffix(" dia(s) antes do prazo")
        self.s_repetir = QSpinBox()
        self.s_repetir.setRange(1, 30)
        self.s_repetir.setSuffix(" dia(s)")
        self.s_intervalo = QSpinBox()
        self.s_intervalo.setRange(5, 1440)
        self.s_intervalo.setSingleStep(15)
        self.s_intervalo.setSuffix(" minutos")
        f1.addRow("", self.c_vencidas)
        f1.addRow("", self.c_avencer)
        f1.addRow("Considerar “próxima do prazo”", self.s_dias)
        f1.addRow("Repetir o aviso da mesma pendência a cada", self.s_repetir)
        f1.addRow("Verificar automaticamente a cada", self.s_intervalo)
        lay.addWidget(g1)

        g2 = QGroupBox("Notificação do Windows")
        f2 = QFormLayout(g2)
        self.c_windows = QCheckBox("Mostrar notificação na área de notificações do Windows")
        self.c_iniciar = QCheckBox("Manter as notificações ativas mesmo com o programa fechado "
                                   "(inicia com o Windows, ícone na bandeja)")
        if not autostart.suportado():
            self.c_iniciar.setToolTip("Disponível apenas no Windows")
        self.lbl_agente = QLabel()
        b_agente = botao("Iniciar agora")
        b_agente.clicked.connect(self._iniciar_agente)
        b_teste_win = botao("Testar notificação do Windows")
        b_teste_win.clicked.connect(lambda: self.mostrar_windows(
            "Comissionamento LT — teste", "As notificações do Windows estão funcionando."))
        linha = LinhaFluxo(espaco=6)
        linha.add(self.lbl_agente, b_agente, b_teste_win)
        f2.addRow("", self.c_windows)
        f2.addRow("", self.c_iniciar)
        f2.addRow("Agente de notificações", linha)
        lay.addWidget(g2)

        g3 = QGroupBox("E-mail")
        f3 = QFormLayout(g3)
        self.c_email = QCheckBox("Enviar e-mail com as notificações a partir deste computador")
        self.c_email.setToolTip("Ative em apenas um computador da equipe para não enviar e-mails "
                                "repetidos.")
        self.preset = QComboBox()
        self.preset.addItem("(escolher modelo)", None)
        for nome in email_service.PRESETS:
            self.preset.addItem(nome, nome)
        self.preset.currentIndexChanged.connect(self._aplicar_preset)
        self.e_servidor = QLineEdit()
        self.s_porta = QSpinBox()
        self.s_porta.setRange(1, 65535)
        self.c_seg = QComboBox()
        for v, r in (("STARTTLS", "STARTTLS (recomendado, porta 587)"), ("SSL", "SSL/TLS (porta 465)"),
                     ("NENHUMA", "Sem criptografia (porta 25)")):
            self.c_seg.addItem(r, v)
        self.e_usuario = QLineEdit()
        self.e_usuario.setPlaceholderText("login do e-mail (normalmente o próprio endereço)")
        self.e_senha = QLineEdit()
        self.e_senha.setEchoMode(QLineEdit.Password)
        self.e_senha.setPlaceholderText("senha ou “senha de app”")
        self.e_remetente = QLineEdit()
        self.e_dest = QPlainTextEdit()
        self.e_dest.setPlaceholderText("Um e-mail por linha (ou separados por vírgula)")
        self.e_dest.setFixedHeight(70)
        self.e_assunto = QLineEdit()
        aviso_senha = QLabel("A senha fica guardada só neste computador, protegida pelo Windows "
                             "(não vai para o diretório de dados). Para Microsoft 365 / Gmail com "
                             "verificação em duas etapas, use uma “senha de app”.")
        aviso_senha.setWordWrap(True)
        aviso_senha.setProperty("secundario", True)
        b_teste_mail = botao("Enviar e-mail de teste")
        b_teste_mail.clicked.connect(self._teste_email)
        f3.addRow("", self.c_email)
        f3.addRow("Modelo", self.preset)
        f3.addRow("Servidor SMTP", self.e_servidor)
        f3.addRow("Porta", self.s_porta)
        f3.addRow("Segurança", self.c_seg)
        f3.addRow("Usuário", self.e_usuario)
        f3.addRow("Senha", self.e_senha)
        f3.addRow("", aviso_senha)
        f3.addRow("Remetente", self.e_remetente)
        f3.addRow("Destinatários", self.e_dest)
        f3.addRow("Assunto", self.e_assunto)
        f3.addRow("", b_teste_mail)
        lay.addWidget(g3)
        lay.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(conteudo)
        le.addWidget(scroll, 1)
        rodape = QHBoxLayout()           # fora da rolagem: sempre visível
        rodape.addStretch()
        b_salvar = botao("Salvar configurações", primario=True)
        b_salvar.clicked.connect(self._salvar)
        rodape.addWidget(b_salvar)
        le.addLayout(rodape)
        self._carregar_config()
        return externo

    def _carregar_config(self):
        n = self.ctx.notificacoes.preferencias()
        self.c_vencidas.setChecked(n.get("avisar_vencidas", True))
        self.c_avencer.setChecked(n.get("avisar_a_vencer", True))
        self.s_dias.setValue(int(n.get("dias_antecedencia", 3)))
        self.s_repetir.setValue(int(n.get("repetir_a_cada_dias", 1)))
        self.s_intervalo.setValue(int(n.get("intervalo_minutos", 60)))
        self.c_windows.setChecked(n.get("windows", True))
        self.c_iniciar.setChecked(n.get("iniciar_com_windows", True))
        self.c_email.setChecked(n.get("email", False))
        e = self.ctx.preferencias.email()
        self.e_servidor.setText(e.get("servidor", ""))
        self.s_porta.setValue(int(e.get("porta") or 587))
        self.c_seg.setCurrentIndex(max(0, self.c_seg.findData(e.get("seguranca", "STARTTLS"))))
        self.e_usuario.setText(e.get("usuario", ""))
        self.e_remetente.setText(e.get("remetente", ""))
        self.e_dest.setPlainText("\n".join(e.get("destinatarios") or []))
        self.e_assunto.setText(e.get("assunto", ""))
        self.e_senha.setText(segredos.revelar(self.ctx.preferencias.senha_protegida()))
        self._status_agente()

    def _status_agente(self):
        rodando = agente_em_execucao()
        self.lbl_agente.setText("● em execução" if rodando else "○ parado")
        self.lbl_agente.setStyleSheet(f"color: {'#2E7D32' if rodando else '#C62828'};"
                                      "font-weight:600;")

    def _iniciar_agente(self):
        iniciar_agente_em_segundo_plano()
        from PySide6.QtCore import QTimer
        QTimer.singleShot(2500, self._status_agente)

    def _aplicar_preset(self):
        nome = self.preset.currentData()
        if nome:
            srv, porta, seg = email_service.PRESETS[nome]
            if srv:
                self.e_servidor.setText(srv)
            self.s_porta.setValue(porta)
            self.c_seg.setCurrentIndex(self.c_seg.findData(seg))

    def _email_cfg(self) -> dict:
        dest = [d.strip() for d in self.e_dest.toPlainText().replace(",", "\n")
                .replace(";", "\n").splitlines() if d.strip()]
        return {"servidor": self.e_servidor.text().strip(), "porta": self.s_porta.value(),
                "seguranca": self.c_seg.currentData(), "usuario": self.e_usuario.text().strip(),
                "remetente": self.e_remetente.text().strip(), "destinatarios": dest,
                "assunto": self.e_assunto.text().strip()
                or "[Comissionamento LT] Pendências com prazo vencido / a vencer"}

    def _salvar(self):
        pref = self.ctx.notificacoes.preferencias()
        pref.update({"avisar_vencidas": self.c_vencidas.isChecked(),
                     "avisar_a_vencer": self.c_avencer.isChecked(),
                     "dias_antecedencia": self.s_dias.value(),
                     "repetir_a_cada_dias": self.s_repetir.value(),
                     "intervalo_minutos": self.s_intervalo.value(),
                     "windows": self.c_windows.isChecked(),
                     "iniciar_com_windows": self.c_iniciar.isChecked(),
                     "email": self.c_email.isChecked()})
        cfg_email = self._email_cfg()
        if pref["email"]:
            try:
                email_service.validar_config(cfg_email)
            except ErroValidacao as e:
                erro(self, f"Configuração de e-mail incompleta: {e}")
                return
        self.ctx.preferencias.salvar(notificacoes=pref, email=cfg_email,
                                     senha_protegida=segredos.proteger(self.e_senha.text()))
        try:
            autostart.definir(pref["windows"] and pref["iniciar_com_windows"])
        except OSError as e:
            erro(self, f"Não foi possível configurar o início automático:\n{e}")
        if pref["windows"] and pref["iniciar_com_windows"]:
            self._iniciar_agente()
        self.alterado.emit()
        self.recarregar()
        info(self, "Configurações de notificação salvas.")

    def _teste_email(self):
        cfg = self._email_cfg()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            email_service.enviar(cfg, self.e_senha.text(), "[Comissionamento LT] E-mail de teste",
                                 "Este é um e-mail de teste do programa Comissionamento LT "
                                 "Simplificado. Se você recebeu, a configuração está correta.")
        except Exception as e:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            erro(self, f"Não foi possível enviar o e-mail de teste:\n\n{e}")
            return
        QApplication.restoreOverrideCursor()
        info(self, "E-mail de teste enviado para: " + ", ".join(cfg["destinatarios"]))
