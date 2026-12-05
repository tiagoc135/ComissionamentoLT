"""Prévia editável do texto + copiar / abrir no WhatsApp."""
from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QVBoxLayout)

from ...services.compartilhar import url_whatsapp
from ..icones import icon
from ..layout_util import ajustar_a_tela
from ..mensagens import botao, info


class WhatsAppDialog(QDialog):
    """gerar_texto(opcao_marcada: bool) -> str"""

    def __init__(self, titulo: str, gerar_texto, opcao: str | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.setSizeGripEnabled(True)
        ajustar_a_tela(self, 620, 680)
        self.gerar = gerar_texto
        explica = QLabel("Revise o texto (pode editar à vontade). Depois copie, ou abra o WhatsApp "
                         "já com a mensagem pronta — no aplicativo do computador ou no WhatsApp Web.")
        explica.setWordWrap(True)
        explica.setProperty("secundario", True)
        self.opcao = QCheckBox(opcao) if opcao else None
        self.texto = QPlainTextEdit()
        f = QFont("Segoe UI")
        f.setPointSizeF(10)
        self.texto.setFont(f)
        self.fone = QLineEdit()
        self.fone.setPlaceholderText("Opcional: número com DDD (ex.: 11 99999-0000). "
                                     "Vazio = escolher o contato no WhatsApp")
        self.contador = QLabel()
        self.contador.setProperty("secundario", True)
        b_copiar = botao("Copiar texto")
        b_copiar.clicked.connect(self._copiar)
        b_zap = botao("Abrir no WhatsApp", primario=True)
        b_zap.setIcon(icon("whatsapp", "#FFFFFF", 16))
        b_zap.clicked.connect(self._abrir)
        b_fechar = botao("Fechar")
        b_fechar.clicked.connect(self.reject)
        rod = QHBoxLayout()
        rod.addWidget(self.contador)
        rod.addStretch()
        rod.addWidget(b_fechar)
        rod.addWidget(b_copiar)
        rod.addWidget(b_zap)
        lay = QVBoxLayout(self)
        lay.addWidget(explica)
        if self.opcao:
            lay.addWidget(self.opcao)
            self.opcao.toggled.connect(self._gerar)
        lay.addWidget(self.texto, 1)
        lay.addWidget(self.fone)
        lay.addLayout(rod)
        self.texto.textChanged.connect(
            lambda: self.contador.setText(f"{len(self.texto.toPlainText())} caracteres"))
        self._gerar()

    def _gerar(self, *_):
        self.texto.setPlainText(self.gerar(self.opcao.isChecked() if self.opcao else False))

    def _copiar(self):
        QApplication.clipboard().setText(self.texto.toPlainText())
        info(self, "Texto copiado. Cole no WhatsApp (Ctrl+V).")

    def _abrir(self):
        QApplication.clipboard().setText(self.texto.toPlainText())
        QDesktopServices.openUrl(QUrl(url_whatsapp(self.texto.toPlainText(), self.fone.text())))
