"""Cadastro / edição de pendência com evidências."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QCompleter, QFormLayout, QGroupBox,
                               QHBoxLayout, QLineEdit, QPlainTextEdit, QRadioButton, QVBoxLayout)

from ...core import tipos_pendencia as tp
from ...core.enums import Classificacao, StatusPendencia
from ...data.repositories.pendencias import Pendencia
from ...services.erros import ErroValidacao
from ..layout_util import DialogoRolavel
from ..mensagens import botao, erro
from ..widgets.anexos_widget import AnexosWidget
from ..widgets.campo_dinamico import DataOpcional
from ..edicao import requer_edicao


def combo_editavel(opcoes: list[str], valor: str | None = "") -> QComboBox:
    c = QComboBox()
    c.setEditable(True)
    c.addItem("")
    vistos = set()
    for o in opcoes:
        if o and o.lower() not in vistos:
            c.addItem(o)
            vistos.add(o.lower())
    c.setCurrentText(valor or "")
    comp = c.completer()
    comp.setCaseSensitivity(Qt.CaseInsensitive)
    comp.setFilterMode(Qt.MatchContains)
    comp.setCompletionMode(QCompleter.PopupCompletion)
    return c


class PendenciaFormDialog(DialogoRolavel):
    def __init__(self, ctx, torre_id: int, pendencia_id: int | None = None, parent=None):
        self.ctx = ctx
        torre = ctx.torres.obter(torre_id)
        self.p = (ctx.pendencias.obter(pendencia_id) if pendencia_id
                  else Pendencia(None, torre_id, data_identificacao=date.today().isoformat()))
        titulo = (f"Editar pendência {self.p.codigo} — Torre {torre.identificacao}" if pendencia_id
                  else f"Cadastrar pendência — Torre {torre.identificacao}")
        super().__init__(titulo, 720, 820, parent)
        p = self.p

        # ---- identificação
        g1 = QGroupBox("Pendência")
        f1 = QFormLayout(g1)
        self.titulo = QLineEdit(p.titulo)
        self.titulo.setPlaceholderText("Resumo curto (ex.: Parafuso faltante na perna B)")
        from ..icones import icon
        from ..layout_util import LinhaFluxo
        sinal = ctx.config.obter("sinalizacao")
        grupo = QButtonGroup(self)
        self.r_tipos: dict[str, QRadioButton] = {}
        linha_cls = LinhaFluxo()
        tipos = tp.listar()
        if p.classificacao not in tp.ids():          # tipo excluído: mantém para não perder
            tipos.append(tp.obter(p.classificacao))
        for t in tipos:
            r = QRadioButton(t.nome)
            si = sinal.get(t.id, {})
            r.setIcon(icon(si.get("icone", "circulo_cheio"), si.get("cor", "#999999"), 16))
            r.setToolTip(f"{tp.EFEITOS[t.efeito]}" + (f"\n{t.descricao}" if t.descricao else ""))
            grupo.addButton(r)
            self.r_tipos[t.id] = r
            linha_cls.add(r)
        self.r_tipos.get(p.classificacao, self.r_tipos["NAO_IMPEDITIVA"]).setChecked(True)
        L = ctx.listas
        self.categoria = combo_editavel(L.sugestoes("categorias", ctx.pendencias.sugestoes("categoria")),
                                        p.categoria)
        locais = ctx.tipos_torre.locais_da_torre(torre_id) + L.sugestoes(
            "locais", ctx.pendencias.sugestoes("local"))
        self.local = combo_editavel(locais, p.local)
        self.gravidade = combo_editavel(L.sugestoes("gravidades", ctx.pendencias.sugestoes("gravidade")),
                                        p.gravidade)
        self.descricao = QPlainTextEdit(p.descricao or "")
        self.descricao.setPlaceholderText("Descrição detalhada, referência de projeto, norma…")
        self.descricao.setMinimumHeight(90)
        f1.addRow("Título *", self.titulo)
        f1.addRow("Tipo de pendência *", linha_cls)
        f1.addRow("Gravidade", self.gravidade)
        f1.addRow("Categoria", self.categoria)
        f1.addRow("Local na torre", self.local)
        f1.addRow("Descrição", self.descricao)

        # ---- responsáveis e prazos
        g2 = QGroupBox("Identificação, prazo e status")
        f2 = QFormLayout(g2)
        self.data_id = DataOpcional()
        self.data_id.definir(p.data_identificacao)
        self.ident_por = combo_editavel(L.sugestoes("identificadores",
                                                    ctx.pendencias.sugestoes("identificado_por")),
                                        p.identificado_por)
        self.responsavel = combo_editavel(L.sugestoes("responsaveis",
                                                      ctx.pendencias.sugestoes("responsavel")),
                                          p.responsavel)
        self.prazo = DataOpcional()
        self.prazo.definir(p.data_prevista_resolucao)
        self.status = QComboBox()
        for v, r in StatusPendencia.choices():
            self.status.addItem(r, v)
        self.status.setCurrentIndex(self.status.findData(p.status))
        self.data_res = DataOpcional()
        self.data_res.definir(p.data_resolucao)
        self.status.currentIndexChanged.connect(self._status_mudou)
        f2.addRow("Data de identificação *", self.data_id)
        f2.addRow("Identificado por *", self.ident_por)
        f2.addRow("Responsável pela resolução", self.responsavel)
        f2.addRow("Data proposta para resolução", self.prazo)
        f2.addRow("Status", self.status)
        f2.addRow("Data de resolução", self.data_res)

        # ---- evidências
        g3 = QGroupBox("Evidências da pendência")
        l3 = QVBoxLayout(g3)
        self.anexos = AnexosWidget(ctx, "PENDENCIA", p.id, editavel=True)
        self.anexos.setMinimumHeight(170)
        l3.addWidget(self.anexos)

        for g in (g1, g2, g3):
            self.corpo.addWidget(g)
        self.corpo.addStretch()

        b_cancelar = botao("Cancelar")
        b_cancelar.clicked.connect(self.reject)
        b_salvar = botao("Salvar pendência", primario=True)
        b_salvar.setDefault(True)
        b_salvar.clicked.connect(self._salvar)
        requer_edicao(b_salvar)
        self.rodape.addStretch()
        self.rodape.addWidget(b_cancelar)
        self.rodape.addWidget(b_salvar)
        self._status_mudou()
        self.titulo.setFocus()

    def _status_mudou(self):
        fechado = self.status.currentData() in ("SANADA", "CANCELADA")
        self.data_res.setEnabled(fechado)
        if fechado and not self.data_res.valor():
            self.data_res.definir(date.today().isoformat())

    def _salvar(self):
        p = self.p
        p.titulo = self.titulo.text()
        p.classificacao = next(k for k, r in self.r_tipos.items() if r.isChecked())
        p.categoria = self.categoria.currentText().strip() or None
        p.local = self.local.currentText().strip() or None
        p.gravidade = self.gravidade.currentText().strip() or None
        p.descricao = self.descricao.toPlainText().strip() or None
        p.data_identificacao = self.data_id.valor()
        p.identificado_por = self.ident_por.currentText().strip() or None
        p.responsavel = self.responsavel.currentText().strip() or None
        p.data_prevista_resolucao = self.prazo.valor() or None
        p.status = self.status.currentData()
        p.data_resolucao = self.data_res.valor() or None
        try:
            self.ctx.pendencias.salvar(p, self.anexos.novos_arquivos())
        except ErroValidacao as e:
            erro(self, str(e))
            return
        except OSError as e:
            erro(self, f"Não foi possível copiar um dos arquivos anexados:\n{e}")
            return
        self.accept()
