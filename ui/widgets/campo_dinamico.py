"""Cria o widget de edição adequado para cada tipo de campo dinâmico."""
from __future__ import annotations

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (QComboBox, QCompleter, QDateEdit, QLineEdit, QPlainTextEdit,
                               QWidget, QHBoxLayout, QToolButton)

from ...core.enums import TipoCampo

_DATA_VAZIA = QDate(1900, 1, 1)


class DataOpcional(QWidget):
    """Campo de data que também pode ficar vazio. Valor em ISO (AAAA-MM-DD) ou ''."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.edit = QDateEdit(self)
        self.edit.setCalendarPopup(True)
        self.edit.setDisplayFormat("dd/MM/yyyy")
        self.edit.setMinimumDate(_DATA_VAZIA)
        self.edit.setSpecialValueText("—")
        self.edit.setDate(_DATA_VAZIA)
        self.edit.calendarWidget().setGridVisible(True) if self.edit.calendarWidget() else None
        hoje = QToolButton(self)
        hoje.setText("Hoje")
        hoje.clicked.connect(lambda: self.edit.setDate(QDate.currentDate()))
        limpar = QToolButton(self)
        limpar.setText("✕")
        limpar.setToolTip("Limpar data")
        limpar.clicked.connect(lambda: self.edit.setDate(_DATA_VAZIA))
        lay.addWidget(self.edit, 1)
        lay.addWidget(hoje)
        lay.addWidget(limpar)

    def valor(self) -> str:
        d = self.edit.date()
        return "" if d == _DATA_VAZIA else d.toString("yyyy-MM-dd")

    def definir(self, iso: str | None):
        d = QDate.fromString(iso or "", "yyyy-MM-dd")
        self.edit.setDate(d if d.isValid() else _DATA_VAZIA)


class EditorCampo:
    """Wrapper uniforme: .widget, .valor(), .definir(v)."""

    def __init__(self, campo, sugestoes: list[str] | None = None, parent=None,
                 opcoes: list[str] | None = None, editavel: bool = True):
        self.campo = campo
        tipo = campo.tipo
        if opcoes is not None:                       # lista suspensa pré-definida
            w = QComboBox(parent)
            w.setEditable(editavel)
            w.addItem("")
            w.addItems(opcoes)
            if editavel:
                w.completer().setCaseSensitivity(Qt.CaseInsensitive)
                w.completer().setFilterMode(Qt.MatchContains)

            def _set(v, w=w):
                v = v or ""
                if v and w.findText(v, Qt.MatchFixedString) < 0:
                    w.addItem(v)
                i = w.findText(v, Qt.MatchFixedString)
                w.setCurrentIndex(max(0, i)) if i >= 0 or not w.isEditable() else w.setEditText(v)
            self._get, self._set = w.currentText, _set
        elif tipo == TipoCampo.TEXTO_LONGO.value:
            w = QPlainTextEdit(parent)
            w.setFixedHeight(64)
            self._get, self._set = w.toPlainText, w.setPlainText
        elif tipo == TipoCampo.DATA.value:
            w = DataOpcional(parent)
            self._get, self._set = w.valor, w.definir
        elif tipo in (TipoCampo.LISTA.value, TipoCampo.SIM_NAO.value):
            w = QComboBox(parent)
            opcoes = campo.opcoes if tipo == TipoCampo.LISTA.value else ["Sim", "Não"]
            w.addItem("")
            w.addItems(opcoes)

            def _set(v, w=w):
                v = v or ""
                if v and w.findText(v) < 0:
                    w.addItem(v)
                w.setCurrentText(v) if w.isEditable() else w.setCurrentIndex(max(0, w.findText(v)))
            self._get, self._set = w.currentText, _set
        else:
            w = QLineEdit(parent)
            if tipo == TipoCampo.NUMERO.value:
                w.setPlaceholderText("0,00")
            elif sugestoes:
                comp = QCompleter(sugestoes, w)
                comp.setCaseSensitivity(Qt.CaseInsensitive)
                comp.setFilterMode(Qt.MatchContains)
                w.setCompleter(comp)
            self._get, self._set = w.text, w.setText
        self.widget = w

    def valor(self) -> str:
        return (self._get() or "").strip()

    def definir(self, v: str | None) -> None:
        self._set(v or "")


class HoraOpcional(QWidget):
    """Horário opcional (HH:MM): caixa “Definir horário” + campo de hora."""

    def __init__(self, parent=None):
        from PySide6.QtCore import QTime
        from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QTimeEdit
        super().__init__(parent)
        self._QTime = QTime
        self.ativo = QCheckBox("Definir horário")
        self.hora = QTimeEdit(QTime(8, 0))
        self.hora.setDisplayFormat("HH:mm")
        self.hora.setEnabled(False)
        self.ativo.toggled.connect(self.hora.setEnabled)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.ativo)
        lay.addWidget(self.hora)
        lay.addStretch()

    def definir(self, valor: str | None):
        if valor:
            self.hora.setTime(self._QTime.fromString(valor[:5], "HH:mm"))
        self.ativo.setChecked(bool(valor))

    def valor(self) -> str | None:
        return self.hora.time().toString("HH:mm") if self.ativo.isChecked() else None
