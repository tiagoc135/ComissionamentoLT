"""Cadastro de várias torres de uma vez (ex.: T-001 a T-220)."""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
                               QLineEdit, QSpinBox, QVBoxLayout)

from ...core.regras import gerar_identificacoes
from ...services.erros import ErroValidacao
from ..mensagens import erro, info
from ..edicao import requer_edicao


class TorreLoteDialog(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Cadastrar torres em lote")
        self.setMinimumWidth(460)

        self.prefixo = QLineEdit("T-")
        self.sufixo = QLineEdit()
        self.inicio = QSpinBox(); self.inicio.setRange(0, 99999); self.inicio.setValue(1)
        self.fim = QSpinBox(); self.fim.setRange(0, 99999); self.fim.setValue(200)
        self.digitos = QSpinBox(); self.digitos.setRange(0, 6); self.digitos.setValue(3)
        self.digitos.setToolTip("Quantidade mínima de dígitos (3 → 001, 002…)")

        campos = self.ctx.campos.listar()
        self.campo_comum = QComboBox()
        self.campo_comum.addItem("(nenhum)", None)
        for c in campos:
            self.campo_comum.addItem(c.rotulo, c.id)
        trecho = next((c for c in campos if c.chave == "trecho"), None)
        if trecho:
            self.campo_comum.setCurrentIndex(self.campo_comum.findData(trecho.id))
        self.valor_comum = QLineEdit()
        self.valor_comum.setPlaceholderText("opcional — ex.: Trecho 1")

        self.previa = QLabel()
        self.previa.setProperty("secundario", True)
        self.previa.setWordWrap(True)

        form = QFormLayout()
        form.addRow("Prefixo", self.prefixo)
        form.addRow("Número inicial", self.inicio)
        form.addRow("Número final", self.fim)
        form.addRow("Dígitos", self.digitos)
        form.addRow("Sufixo", self.sufixo)
        form.addRow("Preencher campo", self.campo_comum)
        form.addRow("com o valor", self.valor_comum)

        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botoes.button(QDialogButtonBox.Ok).setText("Cadastrar")
        botoes.button(QDialogButtonBox.Ok).setProperty("primario", True)
        botoes.button(QDialogButtonBox.Cancel).setText("Cancelar")
        botoes.accepted.connect(self._criar)
        requer_edicao(botoes.button(QDialogButtonBox.Ok))
        botoes.rejected.connect(self.reject)

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.previa)
        lay.addWidget(botoes)

        for w in (self.prefixo, self.sufixo):
            w.textChanged.connect(self._atualizar_previa)
        for w in (self.inicio, self.fim, self.digitos):
            w.valueChanged.connect(self._atualizar_previa)
        self._atualizar_previa()

    def _ids(self):
        return gerar_identificacoes(self.prefixo.text(), self.inicio.value(), self.fim.value(),
                                    self.digitos.value(), self.sufixo.text())

    def _atualizar_previa(self):
        ids = self._ids()
        exemplo = ", ".join(ids[:3]) + (" … " + ids[-1] if len(ids) > 3 else "")
        self.previa.setText(f"Serão geradas {len(ids)} torres: {exemplo}\n"
                            "Torres que já existirem serão ignoradas.")

    def _criar(self):
        comuns = {}
        if self.campo_comum.currentData() and self.valor_comum.text().strip():
            comuns[self.campo_comum.currentData()] = self.valor_comum.text().strip()
        try:
            criadas, ignoradas = self.ctx.torres.criar_em_lote(
                self.prefixo.text(), self.inicio.value(), self.fim.value(),
                self.digitos.value(), self.sufixo.text(), comuns)
        except ErroValidacao as e:
            erro(self, str(e))
            return
        msg = f"{len(criadas)} torre(s) cadastrada(s)."
        if ignoradas:
            msg += f"\n{len(ignoradas)} já existiam e foram ignoradas."
        info(self, msg)
        self.accept()
