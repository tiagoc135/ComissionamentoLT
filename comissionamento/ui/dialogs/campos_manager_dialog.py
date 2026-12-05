"""Gerenciar (acrescentar, editar, reordenar, ocultar, remover) os campos da torre."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from ...core.enums import TipoCampo
from ..layout_util import LinhaFluxo, ajustar_a_tela
from ..mensagens import botao, confirmar, info
from .campo_form_dialog import CampoFormDialog
from ..edicao import pode_editar

_COLUNAS = ["Campo", "Tipo", "Grupo", "Obrigatório", "No botão", "No PDF", "Situação"]


class CamposManagerDialog(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.alterado = False
        self.setWindowTitle("Gerenciar campos da torre")
        self.setSizeGripEnabled(True)
        self.setMinimumSize(420, 300)
        ajustar_a_tela(self, 900, 560)

        dica = QLabel("Todos os campos podem ser editados, reordenados, ocultados ou removidos — "
                      "inclusive os campos padrão. Ocultar preserva os dados já preenchidos.")
        dica.setWordWrap(True)
        dica.setProperty("secundario", True)

        self.tabela = QTableWidget(0, len(_COLUNAS))
        self.tabela.setHorizontalHeaderLabels(_COLUNAS)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        h = self.tabela.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for i in range(1, len(_COLUNAS)):
            h.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self.tabela.doubleClicked.connect(self._editar)
        self.tabela.itemSelectionChanged.connect(self._atualizar_botoes)

        self.b_novo = botao("+ Novo campo", primario=True)
        self.b_editar = botao("Editar")
        self.b_subir = botao("▲ Subir")
        self.b_descer = botao("▼ Descer")
        self.b_ativo = botao("Ocultar")
        self.b_excluir = botao("Excluir definitivamente", perigo=True)
        self.b_fechar = botao("Fechar")
        self.b_novo.clicked.connect(self._novo)
        self.b_editar.clicked.connect(self._editar)
        self.b_subir.clicked.connect(lambda: self._mover(-1))
        self.b_descer.clicked.connect(lambda: self._mover(+1))
        self.b_ativo.clicked.connect(self._alternar_ativo)
        self.b_excluir.clicked.connect(self._excluir)
        self.b_fechar.clicked.connect(self.accept)

        barra = LinhaFluxo()
        barra.add(self.b_novo, self.b_editar, self.b_subir, self.b_descer, self.b_ativo,
                  self.b_excluir)

        lay = QVBoxLayout(self)
        lay.addWidget(dica)
        lay.addWidget(barra)
        lay.addWidget(self.tabela, 1)
        rodape = QHBoxLayout()
        rodape.addStretch()
        rodape.addWidget(self.b_fechar)
        lay.addLayout(rodape)
        self._carregar()

    # ------------------------------------------------------------------
    def _carregar(self, selecionar_id: int | None = None):
        self.campos = self.ctx.campos.listar(somente_ativos=False)
        self.tabela.setRowCount(len(self.campos))
        linha_sel = 0
        for i, c in enumerate(self.campos):
            valores = [c.rotulo + ("  (padrão)" if c.padrao_sistema else ""),
                       TipoCampo(c.tipo).label, c.grupo,
                       "Sim" if c.obrigatorio else "", "Sim" if c.exibir_no_card else "",
                       "Sim" if c.exibir_no_pdf else "", "Ativo" if c.ativo else "Oculto"]
            for j, v in enumerate(valores):
                item = QTableWidgetItem(v)
                if not c.ativo:
                    item.setForeground(QColor("#9AA0A6"))
                if j >= 3:
                    item.setTextAlignment(Qt.AlignCenter)
                self.tabela.setItem(i, j, item)
            if c.id == selecionar_id:
                linha_sel = i
        if self.campos:
            self.tabela.selectRow(linha_sel)
        self._atualizar_botoes()

    def _atual(self):
        linhas = self.tabela.selectionModel().selectedRows()
        return self.campos[linhas[0].row()] if linhas else None

    def _atualizar_botoes(self):
        c = self._atual()
        pode = pode_editar(avisar=False)
        self.b_novo.setEnabled(pode)
        for b in (self.b_editar, self.b_subir, self.b_descer, self.b_ativo, self.b_excluir):
            b.setEnabled(c is not None and pode)
        if c:
            self.b_ativo.setText("Ocultar" if c.ativo else "Reativar")

    def _novo(self):
        dlg = CampoFormDialog(self.ctx, parent=self)
        if dlg.exec():
            self.alterado = True
            self._carregar(dlg.resultado.id)

    def _editar(self, *_):
        c = self._atual()
        if not c:
            return
        dlg = CampoFormDialog(self.ctx, c, parent=self)
        if dlg.exec():
            self.alterado = True
        self._carregar(c.id)

    def _mover(self, delta):
        c = self._atual()
        if c:
            self.ctx.campos.mover(c.id, delta)
            self.alterado = True
            self._carregar(c.id)

    def _alternar_ativo(self):
        c = self._atual()
        if c:
            self.ctx.campos.definir_ativo(c.id, not c.ativo)
            self.alterado = True
            self._carregar(c.id)

    def _excluir(self):
        c = self._atual()
        if not c:
            return
        n = self.ctx.campos.quantidade_de_valores(c.id)
        texto = f"Excluir definitivamente o campo “{c.rotulo}”?"
        if n:
            texto += (f"\n\n{n} torre(s) têm esse campo preenchido e esses valores serão "
                      "apagados. Se quiser apenas esconder o campo, use “Ocultar”.")
        if confirmar(self, texto, "Excluir campo", perigoso=True):
            self.ctx.campos.excluir_definitivo(c.id)
            self.alterado = True
            self._carregar()
            info(self, "Campo excluído.")
