"""Utilitários de layout: tamanho limitado à tela, FlowLayout e diálogo rolável."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLayout, QScrollArea, QSizePolicy,
                               QVBoxLayout, QWidget)


def ajustar_a_tela(janela: QWidget, largura: int, altura: int, fracao: float = 0.92) -> None:
    """Define o tamanho desejado sem nunca passar da área útil da tela (e centraliza)."""
    tela = (janela.screen() if janela.screen() else QGuiApplication.primaryScreen())
    if tela is None:
        janela.resize(largura, altura)
        return
    area = tela.availableGeometry()
    w = min(largura, int(area.width() * fracao))
    h = min(altura, int(area.height() * fracao))
    janela.resize(w, h)
    janela.move(area.left() + (area.width() - w) // 2, area.top() + (area.height() - h) // 2)


class FlowLayout(QLayout):
    """Layout que quebra a linha quando falta espaço (os botões nunca somem)."""

    def __init__(self, parent=None, espaco_h: int = 8, espaco_v: int = 8):
        super().__init__(parent)
        self._itens = []
        self._h, self._v = espaco_h, espaco_v
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._itens.append(item)

    def addStretch(self):  # compatibilidade: em fluxo, um espaçador simples
        pass

    def count(self):
        return len(self._itens)

    def itemAt(self, i):
        return self._itens[i] if 0 <= i < len(self._itens) else None

    def takeAt(self, i):
        return self._itens.pop(i) if 0 <= i < len(self._itens) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, largura):
        return self._fazer(QRect(0, 0, largura, 0), apenas_medir=True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._fazer(rect, apenas_medir=False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._itens:
            s = s.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return s + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _fazer(self, rect, apenas_medir):
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, altura_linha = r.x(), r.y(), 0
        for it in self._itens:
            if it.widget() and it.widget().isHidden():
                continue
            hint = it.sizeHint()
            prox_x = x + hint.width() + self._h
            if prox_x - self._h > r.right() + 1 and altura_linha > 0:
                x = r.x()
                y += altura_linha + self._v
                prox_x = x + hint.width() + self._h
                altura_linha = 0
            if not apenas_medir:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x = prox_x
            altura_linha = max(altura_linha, hint.height())
        return y + altura_linha - rect.y() + m.bottom()


class LinhaFluxo(QWidget):
    """Widget contêiner com FlowLayout que informa a altura correta ao layout pai."""

    def __init__(self, parent=None, espaco: int = 8):
        super().__init__(parent)
        self.fluxo = FlowLayout(self, espaco, 6)
        sp = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)

    def add(self, *widgets):
        for w in widgets:
            self.fluxo.addWidget(w)


class DialogoRolavel(QDialog):
    """Diálogo com conteúdo rolável e rodapé fixo: os botões ficam sempre visíveis."""

    def __init__(self, titulo: str, largura: int = 640, altura: int = 640, parent=None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.setSizeGripEnabled(True)
        self.setMinimumSize(360, 260)
        self.conteudo = QWidget()
        self.conteudo.setObjectName("Pagina")
        self.corpo = QVBoxLayout(self.conteudo)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(self.conteudo)
        self.rodape = QHBoxLayout()
        lay = QVBoxLayout(self)
        lay.addWidget(scroll, 1)
        lay.addLayout(self.rodape)
        ajustar_a_tela(self, largura, altura)
