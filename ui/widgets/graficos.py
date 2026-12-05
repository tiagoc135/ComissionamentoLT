"""Gráficos simples desenhados com QPainter (sem dependência extra no .exe)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget


def _fonte(widget, fator=1.0, negrito=False) -> QFont:
    f = QFont(widget.font())
    f.setPointSizeF(max(6.5, f.pointSizeF() * fator))
    f.setBold(negrito)
    return f


class _Base(QWidget):
    def __init__(self, tema: dict, parent=None):
        super().__init__(parent)
        self.tema = tema
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def cor(self, chave, padrao="#333333"):
        from ..theme.qss_builder import tema_efetivo
        return QColor(tema_efetivo({chave: self.tema.get(chave, padrao)})[chave])

    def _vazio(self, p: QPainter, texto="Sem dados para exibir"):
        p.setPen(self.cor("texto_secundario"))
        p.drawText(self.rect(), Qt.AlignCenter, texto)


class GraficoBarrasH(_Base):
    """Barras horizontais empilhadas: [(rótulo, [v1, v2…])] com séries [(nome, cor)]."""

    def __init__(self, tema, series: list[tuple[str, str]], parent=None):
        super().__init__(tema, parent)
        self.series = series
        self.dados: list[tuple[str, list[float]]] = []
        self.setMinimumHeight(140)

    def definir(self, dados):
        self.dados = dados
        self.setMinimumHeight(max(140, 34 + 26 * len(dados)))
        self.update()

    def sizeHint(self):
        return QSize(380, max(160, 40 + 26 * len(self.dados)))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.dados or not any(sum(v) for _, v in self.dados):
            self._vazio(p)
            return
        fm = QFontMetrics(_fonte(self, 0.9))
        p.setFont(_fonte(self, 0.9))
        larg_rot = min(int(self.width() * 0.38), max(fm.horizontalAdvance(r) for r, _ in self.dados) + 10)
        total_max = max(sum(v) for _, v in self.dados) or 1
        x0, larg = larg_rot + 6, self.width() - larg_rot - 50
        y = 6
        for rot, vals in self.dados:
            p.setPen(self.cor("texto"))
            p.drawText(QRectF(0, y, larg_rot, 20), Qt.AlignRight | Qt.AlignVCenter,
                       fm.elidedText(rot, Qt.ElideRight, larg_rot))
            x = x0
            for (nome, cor), v in zip(self.series, vals):
                w = larg * v / total_max
                if w > 0:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(cor))
                    p.drawRoundedRect(QRectF(x, y + 3, max(w, 2), 14), 3, 3)
                    x += w
            p.setPen(self.cor("texto_secundario"))
            p.drawText(QRectF(x + 5, y, 45, 20), Qt.AlignLeft | Qt.AlignVCenter,
                       str(int(sum(vals))))
            y += 26
        # legenda
        if len(self.series) > 1:
            lx = x0
            for nome, cor in self.series:
                p.setBrush(QColor(cor))
                p.setPen(Qt.NoPen)
                p.drawRoundedRect(QRectF(lx, y + 6, 10, 10), 2, 2)
                p.setPen(self.cor("texto_secundario"))
                p.drawText(QPointF(lx + 14, y + 15), nome)
                lx += fm.horizontalAdvance(nome) + 30


class GraficoRosca(_Base):
    """Rosca com legenda: [(rótulo, valor, cor)]."""

    def __init__(self, tema, parent=None):
        super().__init__(tema, parent)
        self.dados = []
        self.centro = ""
        self.setMinimumHeight(170)

    def definir(self, dados, centro: str = ""):
        self.dados, self.centro = dados, centro
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        total = sum(v for _, v, _ in self.dados)
        if not total:
            self._vazio(p)
            return
        d = min(self.height() - 12, self.width() * 0.45)
        r = QRectF(8, (self.height() - d) / 2, d, d)
        ang = 90 * 16
        for _, v, cor in self.dados:
            span = -int(round(360 * 16 * v / total))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(cor))
            p.drawPie(r, ang, span)
            ang += span
        furo = r.adjusted(d * 0.22, d * 0.22, -d * 0.22, -d * 0.22)
        p.setBrush(self.cor("superficie", "#FFFFFF"))
        p.drawEllipse(furo)
        p.setPen(self.cor("texto"))
        p.setFont(_fonte(self, 1.35, True))
        p.drawText(furo, Qt.AlignCenter, self.centro or str(total))
        # legenda
        p.setFont(_fonte(self, 0.9))
        fm = QFontMetrics(p.font())
        x, y = r.right() + 16, max(8, (self.height() - 22 * len(self.dados)) / 2)
        for rot, v, cor in self.dados:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(cor))
            p.drawRoundedRect(QRectF(x, y + 4, 11, 11), 2, 2)
            p.setPen(self.cor("texto"))
            pct = 100 * v / total
            texto = f"{rot}: {v} ({pct:.0f}%)"
            p.drawText(QPointF(x + 17, y + 14),
                       fm.elidedText(texto, Qt.ElideRight, int(self.width() - x - 20)))
            y += 22


class GraficoColunasSemanais(_Base):
    """Colunas lado a lado por semana (identificadas × sanadas) + linha do saldo de abertas."""

    def __init__(self, tema, parent=None):
        super().__init__(tema, parent)
        self.dados = []   # [(date, ident, sanadas, saldo)]
        self.setMinimumHeight(200)

    def definir(self, dados):
        self.dados = dados
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.dados or not any(a or b or c for _, a, b, c in self.dados):
            self._vazio(p)
            return
        p.setFont(_fonte(self, 0.85))
        fm = QFontMetrics(p.font())
        esq, dir_, topo, base = 34, 12, 26, 26
        w, h = self.width() - esq - dir_, self.height() - topo - base
        vmax = max(max(a, b, c) for _, a, b, c in self.dados) or 1
        vmax = int(math.ceil(vmax / 5.0) * 5) or 5
        # grade
        p.setPen(QPen(self.cor("borda", "#DDDDDD"), 1))
        for i in range(6):
            yy = topo + h - h * i / 5
            p.drawLine(QPointF(esq, yy), QPointF(esq + w, yy))
            p.setPen(self.cor("texto_secundario"))
            p.drawText(QRectF(0, yy - 8, esq - 4, 16), Qt.AlignRight | Qt.AlignVCenter,
                       str(int(vmax * i / 5)))
            p.setPen(QPen(self.cor("borda", "#DDDDDD"), 1))
        n = len(self.dados)
        passo = w / n
        larg_col = max(3, passo * 0.32)
        cor_i, cor_s, cor_l = QColor("#EF6C00"), QColor("#2E7D32"), self.cor("primaria")
        pontos = []
        for i, (sem, ident, san, saldo) in enumerate(self.dados):
            cx = esq + passo * i + passo / 2
            for v, cor, dx in ((ident, cor_i, -larg_col), (san, cor_s, 0)):
                hh = h * v / vmax
                p.setPen(Qt.NoPen)
                p.setBrush(cor)
                p.drawRoundedRect(QRectF(cx + dx, topo + h - hh, larg_col - 1, hh), 2, 2)
            pontos.append(QPointF(cx, topo + h - h * min(saldo, vmax) / vmax))
            if n <= 16 or i % 2 == 0:
                p.setPen(self.cor("texto_secundario"))
                p.drawText(QRectF(cx - passo, topo + h + 4, passo * 2, 16), Qt.AlignCenter,
                           sem.strftime("%d/%m"))
        caminho = QPainterPath(pontos[0])
        for pt in pontos[1:]:
            caminho.lineTo(pt)
        p.setPen(QPen(cor_l, 2.2))
        p.setBrush(Qt.NoBrush)
        p.drawPath(caminho)
        for pt in pontos:
            p.setBrush(cor_l)
            p.drawEllipse(pt, 3, 3)
        # legenda
        x = esq
        for nome, cor in (("Identificadas na semana", cor_i), ("Sanadas na semana", cor_s),
                          ("Abertas acumuladas (linha)", cor_l)):
            p.setPen(Qt.NoPen)
            p.setBrush(cor)
            p.drawRoundedRect(QRectF(x, 6, 10, 10), 2, 2)
            p.setPen(self.cor("texto_secundario"))
            p.drawText(QPointF(x + 14, 15), nome)
            x += fm.horizontalAdvance(nome) + 30


class BarraProgressoFase(_Base):
    """Barra segmentada: executadas | programadas | atrasadas | sem programação."""

    def __init__(self, tema, parent=None):
        super().__init__(tema, parent)
        self.segmentos = []
        self.setMinimumHeight(54)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def definir(self, segmentos):   # [(rótulo, valor, cor)]
        self.segmentos = segmentos
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        total = sum(v for _, v, _ in self.segmentos) or 1
        r = QRectF(0, 4, self.width(), 18)
        caminho = QPainterPath()
        caminho.addRoundedRect(r, 9, 9)
        p.setClipPath(caminho)
        x = 0.0
        for _, v, cor in self.segmentos:
            w = self.width() * v / total
            p.fillRect(QRectF(x, r.top(), w, r.height()), QColor(cor))
            x += w
        p.setClipping(False)
        p.setFont(_fonte(self, 0.85))
        fm = QFontMetrics(p.font())
        x = 0
        for rot, v, cor in self.segmentos:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(cor))
            p.drawRoundedRect(QRectF(x, 32, 10, 10), 2, 2)
            p.setPen(self.cor("texto_secundario"))
            t = f"{rot}: {v}"
            p.drawText(QPointF(x + 14, 41), t)
            x += fm.horizontalAdvance(t) + 28


class CartaoKPI(QFrame):
    """Cartão de indicador; clicável quando tem destino."""
    clicado = Signal()

    def __init__(self, titulo: str, cor: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("Cartao")
        self.setMinimumWidth(150)
        self.valor = QLabel("—")
        self.valor.setStyleSheet(f"font-size: 20pt; font-weight: 700;"
                                 + (f"color:{cor};" if cor else ""))
        self.titulo = QLabel(titulo)
        self.titulo.setWordWrap(True)
        self.titulo.setStyleSheet("font-weight: 600;")
        self.detalhe = QLabel("")
        self.detalhe.setWordWrap(True)
        self.detalhe.setProperty("secundario", True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)
        lay.addWidget(self.titulo)
        lay.addWidget(self.valor)
        lay.addWidget(self.detalhe)
        if cor:
            self.setStyleSheet(f"QFrame#Cartao {{ border-top: 4px solid {cor}; }}")

    def definir(self, valor: str, detalhe: str = ""):
        self.valor.setText(valor)
        self.detalhe.setText(detalhe)

    def tornar_clicavel(self, dica: str):
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(dica)
        self._clicavel = True

    def mouseReleaseEvent(self, e):
        if getattr(self, "_clicavel", False) and e.button() == Qt.LeftButton:
            self.clicado.emit()
        super().mouseReleaseEvent(e)
