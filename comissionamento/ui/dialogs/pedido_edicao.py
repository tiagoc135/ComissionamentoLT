"""Pedido de edição entre usuários: quem está em leitura pede; quem edita tem 15 s para responder."""
from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel, QProgressBar,
                               QVBoxLayout)

from ...services.sessao import FOLGA_TRANSFERENCIA, PRAZO_RESPOSTA, VALIDADE_PEDIDO
from ..mensagens import botao

ESPERA_SINCRONIZACAO = 150        # segundos esperando o OneDrive entregar o banco publicado


class PedidoRecebidoDialog(QDialog):
    """Mostrado para quem está editando. Sem resposta em 15 s = recusa automática."""

    def __init__(self, pedido, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pedido de edição")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setMinimumWidth(460)
        self.aceito = False
        self.automatico = False
        self.restante = PRAZO_RESPOSTA
        txt = QLabel(f"<b>{pedido.de_usuario}</b> (computador {pedido.de_maquina}) pede para "
                     "assumir a edição.<br><br>Se aceitar, suas alterações são publicadas, a "
                     "edição passa para essa pessoa e você fica em <b>somente leitura</b>.")
        txt.setWordWrap(True)
        txt.setTextFormat(Qt.RichText)
        self.lbl = QLabel()
        self.barra = QProgressBar()
        self.barra.setRange(0, PRAZO_RESPOSTA)
        self.barra.setTextVisible(False)
        b_rec = botao("Recusar")
        b_rec.clicked.connect(self.reject)
        b_ac = botao("Aceitar e passar a edição", primario=True)
        b_ac.clicked.connect(self._aceitar)
        rod = QHBoxLayout()
        rod.addStretch()
        rod.addWidget(b_rec)
        rod.addWidget(b_ac)
        lay = QVBoxLayout(self)
        lay.addWidget(txt)
        lay.addWidget(self.lbl)
        lay.addWidget(self.barra)
        lay.addLayout(rod)
        self.t = QTimer(self)
        self.t.timeout.connect(self._tique)
        self.t.start(1000)
        self._atualizar()
        QApplication.beep()
        if parent is not None:
            QApplication.alert(parent.window(), 0)

    def _atualizar(self):
        self.lbl.setText(f"Sem resposta, o pedido será <b>recusado automaticamente</b> em "
                         f"<b>{self.restante} s</b>.")
        self.barra.setValue(self.restante)

    def _tique(self):
        self.restante -= 1
        if self.restante <= 0:
            self.automatico = True
            self.t.stop()
            self.reject()
            return
        self._atualizar()

    def _aceitar(self):
        self.aceito = True
        self.t.stop()
        self.accept()

    def done(self, r):
        self.t.stop()
        super().done(r)


class SolicitarEdicaoDialog(QDialog):
    """Mostrado para quem pede: aguarda a resposta e depois a sincronização do banco publicado.

    Termina com accept() quando já é seguro assumir a edição."""

    def __init__(self, ctrl, pedido=None, sha_inicial: str | None = None,
                 dono_nome: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Solicitar edição")
        self.setMinimumWidth(500)
        self.ctrl, self.pedido = ctrl, pedido
        self.inicio = time.monotonic()
        self.sha = sha_inicial
        self.sincronizado_em = None
        self.mensagem_final = ""
        self.dono_nome = dono_nome
        self.lbl = QLabel()
        self.lbl.setWordWrap(True)
        self.lbl.setTextFormat(Qt.RichText)
        self.barra = QProgressBar()
        self.barra.setRange(0, 0)
        self.b_cancelar = botao("Cancelar pedido")
        self.b_cancelar.clicked.connect(self._cancelar)
        rod = QHBoxLayout()
        rod.addStretch()
        rod.addWidget(self.b_cancelar)
        lay = QVBoxLayout(self)
        lay.addWidget(self.lbl)
        lay.addWidget(self.barra)
        lay.addLayout(rod)
        self.estado = "sincronizando" if sha_inicial else "aguardando"
        if self.estado == "sincronizando":
            self.inicio_sinc = time.monotonic()
        self.t = QTimer(self)
        self.t.timeout.connect(self._tique)
        self.t.start(1000)
        self._tique()

    def _texto_aguardando(self, s: int):
        return (f"Pedido enviado para <b>{self.dono_nome}</b>.<br>Quando o pedido chegar ao "
                f"computador dessa pessoa (sincronização do OneDrive), ela terá "
                f"{PRAZO_RESPOSTA} s para aceitar; sem resposta, o pedido é recusado "
                f"automaticamente.<br><br>Aguardando resposta… ({s} s)")

    def _tique(self):
        agora = time.monotonic()
        if self.estado == "aguardando":
            dec = int(agora - self.inicio)
            self.lbl.setText(self._texto_aguardando(dec))
            try:
                r = self.ctrl.ger.ler_resposta(self.pedido.id)
            except OSError:
                r = None
            if r:
                if not r.get("aceito"):
                    self._fim(False, f"{r.get('de_usuario') or self.dono_nome} recusou o pedido."
                              + (f"\n{r['motivo']}" if r.get("motivo") else ""))
                    return
                self.sha = r.get("sha256", "")
                self.estado = "sincronizando"
                self.inicio_sinc = agora
                self.b_cancelar.setEnabled(False)
            elif dec > VALIDADE_PEDIDO + PRAZO_RESPOSTA:
                self._fim(False, "O pedido não foi respondido. Talvez o OneDrive ainda não tenha "
                                 "entregue o pedido no outro computador. Tente novamente em "
                                 "instantes.")
                return
        if self.estado == "sincronizando":
            dec = int(agora - self.inicio_sinc)
            if self.sincronizado_em is None and self.ctrl.banco_sincronizado(self.sha):
                self.sincronizado_em = agora
            if self.sincronizado_em is not None:
                falta = FOLGA_TRANSFERENCIA - int(agora - self.sincronizado_em)
                self.lbl.setText("<b>Pedido aceito.</b><br>Os dados publicados já chegaram a este "
                                 f"computador. Assumindo a edição em {max(0, falta)} s…")
                if falta <= 0:
                    self._fim(True, "")
                return
            self.lbl.setText("<b>Pedido aceito.</b><br>Aguardando o OneDrive entregar neste "
                             "computador a versão final dos dados publicada por quem editava "
                             f"(isso evita conflitos)… {dec} s<br><span style='color:#5B6573'>"
                             "A edição fica reservada para você por 3 minutos.</span>")
            if dec > ESPERA_SINCRONIZACAO:
                self._fim(False, "O OneDrive ainda não entregou os dados publicados neste "
                                 "computador. A edição continua reservada para você por alguns "
                                 "minutos: verifique a sincronização do OneDrive e clique em "
                                 "“Assumir edição”.")

    def _fim(self, ok: bool, msg: str):
        self.t.stop()
        self.mensagem_final = msg
        (self.accept if ok else self.reject)()

    def _cancelar(self):
        if self.pedido is not None and self.estado == "aguardando":
            self.ctrl.ger.cancelar_pedido(self.pedido.id)
        self.mensagem_final = ""
        self.t.stop()
        self.reject()

    def closeEvent(self, e):
        if self.t.isActive():
            self._cancelar()
        super().closeEvent(e)
