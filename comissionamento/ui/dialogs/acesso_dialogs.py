"""Diálogos de acesso: nome de usuário, verificação de conexão e espera da trava."""
from __future__ import annotations

import threading

from PySide6.QtCore import QEventLoop, Qt, QTimer
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QProgressBar, QVBoxLayout)

from ...services.sessao import nome_maquina, usuario_windows
from ..mensagens import botao, erro


class UsuarioDialog(QDialog):
    """Identificação obrigatória do usuário neste computador."""

    def __init__(self, nome_atual: str = "", obrigatorio: bool = True, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Identificação do usuário")
        self.setMinimumWidth(460)
        self.nome: str | None = None
        titulo = QLabel("Como você quer ser identificado?" if obrigatorio else "Alterar nome")
        titulo.setObjectName("Titulo")
        txt = QLabel("Esse nome aparece para os outros usuários (quem está online e quem está "
                     "editando) e fica registrado no histórico de alterações.<br><br>"
                     f"Computador: <b>{nome_maquina()}</b> · usuário do Windows: "
                     f"<b>{usuario_windows() or '—'}</b>")
        txt.setWordWrap(True)
        self.campo = QLineEdit(nome_atual)
        self.campo.setPlaceholderText("Ex.: Ana Souza – Fiscalização")
        self.campo.setMaxLength(60)
        ok = botao("Salvar e continuar" if obrigatorio else "Salvar", primario=True)
        ok.setDefault(True)
        ok.clicked.connect(self._ok)
        cancelar = botao("Sair" if obrigatorio else "Cancelar")
        cancelar.clicked.connect(self.reject)
        rod = QHBoxLayout()
        rod.addStretch()
        rod.addWidget(cancelar)
        rod.addWidget(ok)
        lay = QVBoxLayout(self)
        lay.addWidget(titulo)
        lay.addWidget(txt)
        lay.addWidget(self.campo)
        lay.addLayout(rod)

    def _ok(self):
        n = " ".join(self.campo.text().split())
        if len(n) < 2:
            erro(self, "Informe um nome com pelo menos 2 letras.")
            return
        self.nome = n
        self.accept()


def executar_com_espera(titulo: str, texto: str, funcao, parent=None):
    """Roda `funcao` numa thread mostrando uma janela de espera (a interface não congela)."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(titulo)
    dlg.setWindowFlag(Qt.WindowCloseButtonHint, False)
    dlg.setMinimumWidth(420)
    lay = QVBoxLayout(dlg)
    lbl = QLabel(texto)
    lbl.setWordWrap(True)
    barra = QProgressBar()
    barra.setRange(0, 0)
    lay.addWidget(lbl)
    lay.addWidget(barra)
    resultado, falha = {}, {}

    def alvo():
        try:
            resultado["v"] = funcao()
        except Exception as e:  # noqa: BLE001
            falha["e"] = e

    t = threading.Thread(target=alvo, daemon=True)
    t.start()
    timer = QTimer(dlg)
    timer.timeout.connect(lambda: dlg.accept() if not t.is_alive() else None)
    timer.start(100)
    QTimer.singleShot(250, lambda: dlg.show() if t.is_alive() else None)  # evita piscar
    loop = QEventLoop()
    dlg.finished.connect(loop.quit)
    if t.is_alive():
        loop.exec()
    timer.stop()
    dlg.deleteLater()
    if "e" in falha:
        raise falha["e"]
    return resultado.get("v")


def esperar_sem_travar(segundos: float) -> None:
    """Espera mantendo a interface responsiva (usado nos 3 s de revalidação da trava)."""
    loop = QEventLoop()
    QTimer.singleShot(int(segundos * 1000), loop.quit)
    loop.exec()


class ConexaoBloqueadaDialog(QDialog):
    """Mostrado quando não há internet ou a pasta compartilhada está inacessível."""
    TENTAR, OUTRA_PASTA, SAIR = 1, 2, 3

    def __init__(self, resultado, pasta: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Conexão necessária")
        self.setMinimumWidth(520)
        self.escolha = self.SAIR
        titulo = QLabel(resultado.titulo)
        titulo.setObjectName("Titulo")
        titulo.setStyleSheet("color:#C62828;")
        txt = QLabel(resultado.motivo.replace("\n", "<br>"))
        txt.setWordWrap(True)
        rod_txt = QLabel(f"Pasta configurada: <b>{pasta}</b><br>O programa só abre com internet "
                         "ativa e acesso à pasta compartilhada — isso evita que alterações "
                         "feitas sem sincronização sobrescrevam o trabalho de outros usuários.")
        rod_txt.setWordWrap(True)
        rod_txt.setProperty("secundario", True)
        b_tentar = botao("Tentar novamente", primario=True)
        b_tentar.setDefault(True)
        b_tentar.clicked.connect(lambda: self._fim(self.TENTAR))
        b_pasta = botao("Outra pasta ou uso individual…")
        b_pasta.clicked.connect(lambda: self._fim(self.OUTRA_PASTA))
        b_sair = botao("Sair")
        b_sair.clicked.connect(lambda: self._fim(self.SAIR))
        rod = QHBoxLayout()
        rod.addWidget(b_pasta)
        rod.addStretch()
        rod.addWidget(b_sair)
        rod.addWidget(b_tentar)
        lay = QVBoxLayout(self)
        lay.addWidget(titulo)
        lay.addWidget(txt)
        lay.addSpacing(6)
        lay.addWidget(rod_txt)
        lay.addSpacing(6)
        lay.addLayout(rod)

    def _fim(self, escolha):
        self.escolha = escolha
        self.accept()


def processar_eventos():
    QApplication.processEvents()
