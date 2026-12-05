"""Aba principal: grade de torres com busca, filtros e legenda da sinalização."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from ...core import tipos_pendencia as tp
from ...core.enums import StatusTorre
from ..icones import icon
from ..layout_util import LinhaFluxo
from ..widgets.torres_agrupadas import TorresAgrupadas
from ..mensagens import botao
from ..widgets.torre_grid import TorreGrid
from ..edicao import requer_edicao


class TorresPage(QWidget):
    abrir_torre = Signal(int)
    nova_torre = Signal()
    lote = Signal()
    importar = Signal()
    gerenciar_campos = Signal()
    relatorios_pdf = Signal()
    exportar_excel = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName("Pagina")
        self.ctx = ctx

        # ---- barra de ferramentas
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar torre, trecho, tipo, fundação…")
        self.busca.setClearButtonEnabled(True)
        self.busca.setMinimumWidth(260)
        self.f_status = QComboBox()
        self.f_status.addItem("Todos os status", None)
        for s in tp.status_todos():
            self.f_status.addItem(s.label, s.value)
        self.f_campo = QComboBox()
        self.f_valor = QComboBox()
        self.f_valor.setMinimumWidth(150)

        b_nova = botao("+ Nova torre", primario=True)
        b_lote = botao("Cadastrar em lote")
        b_campos = botao("Gerenciar campos")
        b_imp = botao("Importar planilha")
        b_imp.setToolTip("Cadastrar/atualizar torres a partir de uma planilha Excel")
        b_imp.clicked.connect(self.importar)
        for b in (b_nova, b_lote, b_campos, b_imp):
            requer_edicao(b)
        b_nova.clicked.connect(self.nova_torre)
        b_lote.clicked.connect(self.lote)
        b_campos.clicked.connect(self.gerenciar_campos)

        b_pdf = botao("Exportar torres em lote…")
        b_pdf.clicked.connect(self.relatorios_pdf)
        self.c_agrupar = QCheckBox("Agrupar por trecho")
        self.c_agrupar.setChecked(bool(ctx.preferencias.interface().get("agrupar_trecho", False)))
        self.c_agrupar.toggled.connect(self._agrupar_mudou)
        b_xls = botao("Exportar tudo (Excel)")
        b_xls.clicked.connect(self.exportar_excel)
        barra = LinhaFluxo()
        barra.add(self.busca, self.f_status, QLabel("Filtrar por"), self.f_campo, self.f_valor,
                  self.c_agrupar,
                  b_pdf, b_xls, b_campos, b_imp, b_lote, b_nova)

        # ---- legenda/contadores (clicáveis)
        self.legenda = LinhaFluxo()
        self.chips: dict[str, QPushButton] = {}
        self.lbl_total = QLabel()
        self.lbl_total.setProperty("secundario", True)
        for s in tp.status_todos():
            chip = QPushButton()
            chip.setCheckable(True)
            chip.setCursor(Qt.PointingHandCursor)
            chip.setToolTip("Clique para filtrar")
            chip.clicked.connect(lambda checked, s=s: self._chip(s, checked))
            self.chips[s] = chip
            self.legenda.add(chip)
        self.legenda.add(self.lbl_total)

        # ---- grade / estado vazio
        self.grade = TorreGrid()
        self.grade.torre_ativada.connect(self.abrir_torre)
        vazio = QWidget()
        lv = QVBoxLayout(vazio)
        lv.addStretch()
        msg = QLabel("Nenhuma torre cadastrada ainda.\n"
                     "Use “+ Nova torre” ou “Cadastrar em lote” para começar.")
        msg.setObjectName("Vazio")
        msg.setAlignment(Qt.AlignCenter)
        lv.addWidget(msg)
        lv.addStretch()
        self.pilha = QStackedWidget()
        self.pilha.addWidget(self.grade)
        self.pilha.addWidget(vazio)
        self.agrupadas = TorresAgrupadas()
        self.agrupadas.torre_ativada.connect(self.abrir_torre)
        self.pilha.addWidget(self.agrupadas)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 8)
        lay.addWidget(barra)
        lay.addWidget(self.legenda)
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color: transparent;")
        lay.addWidget(sep)
        lay.addWidget(self.pilha, 1)

        self.busca.textChanged.connect(self._aplicar_filtros)
        self.f_status.currentIndexChanged.connect(self._status_combo)
        self.f_campo.currentIndexChanged.connect(self._campo_mudou)
        self.f_valor.currentIndexChanged.connect(self._aplicar_filtros)

    # ------------------------------------------------------------------ dados
    def recarregar(self):
        campos = self.ctx.campos.listar(True)
        card = [c for c in campos if c.exibir_no_card]
        torres = self.ctx.torres.listar_resumo()
        self.grade.modelo.definir(torres, self.ctx.torres.status, card, campos)
        self.grade.aplicar_tema(self.ctx.config.obter("tema.interface")["cores"],
                                self.ctx.config.obter("sinalizacao"))
        trecho = next((c for c in campos if c.chave == "trecho"), None)
        self.agrupadas.definir(torres, self.ctx.torres.status, card, campos,
                               trecho.id if trecho else None, self.ctx.listas.valores("trechos"),
                               self.ctx.config.obter("tema.interface")["cores"],
                               self.ctx.config.obter("sinalizacao"))
        self._tem_torres = bool(torres)
        self._preencher_combo_campos(campos)
        self._atualizar_legenda()
        self._mostrar_pilha()
        self._aplicar_filtros()

    def _mostrar_pilha(self):
        if not getattr(self, "_tem_torres", False):
            self.pilha.setCurrentIndex(1)
        else:
            self.pilha.setCurrentIndex(2 if self.c_agrupar.isChecked() else 0)

    def _agrupar_mudou(self, ativo: bool):
        self.ctx.preferencias.definir_interface(agrupar_trecho=ativo)
        self._mostrar_pilha()
        self._aplicar_filtros()

    def _preencher_combo_campos(self, campos):
        atual = self.f_campo.currentData()
        self.f_campo.blockSignals(True)
        self.f_campo.clear()
        for c in campos:
            if c.tipo != "TEXTO_LONGO":
                self.f_campo.addItem(c.rotulo, c.id)
        idx = self.f_campo.findData(atual)
        if idx < 0:
            trecho = next((c for c in campos if c.chave == "trecho"), None)
            idx = self.f_campo.findData(trecho.id) if trecho else 0
        self.f_campo.setCurrentIndex(max(0, idx))
        self.f_campo.blockSignals(False)
        self._campo_mudou(manter_valor=True)

    def _campo_mudou(self, *_, manter_valor=False):
        atual = self.f_valor.currentData() if manter_valor else None
        self.f_valor.blockSignals(True)
        self.f_valor.clear()
        self.f_valor.addItem("(todos)", None)
        cid = self.f_campo.currentData()
        if cid:
            for v in self.ctx.campos.sugestoes(cid):
                self.f_valor.addItem(v, v)
        idx = self.f_valor.findData(atual) if atual else 0
        self.f_valor.setCurrentIndex(max(0, idx))
        self.f_valor.blockSignals(False)
        self._aplicar_filtros()

    def _atualizar_legenda(self):
        cont = self.grade.modelo.contagem_por_status()
        sinal = self.ctx.config.obter("sinalizacao")
        for s, chip in self.chips.items():
            info = sinal.get(s.value, {})
            chip.setIcon(icon(info.get("icone", "circulo_cheio"), info.get("cor", "#999"), 16))
            chip.setText(f"  {s.label}: {cont[s]}")
        self.lbl_total.setText(f"{sum(cont.values())} torres")

    def ids_visiveis(self) -> list[int]:
        if self.c_agrupar.isChecked():
            return self.agrupadas.ids_visiveis()
        return self._ids_grade()

    def _ids_grade(self) -> list[int]:
        from ..widgets.torre_grid import ROLE_TORRE
        f = self.grade.filtro
        return [f.index(i, 0).data(ROLE_TORRE).id for i in range(f.rowCount())]

    # ------------------------------------------------------------------ filtros
    def _chip(self, status, marcado: bool):
        idx = self.f_status.findData(status.value) if marcado else 0
        self.f_status.setCurrentIndex(idx)

    def _status_combo(self):
        s = self.f_status.currentData()
        for st, chip in self.chips.items():
            chip.setChecked(st.value == s)
        self._aplicar_filtros()

    def _aplicar_filtros(self, *_):
        f = self.grade.filtro
        f.definir_texto(self.busca.text())
        f.definir_status(self.f_status.currentData())
        f.definir_campo(self.f_campo.currentData(), self.f_valor.currentData())
        visiveis = f.rowCount()
        total = self.grade.modelo.rowCount()
        if self.c_agrupar.isChecked():
            self.agrupadas.filtrar(self.busca.text(), self.f_status.currentData(),
                                   self.f_campo.currentData(), self.f_valor.currentData())
        self.lbl_total.setText(f"{visiveis} de {total} torres" if visiveis != total
                               else f"{total} torres")
