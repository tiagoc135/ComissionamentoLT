"""Criar / editar a definição de um campo da torre."""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                               QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout)

from ...core.enums import TipoCampo
from ...data.repositories.campos import Campo
from ...services.erros import ErroValidacao
from ..mensagens import erro
from ..edicao import requer_edicao


class CampoFormDialog(QDialog):
    def __init__(self, ctx, campo: Campo | None = None, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.campo = campo
        self.resultado: Campo | None = None
        self.setWindowTitle("Editar campo" if campo else "Novo campo personalizado")
        self.setMinimumWidth(360)
        self.setSizeGripEnabled(True)

        self.rotulo = QLineEdit()
        self.tipo = QComboBox()
        for valor, rotulo in TipoCampo.choices():
            self.tipo.addItem(rotulo, valor)
        self.grupo = QComboBox()
        self.grupo.setEditable(True)
        self.grupo.addItems(ctx.campos.grupos() or ["Geral"])
        self.opcoes = QPlainTextEdit()
        self.opcoes.setPlaceholderText("Uma opção por linha")
        self.opcoes.setFixedHeight(90)
        self.lbl_opcoes = QLabel("Opções da lista")
        self.obrigatorio = QCheckBox("Preenchimento obrigatório")
        self.no_card = QCheckBox("Mostrar no botão da torre (tela principal)")
        self.no_pdf = QCheckBox("Mostrar no relatório PDF")
        self.no_pdf.setChecked(True)

        form = QFormLayout()
        form.addRow("Nome do campo", self.rotulo)
        form.addRow("Tipo", self.tipo)
        form.addRow("Grupo", self.grupo)
        form.addRow(self.lbl_opcoes, self.opcoes)
        form.addRow("", self.obrigatorio)
        form.addRow("", self.no_card)
        form.addRow("", self.no_pdf)

        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        botoes.button(QDialogButtonBox.Save).setText("Salvar")
        botoes.button(QDialogButtonBox.Save).setProperty("primario", True)
        botoes.button(QDialogButtonBox.Cancel).setText("Cancelar")
        botoes.accepted.connect(self._salvar)
        requer_edicao(botoes.button(QDialogButtonBox.Save))
        botoes.rejected.connect(self.reject)

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        if campo and campo.padrao_sistema:
            aviso = QLabel("Campo padrão do sistema: pode ser renomeado, ocultado ou removido.")
            aviso.setProperty("secundario", True)
            aviso.setWordWrap(True)
            lay.addWidget(aviso)
        lay.addWidget(botoes)

        self.tipo.currentIndexChanged.connect(self._tipo_mudou)
        if campo:
            self.rotulo.setText(campo.rotulo)
            self.tipo.setCurrentIndex(self.tipo.findData(campo.tipo))
            self.grupo.setCurrentText(campo.grupo)
            self.opcoes.setPlainText("\n".join(campo.opcoes))
            self.obrigatorio.setChecked(campo.obrigatorio)
            self.no_card.setChecked(campo.exibir_no_card)
            self.no_pdf.setChecked(campo.exibir_no_pdf)
        self._tipo_mudou()

    def _tipo_mudou(self):
        lista = self.tipo.currentData() == TipoCampo.LISTA.value
        self.opcoes.setVisible(lista)
        self.lbl_opcoes.setVisible(lista)

    def _salvar(self):
        c = self.campo or Campo(id=None, chave="", rotulo="")
        c.rotulo = self.rotulo.text()
        c.tipo = self.tipo.currentData()
        c.grupo = self.grupo.currentText()
        c.opcoes = self.opcoes.toPlainText().splitlines()
        c.obrigatorio = self.obrigatorio.isChecked()
        c.exibir_no_card = self.no_card.isChecked()
        c.exibir_no_pdf = self.no_pdf.isChecked()
        try:
            if c.id:
                self.ctx.campos.atualizar(c)
            else:
                c = self.ctx.campos.criar(c)
        except ErroValidacao as e:
            erro(self, str(e))
            return
        self.resultado = c
        self.accept()
