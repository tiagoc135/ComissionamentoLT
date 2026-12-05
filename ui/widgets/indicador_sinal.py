"""Indicador de qualidade da conexão com a internet (barras, como no celular)."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

ROTULOS = {0: "Sem internet", 1: "Sinal fraco", 2: "Sinal razoável", 3: "Sinal bom",
           4: "Sinal ótimo"}


class IndicadorSinal(QWidget):
    def __init__(self, cor: str = "#FFFFFF", parent=None):
        super().__init__(parent)
        self.cor = QColor(cor)
        self.barras = -1           # -1 = ainda verificando
        self.setFixedSize(30, 24)
        self.setToolTip("Verificando a conexão com a internet…")

    def sizeHint(self):
        return QSize(30, 24)

    def definir(self, resultado) -> None:
        self.barras = resultado.barras if resultado is not None else -1
        lat = getattr(resultado, "latencia_ms", None)
        partes = [ROTULOS.get(self.barras, "Verificando…")]
        if lat is not None and self.barras > 0:
            partes.append(f"tempo de resposta ≈ {lat:.0f} ms")
        if resultado is not None and resultado.internet and not resultado.pasta:
            partes.append("pasta compartilhada indisponível")
        self.setToolTip("Internet: " + " · ".join(partes))
        self.setAccessibleName(self.toolTip())
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cores = {0: "#EF5350", 1: "#FF8A65", 2: "#FFD54F", 3: "#9CCC65", 4: "#66BB6A"}
        ativa = QColor(cores.get(self.barras, self.cor.name()))
        apagada = QColor(self.cor)
        apagada.setAlpha(70)
        w, h = self.width(), self.height()
        larg, esp = 4.5, 2.5
        x0 = (w - (4 * larg + 3 * esp)) / 2
        for i in range(4):
            alt = h * (0.3 + 0.2 * i) - 2
            r = QRectF(x0 + i * (larg + esp), h - 3 - alt, larg, alt)
            p.setPen(Qt.NoPen)
            p.setBrush(ativa if i < self.barras else apagada)
            p.drawRoundedRect(r, 1.2, 1.2)
        if self.barras == 0:
            p.setPen(QPen(QColor("#EF5350"), 2.2))
            p.drawLine(int(w - 10), 3, int(w - 3), 10)
            p.drawLine(int(w - 3), 3, int(w - 10), 10)
        p.end()
