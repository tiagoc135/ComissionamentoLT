"""Seletores de cor (cores prontas + HEX + seletor completo) e de ícone."""
from __future__ import annotations

import re

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QColorDialog, QComboBox, QGridLayout, QHBoxLayout, QLineEdit,
                               QMenu, QPushButton, QToolButton, QWidget, QWidgetAction)

from ...data.defaults import CORES_PRESET
from ...resources.icones import NOMES_ICONES, nomes
from ..icones import icon

_HEX = re.compile(r"^#?[0-9A-Fa-f]{6}$")


def _amostra(cor: str, tam: int = 16) -> QIcon:
    px = QPixmap(tam, tam)
    px.fill(QColor(cor))
    return QIcon(px)


class SeletorCor(QWidget):
    mudou = Signal(str)

    def __init__(self, cor: str = "#1F4E79", parent=None):
        super().__init__(parent)
        self._cor = cor.upper()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.botao = QToolButton()
        self.botao.setPopupMode(QToolButton.InstantPopup)
        self.botao.setIconSize(QSize(22, 16))
        self.botao.setToolTip("Escolher entre as cores prontas")
        self.hex = QLineEdit()
        self.hex.setMaxLength(7)
        self.hex.setFixedWidth(82)
        self.hex.setPlaceholderText("#RRGGBB")
        self.hex.setToolTip("Código HEX da cor")
        self.hex.editingFinished.connect(self._hex_digitado)
        lay.addWidget(self.botao)
        lay.addWidget(self.hex)
        lay.addStretch()
        self._montar_menu()
        self.definir(cor, emitir=False)

    def _montar_menu(self):
        menu = QMenu(self)
        grade = QWidget()
        g = QGridLayout(grade)
        g.setSpacing(3)
        g.setContentsMargins(6, 6, 6, 6)
        for i, c in enumerate(CORES_PRESET):
            b = QPushButton()
            b.setFixedSize(24, 24)
            b.setToolTip(c)
            b.setStyleSheet(f"QPushButton {{ background:{c}; border:1px solid rgba(0,0,0,.25);"
                            f"border-radius:4px; padding:0; }} QPushButton:hover {{ border:2px solid "
                            f"#000; }}")
            b.clicked.connect(lambda _=False, c=c, m=menu: (self.definir(c), m.close()))
            g.addWidget(b, i // 8, i % 8)
        mais = QPushButton("Mais cores…")
        mais.clicked.connect(lambda: (menu.close(), self._dialogo()))
        g.addWidget(mais, (len(CORES_PRESET) - 1) // 8 + 1, 0, 1, 8)
        acao = QWidgetAction(menu)
        acao.setDefaultWidget(grade)
        menu.addAction(acao)
        self.botao.setMenu(menu)

    def _dialogo(self):
        c = QColorDialog.getColor(QColor(self._cor), self, "Escolher cor")
        if c.isValid():
            self.definir(c.name())

    def _hex_digitado(self):
        t = self.hex.text().strip()
        if _HEX.match(t):
            self.definir(t if t.startswith("#") else "#" + t)
        else:
            self.hex.setText(self._cor)

    def definir(self, cor: str, emitir: bool = True):
        cor = (cor if cor.startswith("#") else "#" + cor).upper()
        mudou = cor != self._cor
        self._cor = cor
        self.botao.setIcon(_amostra(cor, 22))
        self.hex.setText(cor)
        if mudou and emitir:
            self.mudou.emit(cor)

    def cor(self) -> str:
        return self._cor


class SeletorIcone(QComboBox):
    def __init__(self, nome: str = "circulo_cheio", cor: str = "#555555", parent=None):
        super().__init__(parent)
        self.setIconSize(QSize(20, 20))
        self._cor = cor
        for n in nomes():
            self.addItem(NOMES_ICONES.get(n, n), n)
        self.recolorir(cor)
        i = self.findData(nome)
        self.setCurrentIndex(max(0, i))
        self.setMaxVisibleItems(14)

    def recolorir(self, cor: str):
        self._cor = cor
        for i in range(self.count()):
            self.setItemIcon(i, icon(self.itemData(i), cor, 20))

    def nome(self) -> str:
        return self.currentData()
