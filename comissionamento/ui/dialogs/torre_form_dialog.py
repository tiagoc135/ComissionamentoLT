"""Cadastro / edição de torre com formulário gerado a partir dos campos ativos."""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QGridLayout, QGroupBox,
                               QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QScrollArea, QSpinBox, QVBoxLayout,
                               QWidget)

from ...core.enums import StatusInspecao
from ...data.repositories.torres import Torre
from ...services.erros import ErroValidacao
from ..mensagens import botao, erro
from ..widgets.campo_dinamico import DataOpcional, EditorCampo
from ..layout_util import ajustar_a_tela
from .campo_form_dialog import CampoFormDialog
from ..edicao import requer_edicao


class TorreFormDialog(QDialog):
    def __init__(self, ctx, torre_id: int | None = None, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.torre = ctx.torres.obter(torre_id) if torre_id else Torre(id=None, identificacao="")
        self.campos_alterados = False
        self.setWindowTitle(f"Editar torre {self.torre.identificacao}" if torre_id
                            else "Cadastrar torre")
        self.setSizeGripEnabled(True)
        self.setMinimumSize(380, 300)
        ajustar_a_tela(self, 640, 760)

        # ---- dados fixos
        self.ident = QLineEdit(self.torre.identificacao)
        self.ident.setPlaceholderText("ex.: T-001")
        self.sigla = QLineEdit(self.torre.sigla or "")
        self.sigla.setPlaceholderText("ex.: AP-01, EM, ANC (aparece abaixo do nome na tela principal)")
        self.sigla.setMaxLength(30)
        self.ordem = QSpinBox()
        self.ordem.setRange(0, 999999)
        self.ordem.setValue(self.torre.ordem or ctx.torres.repo.proxima_ordem())
        self.ordem.setToolTip("Posição da torre na tela principal")
        self.status = QComboBox()
        for v, r in StatusInspecao.choices():
            self.status.addItem(r, v)
        self.status.setCurrentIndex(self.status.findData(self.torre.status_inspecao))
        self.data_insp = DataOpcional()
        self.data_insp.definir(self.torre.data_inspecao)
        self.insp_por = QLineEdit(self.torre.inspecionado_por or "")
        self.obs = QPlainTextEdit(self.torre.observacoes or "")
        self.obs.setFixedHeight(60)
        self.status.currentIndexChanged.connect(self._status_mudou)

        g_ident = QGroupBox("Identificação e inspeção")
        f = QFormLayout(g_ident)
        f.addRow("Identificação *", self.ident)
        f.addRow("Sigla", self.sigla)
        f.addRow("Ordem de exibição", self.ordem)
        f.addRow("Status de inspeção", self.status)
        f.addRow("Data da inspeção", self.data_insp)
        f.addRow("Inspecionado por", self.insp_por)
        f.addRow("Observações", self.obs)

        # ---- campos dinâmicos
        self.comp_editores: dict[str, tuple] = {}
        self.comp_valores: dict[str, tuple[str, str]] = dict(self.torre.componentes or {})
        self.area_campos = QVBoxLayout()
        self.area_campos.setSpacing(4)
        self.editores: dict[int, EditorCampo] = {}

        conteudo = QWidget()
        conteudo.setObjectName("Pagina")
        lc = QVBoxLayout(conteudo)
        lc.addWidget(g_ident)
        lc.addLayout(self.area_campos)
        self.box_comp = QGroupBox("Estrutura e fundações (conforme o tipo de torre)")
        self.lay_comp = QGridLayout(self.box_comp)
        lc.addWidget(self.box_comp)
        lc.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(conteudo)

        b_campo = botao("+ Campo personalizado")
        b_campo.setToolTip("Cria um novo campo para todas as torres")
        b_campo.clicked.connect(self._novo_campo)
        b_cancelar = botao("Cancelar")
        b_cancelar.clicked.connect(self.reject)
        b_salvar = botao("Salvar", primario=True)
        b_salvar.setDefault(True)
        b_salvar.clicked.connect(self._salvar)
        requer_edicao(b_salvar)
        requer_edicao(b_campo)
        rodape = QHBoxLayout()
        rodape.addWidget(b_campo)
        rodape.addStretch()
        rodape.addWidget(b_cancelar)
        rodape.addWidget(b_salvar)

        lay = QVBoxLayout(self)
        lay.addWidget(scroll, 1)
        lay.addLayout(rodape)

        self._montar_campos(self.torre.valores)
        self._montar_componentes()
        self._status_mudou()
        self.ident.setFocus()

    def _status_mudou(self):
        insp = self.status.currentData() == StatusInspecao.INSPECIONADA.value
        self.data_insp.setEnabled(insp)
        self.insp_por.setEnabled(insp)

    def _montar_campos(self, valores: dict[int, str]):
        while self.area_campos.count():
            item = self.area_campos.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.editores.clear()
        grupos: dict[str, QFormLayout] = {}
        for campo in self.ctx.campos.listar(somente_ativos=True):
            if campo.grupo not in grupos:
                box = QGroupBox(campo.grupo)
                grupos[campo.grupo] = QFormLayout(box)
                self.area_campos.addWidget(box)
            usados = self.ctx.campos.sugestoes(campo.id)
            if campo.chave == "trecho":
                ed = EditorCampo(campo, opcoes=self.ctx.listas.sugestoes("trechos", usados))
            elif campo.chave == "tipo_torre":
                ed = EditorCampo(campo, opcoes=self.ctx.tipos_torre.nomes(), editavel=False)
                self.editor_tipo = ed
                ed.widget.currentTextChanged.connect(lambda *_: self._montar_componentes())
            else:
                ed = EditorCampo(campo, usados)
            ed.definir(valores.get(campo.id, ""))
            rotulo = campo.rotulo + (" *" if campo.obrigatorio else "")
            grupos[campo.grupo].addRow(QLabel(rotulo), ed.widget)
            self.editores[campo.id] = ed

    def _guardar_componentes(self):
        for chave, (ed_v, ed_o) in self.comp_editores.items():
            self.comp_valores[chave] = (ed_v.currentText() if isinstance(ed_v, QComboBox)
                                        else ed_v.text(), ed_o.text())

    def _montar_componentes(self):
        """Uma linha por pé/estai/mastro (fundação) e fase/cabo (especificação)."""
        self._guardar_componentes()
        while self.lay_comp.count():
            item = self.lay_comp.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.comp_editores.clear()
        ed_tipo = getattr(self, "editor_tipo", None)
        nome_tipo = ed_tipo.valor() if ed_tipo else ""
        comps = self.ctx.tipos_torre.componentes_da_torre(self.torre.id, nome_tipo)
        tipo = self.ctx.tipos_torre.por_nome(nome_tipo)
        if not comps:
            aviso = QLabel("Escolha o “Tipo de torre” para preencher as fundações de cada pé, "
                           "estai e mastro e as especificações das fases e cabos. Os tipos são "
                           "criados em Cadastros → Pré-definições → Tipos de torre.")
            aviso.setWordWrap(True)
            aviso.setProperty("secundario", True)
            self.lay_comp.addWidget(aviso, 0, 0, 1, 3)
            return
        if tipo:
            cab = QLabel(f"<b>{tipo.nome}</b>: {tipo.resumo()}")
            self.lay_comp.addWidget(cab, 0, 0, 1, 3)
        fundacoes = self.ctx.listas.valores("tipos_fundacao")
        for i, c in enumerate(comps, start=1):
            v, obs = self.comp_valores.get(c.chave, ("", ""))
            if c.fundacao:
                ed = QComboBox()
                ed.setEditable(True)
                ed.addItem("")
                ed.addItems(fundacoes)
                ed.setEditText(v)
                ed.lineEdit().setPlaceholderText("tipo de fundação")
            else:
                ed = QLineEdit(v)
                ed.setPlaceholderText("especificação (cadeia, cabo, ferragens…)")
            o = QLineEdit(obs)
            o.setPlaceholderText("observação")
            self.lay_comp.addWidget(QLabel(c.rotulo), i, 0)
            self.lay_comp.addWidget(ed, i, 1)
            self.lay_comp.addWidget(o, i, 2)
            self.comp_editores[c.chave] = (ed, o)
        self.lay_comp.setColumnStretch(1, 1)
        self.lay_comp.setColumnStretch(2, 1)

    def _valores(self) -> dict[int, str]:
        vals = dict(self.torre.valores)    # mantém valores de campos ocultos
        vals.update({cid: ed.valor() for cid, ed in self.editores.items()})
        return vals

    def _novo_campo(self):
        atuais = self._valores()
        dlg = CampoFormDialog(self.ctx, parent=self)
        if dlg.exec():
            self.campos_alterados = True
            self._montar_campos(atuais)
            self._montar_componentes()
            novo = self.editores.get(dlg.resultado.id)
            if novo:
                novo.widget.setFocus()

    def _salvar(self):
        t = self.torre
        t.identificacao = self.ident.text()
        t.sigla = self.sigla.text().strip() or None
        t.ordem = self.ordem.value()
        t.status_inspecao = self.status.currentData()
        t.data_inspecao = self.data_insp.valor() or None
        t.inspecionado_por = self.insp_por.text().strip() or None
        t.observacoes = self.obs.toPlainText().strip() or None
        t.valores = self._valores()
        self._guardar_componentes()
        t.componentes = {k: v for k, v in self.comp_valores.items()
                         if k in self.comp_editores or k in (self.torre.componentes or {})}
        try:
            if t.id:
                self.ctx.torres.atualizar(t)
            else:
                t.id = self.ctx.torres.criar(t)
        except ErroValidacao as e:
            erro(self, str(e))
            return
        self.accept()
