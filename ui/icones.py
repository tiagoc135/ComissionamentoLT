"""Renderização dos ícones SVG em QPixmap/QIcon (com cache)."""
from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ..resources import icones


@lru_cache(maxsize=512)
def pixmap(nome: str, cor: str, tamanho: int = 24, dpr: float = 2.0) -> QPixmap:
    px = QPixmap(int(tamanho * dpr), int(tamanho * dpr))
    px.fill(Qt.transparent)
    renderer = QSvgRenderer(QByteArray(icones.svg(nome, cor)))
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    renderer.render(p, QRectF(0, 0, px.width(), px.height()))
    p.end()
    px.setDevicePixelRatio(dpr)
    return px


def icon(nome: str, cor: str, tamanho: int = 24) -> QIcon:
    return QIcon(pixmap(nome, cor, tamanho))
