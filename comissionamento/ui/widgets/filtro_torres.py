"""Filtro reutilizável por trecho e sigla da torre (pendências, programação…)."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QComboBox

from ...core.regras import chave_ordenacao_natural

SEM = "(sem valor)"


class FiltroTrechoSigla(QObject):
    mudou = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.trecho = QComboBox()
        self.trecho.setMinimumWidth(130)
        self.trecho.setToolTip("Filtrar por trecho")
        self.sigla = QComboBox()
        self.sigla.setMinimumWidth(110)
        self.sigla.setToolTip("Filtrar por sigla da torre")
        self.info: dict[int, tuple[str, str]] = {}
        for c in (self.trecho, self.sigla):
            c.currentIndexChanged.connect(lambda *_: self.mudou.emit())

    def widgets(self):
        return self.trecho, self.sigla

    def atualizar(self, ctx) -> None:
        campo = next((c for c in ctx.campos.listar() if c.chave == "trecho"), None)
        self.info = {t.id: ((t.valores.get(campo.id, "") if campo else "") or "", t.sigla or "")
                     for t in ctx.torres.listar_resumo()}
        for combo, i, rot in ((self.trecho, 0, "Todos os trechos"), (self.sigla, 1, "Todas as siglas")):
            atual = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(rot, None)
            valores = sorted({v[i] for v in self.info.values() if v[i]}, key=chave_ordenacao_natural)
            for v in valores:
                combo.addItem(v, v)
            if any(not v[i] for v in self.info.values()):
                combo.addItem(SEM, SEM)
            combo.setCurrentIndex(max(0, combo.findData(atual)))
            combo.blockSignals(False)

    def ativo(self) -> bool:
        return self.trecho.currentData() is not None or self.sigla.currentData() is not None

    def aceita(self, torre_id: int) -> bool:
        trecho, sigla = self.info.get(torre_id, ("", ""))
        for combo, valor in ((self.trecho, trecho), (self.sigla, sigla)):
            f = combo.currentData()
            if f is None:
                continue
            if (f == SEM and valor) or (f != SEM and valor != f):
                return False
        return True
