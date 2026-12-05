"""Cadastrar solução para uma pendência (texto + evidências de que foi sanada)."""
from __future__ import annotations

from datetime import date

from PySide6.QtWidgets import (QComboBox, QFormLayout, QGroupBox, QLabel, QPlainTextEdit,
                               QVBoxLayout)

from ...core import tipos_pendencia as tp
from ...core.enums import Classificacao, StatusPendencia
from ...core.regras import formatar_data
from ...data.repositories.pendencias import Solucao
from ...services.erros import ErroValidacao
from ..layout_util import DialogoRolavel
from ..mensagens import botao, erro
from ..widgets.anexos_widget import AnexosWidget
from ..widgets.campo_dinamico import DataOpcional
from .pendencia_form_dialog import combo_editavel
from ..edicao import requer_edicao


class SolucaoFormDialog(DialogoRolavel):
    def __init__(self, ctx, pendencia_id: int, solucao_id: int | None = None, parent=None):
        self.ctx = ctx
        self.p = ctx.pendencias.obter(pendencia_id)
        existente = next((s for s in ctx.pendencias.solucoes(pendencia_id)
                          if s.id == solucao_id), None) if solucao_id else None
        self.s = existente or Solucao(None, pendencia_id, data_solucao=date.today().isoformat())
        super().__init__(f"Solução para a pendência {self.p.codigo} — "
                         f"Torre {self.p.torre_identificacao}", 700, 760, parent)
        p, s = self.p, self.s

        info = QLabel(f"<b>{p.codigo} · {p.titulo}</b><br>"
                      f"{tp.rotulo(p.classificacao)} · identificada em "
                      f"{formatar_data(p.data_identificacao)} por {p.identificado_por or '—'} · "
                      f"prazo {formatar_data(p.data_prevista_resolucao)}")
        info.setWordWrap(True)
        self.corpo.addWidget(info)

        g = QGroupBox("Solução aplicada")
        f = QFormLayout(g)
        self.descricao = QPlainTextEdit(s.descricao)
        self.descricao.setPlaceholderText("O que foi feito para sanar a pendência…")
        self.descricao.setMinimumHeight(110)
        self.data = DataOpcional()
        self.data.definir(s.data_solucao)
        self.executado = combo_editavel(ctx.listas.sugestoes(
            "responsaveis", ctx.pendencias.sugestoes("responsavel")), s.executado_por)
        self.verificado = combo_editavel(ctx.listas.sugestoes(
            "identificadores", ctx.pendencias.sugestoes("identificado_por")), s.verificado_por)
        self.data_verif = DataOpcional()
        self.data_verif.definir(s.data_verificacao)
        self.novo_status = QComboBox()
        self.novo_status.addItem("Marcar a pendência como SANADA", StatusPendencia.SANADA.value)
        self.novo_status.addItem("Aguardando verificação",
                                 StatusPendencia.AGUARDANDO_VERIFICACAO.value)
        self.novo_status.addItem("Manter o status atual (" +
                                 StatusPendencia(p.status).label + ")", None)
        if s.id:
            self.novo_status.setCurrentIndex(2)
        f.addRow("Descrição da solução *", self.descricao)
        f.addRow("Data da solução *", self.data)
        f.addRow("Executado por", self.executado)
        f.addRow("Verificado por", self.verificado)
        f.addRow("Data da verificação", self.data_verif)
        f.addRow("Situação da pendência", self.novo_status)
        self.corpo.addWidget(g)

        g2 = QGroupBox("Evidências de que a pendência foi sanada")
        l2 = QVBoxLayout(g2)
        self.anexos = AnexosWidget(ctx, "SOLUCAO", s.id, editavel=True)
        self.anexos.setMinimumHeight(170)
        l2.addWidget(self.anexos)
        self.corpo.addWidget(g2)
        self.corpo.addStretch()

        b_cancelar = botao("Cancelar")
        b_cancelar.clicked.connect(self.reject)
        b_salvar = botao("Salvar solução", primario=True)
        b_salvar.setDefault(True)
        b_salvar.clicked.connect(self._salvar)
        requer_edicao(b_salvar)
        self.rodape.addStretch()
        self.rodape.addWidget(b_cancelar)
        self.rodape.addWidget(b_salvar)

    def _salvar(self):
        s = self.s
        s.descricao = self.descricao.toPlainText()
        s.data_solucao = self.data.valor()
        s.executado_por = self.executado.currentText().strip() or None
        s.verificado_por = self.verificado.currentText().strip() or None
        s.data_verificacao = self.data_verif.valor() or None
        try:
            self.ctx.pendencias.registrar_solucao(s, self.novo_status.currentData(),
                                                  self.anexos.novos_arquivos())
        except ErroValidacao as e:
            erro(self, str(e))
            return
        except OSError as e:
            erro(self, f"Não foi possível copiar um dos arquivos anexados:\n{e}")
            return
        self.accept()
