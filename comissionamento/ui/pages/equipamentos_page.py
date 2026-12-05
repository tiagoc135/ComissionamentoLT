"""Aba Equipamentos: equipamentos necessários em cada fase, organizados em lista."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QGridLayout,
                               QGroupBox, QHeaderView, QLabel, QLineEdit, QPlainTextEdit,
                               QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ...core.regras import formatar_data
from ...services.equipamento_service import ESTADOS_CALIBRACAO, SITUACOES, Equipamento
from ...services.erros import ErroValidacao
from ..dialogs.pendencia_form_dialog import combo_editavel
from ..edicao import pode_editar, requer_edicao
from ..layout_util import DialogoRolavel, LinhaFluxo
from ..mensagens import botao, confirmar, erro
from ..widgets.anexos_widget import AnexosWidget
from ..widgets.campo_dinamico import DataOpcional

CAL = {"OK": ("Em dia", "#2E7D32"), "A_VENCER": ("Vence em até 30 dias", "#EF6C00"),
       "VENCIDA": ("Vencida", "#C62828"), "SEM_DATA": ("Sem validade informada", "#757575"),
       "NA": ("Não se aplica", "#9E9E9E")}


class EquipamentoDialog(DialogoRolavel):
    def __init__(self, ctx, equip_id: int | None = None, fase: str | None = None, parent=None):
        self.ctx = ctx
        self.eq = (ctx.equipamentos.obter(equip_id) if equip_id else
                   Equipamento(None, "", fases=[fase] if fase else []))
        super().__init__("Editar equipamento" if equip_id else "Novo equipamento", 720, 760, parent)
        e = self.eq

        g1 = QGroupBox("Identificação")
        f1 = QFormLayout(g1)
        self.nome = QLineEdit(e.nome)
        self.codigo = QLineEdit(e.codigo or "")
        self.codigo.setPlaceholderText("Ex.: TAG, patrimônio")
        self.fab = QLineEdit(e.fabricante_modelo or "")
        self.serie = QLineEdit(e.numero_serie or "")
        self.qtd = QSpinBox()
        self.qtd.setRange(1, 9999)
        self.qtd.setValue(e.quantidade or 1)
        self.desc = QPlainTextEdit(e.descricao or "")
        self.desc.setFixedHeight(60)
        f1.addRow("Nome *", self.nome)
        f1.addRow("Código", self.codigo)
        f1.addRow("Fabricante / modelo", self.fab)
        f1.addRow("Nº de série", self.serie)
        f1.addRow("Quantidade", self.qtd)
        f1.addRow("Descrição / aplicação", self.desc)

        g2 = QGroupBox("Fases em que será utilizado")
        l2 = QVBoxLayout(g2)
        self.c_fases = {}
        for fa in ctx.fases.listar():
            c = QCheckBox(f"{fa.ordem}. {fa.nome}")
            c.setChecked(fa.id in e.fases)
            self.c_fases[fa.id] = c
            l2.addWidget(c)

        g3 = QGroupBox("Calibração")
        f3 = QFormLayout(g3)
        self.estado = QComboBox()
        self.estado.addItem("", None)
        for s in ESTADOS_CALIBRACAO:
            self.estado.addItem(s, s)
        self.estado.setCurrentIndex(max(0, self.estado.findData(e.estado_calibracao)))
        self.d_cal = DataOpcional()
        self.d_cal.definir(e.data_calibracao)
        self.d_val = DataOpcional()
        self.d_val.definir(e.validade_calibracao)
        self.cert = QLineEdit(e.certificado or "")
        self.cert.setPlaceholderText("Nº do certificado / laboratório")
        f3.addRow("Status da calibração", self.estado)
        f3.addRow("Data da calibração", self.d_cal)
        f3.addRow("Validade da calibração", self.d_val)
        f3.addRow("Certificado", self.cert)

        g4 = QGroupBox("Responsável, guarda e uso previsto")
        f4 = QFormLayout(g4)
        self.situacao = QComboBox()
        for s in SITUACOES:
            self.situacao.addItem(s)
        self.situacao.setCurrentText(e.situacao or SITUACOES[0])
        self.resp = combo_editavel(ctx.listas.valores("responsaveis"), e.responsavel)
        self.guarda = combo_editavel(ctx.listas.valores("locais_guarda"), e.local_guarda)
        self.p_ini = DataOpcional()
        self.p_ini.definir(e.previsao_inicio)
        self.p_fim = DataOpcional()
        self.p_fim.definir(e.previsao_fim)
        self.obs = QPlainTextEdit(e.observacoes or "")
        self.obs.setFixedHeight(70)
        f4.addRow("Situação", self.situacao)
        f4.addRow("Responsável", self.resp)
        f4.addRow("Local de guarda", self.guarda)
        f4.addRow("Previsão de uso — início", self.p_ini)
        f4.addRow("Previsão de uso — término", self.p_fim)
        f4.addRow("Outras informações", self.obs)

        g5 = QGroupBox("Fotos e documentos (certificados, manuais…)")
        l5 = QVBoxLayout(g5)
        self.anexos = AnexosWidget(ctx, "EQUIPAMENTO", e.id, editavel=True, compacta=True)
        l5.addWidget(self.anexos)

        grade = QGridLayout()
        grade.addWidget(g1, 0, 0)
        grade.addWidget(g3, 0, 1)
        grade.addWidget(g4, 1, 0)
        grade.addWidget(g2, 1, 1)
        grade.setColumnStretch(0, 1)
        grade.setColumnStretch(1, 1)
        self.corpo.addLayout(grade)
        self.corpo.addWidget(g5)

        b_c = botao("Cancelar")
        b_c.clicked.connect(self.reject)
        b_s = botao("Salvar", primario=True)
        b_s.setDefault(True)
        b_s.clicked.connect(self._salvar)
        requer_edicao(b_s)
        self.rodape.addStretch()
        self.rodape.addWidget(b_c)
        self.rodape.addWidget(b_s)

    def _salvar(self):
        e = self.eq
        e.nome = self.nome.text()
        e.codigo = self.codigo.text().strip() or None
        e.fabricante_modelo = self.fab.text().strip() or None
        e.numero_serie = self.serie.text().strip() or None
        e.quantidade = self.qtd.value()
        e.descricao = self.desc.toPlainText().strip() or None
        e.fases = [k for k, c in self.c_fases.items() if c.isChecked()]
        e.estado_calibracao = self.estado.currentData()
        e.data_calibracao = self.d_cal.valor() or None
        e.validade_calibracao = self.d_val.valor() or None
        e.certificado = self.cert.text().strip() or None
        e.situacao = self.situacao.currentText()
        e.responsavel = self.resp.currentText().strip() or None
        e.local_guarda = self.guarda.currentText().strip() or None
        e.previsao_inicio = self.p_ini.valor() or None
        e.previsao_fim = self.p_fim.valor() or None
        e.observacoes = self.obs.toPlainText().strip() or None
        try:
            self.ctx.equipamentos.salvar(e, self.anexos.novos_arquivos())
        except ErroValidacao as ex:
            erro(self, str(ex))
            return
        self.accept()


class EquipamentosPage(QWidget):
    COLS = ["Nome", "Código", "Qtd.", "Fases", "Situação", "Calibração", "Validade",
            "Responsável", "Local de guarda", "Previsão de uso", "Fotos/docs"]

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName("Pagina")
        self.ctx = ctx
        self.f_fase = QComboBox()
        self.f_fase.currentIndexChanged.connect(self._preencher)
        self.f_cal = QComboBox()
        self.f_cal.addItem("Todas", None)
        for k, (rot, _) in CAL.items():
            self.f_cal.addItem(rot, k)
        self.f_cal.currentIndexChanged.connect(self._preencher)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar por nome, código, responsável…")
        self.busca.setClearButtonEnabled(True)
        self.busca.textChanged.connect(self._preencher)
        b_novo = botao("Novo equipamento", primario=True)
        b_novo.clicked.connect(self._novo)
        requer_edicao(b_novo)
        b_ed = botao("Abrir / editar")
        b_ed.clicked.connect(self._editar)
        b_exc = botao("Excluir", perigo=True)
        b_exc.clicked.connect(self._excluir)
        requer_edicao(b_exc)
        barra = LinhaFluxo()
        barra.add(QLabel("Fase:"), self.f_fase, QLabel("Calibração:"), self.f_cal, self.busca,
                  b_novo, b_ed, b_exc)
        self.resumo = QLabel()
        self.resumo.setTextFormat(Qt.RichText)

        self.tabela = QTableWidget(0, len(self.COLS))
        self.tabela.setHorizontalHeaderLabels(self.COLS)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setSortingEnabled(True)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabela.doubleClicked.connect(self._editar)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        tit = QLabel("Equipamentos por fase")
        tit.setObjectName("Titulo")
        lay.addWidget(tit)
        lay.addWidget(barra)
        lay.addWidget(self.resumo)
        lay.addWidget(self.tabela, 1)
        self.itens: list[Equipamento] = []

    def recarregar(self):
        atual = self.f_fase.currentData()
        self.f_fase.blockSignals(True)
        self.f_fase.clear()
        self.f_fase.addItem("Todas as fases", None)
        for fa in self.ctx.fases.listar():
            self.f_fase.addItem(f"{fa.ordem}. {fa.nome}", fa.id)
        self.f_fase.setCurrentIndex(max(0, self.f_fase.findData(atual)))
        self.f_fase.blockSignals(False)
        self.itens = self.ctx.equipamentos.listar()
        self._preencher()

    def _preencher(self, *_):
        fase, cal = self.f_fase.currentData(), self.f_cal.currentData()
        txt = self.busca.text().strip().lower()
        itens = [e for e in self.itens
                 if (not fase or fase in e.fases)
                 and (not cal or e.situacao_calibracao() == cal)
                 and (not txt or txt in " ".join(filter(None, (
                     e.nome, e.codigo, e.responsavel, e.local_guarda, e.fabricante_modelo,
                     e.numero_serie, e.descricao))).lower())]
        self.tabela.setSortingEnabled(False)
        self.tabela.setRowCount(len(itens))
        for i, e in enumerate(itens):
            sit_cal = e.situacao_calibracao()
            rot_cal, cor = CAL[sit_cal]
            prev = ""
            if e.previsao_inicio or e.previsao_fim:
                prev = f"{formatar_data(e.previsao_inicio) or '?'} a {formatar_data(e.previsao_fim) or '?'}"
            vals = (e.nome, e.codigo or "", str(e.quantidade),
                    ", ".join(self.ctx.fases.nome(f) for f in e.fases), e.situacao or "",
                    (e.estado_calibracao or "—") + f" ({rot_cal.lower()})",
                    formatar_data(e.validade_calibracao), e.responsavel or "",
                    e.local_guarda or "", prev, str(e.qtd_fotos or ""))
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if j == 0:
                    it.setData(Qt.UserRole, e.id)
                if j in (5, 6) and sit_cal in ("VENCIDA", "A_VENCER"):
                    it.setForeground(QColor(cor))
                if j in (2, 10):
                    it.setTextAlignment(Qt.AlignCenter)
                self.tabela.setItem(i, j, it)
        self.tabela.setSortingEnabled(True)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        cont = self.ctx.equipamentos.alertas_calibracao()
        self.resumo.setText(
            f"{len(itens)} de {len(self.itens)} equipamento(s) · "
            f"<span style='color:#C62828'><b>{cont['VENCIDA']}</b> calibração vencida</span> · "
            f"<span style='color:#EF6C00'><b>{cont['A_VENCER']}</b> vence(m) em até 30 dias</span>"
            f" · <span style='color:#2E7D32'><b>{cont['OK']}</b> em dia</span>")

    def _id_sel(self):
        linhas = self.tabela.selectionModel().selectedRows()
        return self.tabela.item(linhas[0].row(), 0).data(Qt.UserRole) if linhas else None

    def _novo(self):
        if pode_editar(self) and EquipamentoDialog(self.ctx, fase=self.f_fase.currentData(),
                                                   parent=self).exec():
            self.recarregar()

    def _editar(self, *_):
        eid = self._id_sel()
        if eid is None:
            erro(self, "Selecione um equipamento na lista.")
            return
        if EquipamentoDialog(self.ctx, eid, parent=self).exec():
            self.recarregar()

    def _excluir(self):
        eid = self._id_sel()
        if eid is None or not pode_editar(self):
            return
        e = self.ctx.equipamentos.obter(eid)
        if confirmar(self, f"Excluir o equipamento “{e.nome}” e suas fotos/documentos?",
                     perigoso=True):
            self.ctx.equipamentos.excluir(eid)
            self.recarregar()
