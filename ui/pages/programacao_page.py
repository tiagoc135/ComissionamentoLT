"""Aba Programação: completação mecânica e comissionamento por torre e por dia."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, QLocale, Qt
from PySide6.QtGui import QColor, QFont, QTextCharFormat
from PySide6.QtWidgets import (QAbstractItemView, QCalendarWidget, QCheckBox, QComboBox, QFrame,
                               QHeaderView, QLabel, QLineEdit, QSplitter, QTabWidget,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ...core.enums import StatusProgramacao
from ...core.regras import formatar_data, normalizar_busca
from ..dialogs.programacao_dialogs import ProgramacaoFormDialog, ProgramacaoLoteDialog
from ..icones import icon
from ..layout_util import LinhaFluxo
from ..mensagens import botao, confirmar, erro
from ..widgets.campo_dinamico import DataOpcional
from ..edicao import pode_editar, requer_edicao

CORES = {"PROGRAMADA": "#1565C0", "EXECUTADA": "#2E7D32", "CANCELADA": "#757575",
         "ATRASADA": "#C62828"}


class _Item(QTableWidgetItem):
    def __lt__(self, outro):
        a, b = self.data(Qt.UserRole), outro.data(Qt.UserRole)
        if a is not None and b is not None and type(a) is type(b):
            return a < b
        # não chamar super().__lt__ (no PySide6 pode recursar e derrubar o programa)
        return self.text().casefold() < outro.text().casefold()


def _tabela(colunas) -> QTableWidget:
    t = QTableWidget(0, len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.verticalHeader().setVisible(False)
    t.setSortingEnabled(True)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
    t.horizontalHeader().setStretchLastSection(True)
    return t


class ProgramacaoPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName("Pagina")
        self.ctx = ctx
        self._itens = []

        # ---------------- painel esquerdo: calendário + resumo
        esquerda = QWidget()
        le = QVBoxLayout(esquerda)
        le.setContentsMargins(0, 0, 8, 0)
        self.cal = QCalendarWidget()
        self.cal.setGridVisible(True)
        self.cal.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.cal.setLocale(QLocale(QLocale.Portuguese, QLocale.Brazil))
        self.cal.setFirstDayOfWeek(Qt.Sunday)
        self.cal.selectionChanged.connect(self._dia_mudou)
        self.cal.currentPageChanged.connect(lambda *_: self._pintar_calendario())
        le.addWidget(self.cal)
        legenda = QLabel(" &nbsp; ".join(f"<span style='color:{f.cor}'>■</span> {f.nome}"
                                         for f in ctx.fases.listar())
                         + " &nbsp; <b>negrito</b> = mais de uma fase no dia")
        legenda.setProperty("secundario", True)
        legenda.setWordWrap(True)
        le.addWidget(legenda)
        self.lbl_dia = QLabel()
        self.lbl_dia.setWordWrap(True)
        le.addWidget(self.lbl_dia)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.resumo.setTextFormat(Qt.RichText)
        caixa = QFrame()
        caixa.setObjectName("Cartao")
        lc = QVBoxLayout(caixa)
        lc.addWidget(self.resumo)
        le.addWidget(caixa)
        le.addStretch()

        # ---------------- painel direito: abas Lista / Quadro por torre
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(8, 0, 0, 0)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar torre ou responsável…")
        self.busca.setClearButtonEnabled(True)
        self.f_fase = QComboBox()
        self.f_fase.addItem("Todas as fases", None)
        for fa in ctx.fases.listar():
            self.f_fase.addItem(f"{fa.ordem}. {fa.nome}", fa.id)
        self.f_sit = QComboBox()
        self.f_sit.addItem("Qualquer situação", None)
        for s in StatusProgramacao:
            self.f_sit.addItem(s.label, s.value)
        self.so_dia = QCheckBox("Somente o dia selecionado")
        from ..widgets.filtro_torres import FiltroTrechoSigla
        self.f_torre = FiltroTrechoSigla(self)
        filtros = LinhaFluxo()
        filtros.add(self.busca, self.f_fase, self.f_sit, *self.f_torre.widgets(), self.so_dia)

        b_novo = botao("+ Programar", primario=True)
        b_novo.clicked.connect(self._novo)
        b_lote = botao("Programar em lote")
        b_lote.clicked.connect(self._lote)
        b_edit = botao("Editar")
        b_edit.clicked.connect(self._editar)
        self.data_exec = DataOpcional()
        self.data_exec.definir(date.today().isoformat())
        b_exec = botao("Marcar como executada em")
        b_exec.setIcon(icon("circulo_check", "#2E7D32", 16))
        b_exec.clicked.connect(self._marcar_executada)
        b_exc = botao("Excluir selecionadas", perigo=True)
        b_exc.clicked.connect(self._excluir)
        b_ed_lote = botao("Editar selecionadas em lote…")
        b_ed_lote.clicked.connect(self._editar_lote)
        b_todas = botao("Selecionar todas da lista")
        b_todas.clicked.connect(lambda: self.tabela.selectAll())
        for b in (b_novo, b_lote, b_edit, b_exec, b_exc, b_ed_lote):
            requer_edicao(b)
        b_zap = botao("Compartilhar no WhatsApp")
        b_zap.setIcon(icon("whatsapp", "#25D366", 16))
        b_zap.clicked.connect(self._whatsapp)
        b_pdf = botao("Exportar PDF")
        b_pdf.clicked.connect(lambda: self._exportar("pdf"))
        b_xls = botao("Exportar Excel")
        b_xls.clicked.connect(lambda: self._exportar("xlsx"))
        acoes = LinhaFluxo()
        acoes.add(b_novo, b_lote, b_edit, b_ed_lote, b_exec, self.data_exec, b_todas, b_exc)
        saidas = LinhaFluxo()
        saidas.add(b_zap, b_pdf, b_xls)

        self.tabela = _tabela(["Data", "Hora", "Torre", "Fase", "Situação", "Data programada",
                               "Data de execução", "Responsável / equipe", "Observações"])
        self.tabela.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tabela.doubleClicked.connect(self._editar)
        cab_quadro = ["Torre", "Trecho"]
        for fa in ctx.fases.listar():
            cab_quadro += [fa.nome, f"Data — {fa.nome}"]
        self.quadro = _tabela(cab_quadro)
        self.quadro.doubleClicked.connect(self._editar_quadro)
        dica = QLabel("Duplo clique numa célula de fase cria ou edita a programação dessa torre.")
        dica.setProperty("secundario", True)
        w_quadro = QWidget()
        lq = QVBoxLayout(w_quadro)
        lq.setContentsMargins(0, 0, 0, 0)
        lq.addWidget(self.quadro)
        lq.addWidget(dica)

        self.abas = QTabWidget()
        self.abas.addTab(self.tabela, "Lista de programação")
        self.abas.addTab(w_quadro, "Quadro por torre")
        self.lbl_total = QLabel()
        self.lbl_total.setProperty("secundario", True)
        ld.addWidget(filtros)
        ld.addWidget(acoes)
        ld.addWidget(saidas)
        ld.addWidget(self.abas, 1)
        ld.addWidget(self.lbl_total)

        div = QSplitter(Qt.Horizontal)
        div.addWidget(esquerda)
        div.addWidget(direita)
        div.setStretchFactor(0, 0)
        div.setStretchFactor(1, 1)
        div.setChildrenCollapsible(False)
        div.setSizes([340, 900])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 8)
        lay.addWidget(div)

        self.busca.textChanged.connect(self._preencher)
        self.f_fase.currentIndexChanged.connect(self._preencher)
        self.f_sit.currentIndexChanged.connect(self._preencher)
        self.so_dia.toggled.connect(self._preencher)
        self.f_torre.mudou.connect(lambda: (self._preencher(), self._preencher_quadro()))

    # ------------------------------------------------------------------ dados
    def recarregar(self):
        self._itens = self.ctx.programacao.listar()
        self.f_torre.atualizar(self.ctx)
        self._pintar_calendario()
        self._preencher()
        self._preencher_quadro()
        self._resumo()
        self._dia_mudou()

    def _dia_iso(self) -> str:
        return self.cal.selectedDate().toString("yyyy-MM-dd")

    def _pintar_calendario(self):
        self.cal.setDateTextFormat(QDate(), QTextCharFormat())    # limpa tudo
        por_dia: dict[str, set] = {}
        for p in self._itens:
            if p.data_referencia and p.status != "CANCELADA":
                por_dia.setdefault(p.data_referencia[:10], set()).add(p.fase)
        for dia, fases in por_dia.items():
            fmt = QTextCharFormat()
            if len(fases) >= 2:
                fmt.setFontWeight(QFont.Bold)
                fmt.setBackground(QColor("#E0F2F1"))
                fmt.setForeground(QColor("#1E2329"))
            else:
                cor = QColor(self.ctx.fases.cor(next(iter(fases))))
                fmt.setForeground(cor)
                fmt.setFontWeight(QFont.DemiBold)
                fundo = QColor(cor)
                fundo.setAlpha(40)
                fmt.setBackground(fundo)
            self.cal.setDateTextFormat(QDate.fromString(dia, "yyyy-MM-dd"), fmt)

    def _dia_mudou(self):
        dia = self._dia_iso()
        do_dia = [p for p in self._itens if (p.data_referencia or "")[:10] == dia
                  and p.status != "CANCELADA"]
        if do_dia:
            linhas = [f"• {(p.hora + ' ') if p.hora else ''}{p.torre_identificacao} — "
                      f"{self.ctx.fases.nome(p.fase)} "
                      f"({p.status_exibicao.label.lower()})" for p in do_dia[:12]]
            if len(do_dia) > 12:
                linhas.append(f"… e mais {len(do_dia) - 12}")
            self.lbl_dia.setText(f"<b>{formatar_data(dia)}</b> — {len(do_dia)} atividade(s):<br>"
                                 + "<br>".join(linhas))
        else:
            self.lbl_dia.setText(f"<b>{formatar_data(dia)}</b> — nenhuma atividade.")
        if self.so_dia.isChecked():
            self._preencher()

    def _resumo(self):
        total = self.ctx.torres.contar()
        r = self.ctx.programacao.resumo(total)
        partes = []
        for f in self.ctx.fases.listar():
            d = r[f.id]
            pct = (100 * d["EXECUTADA"] / total) if total else 0
            partes.append(
                f"<b style='color:{f.cor}'>{f.ordem}. {f.nome}</b><br>"
                f"Executadas: <b>{d['EXECUTADA']}</b> de {total} torres ({pct:.0f}%)<br>"
                f"Programadas: {d['PROGRAMADA']} · "
                f"<span style='color:#C62828'>Atrasadas: {d['ATRASADA']}</span><br>"
                f"Sem programação: {d['sem_programacao']}")
        self.resumo.setText("<br><br>".join(partes))

    def _filtrados(self):
        termos = normalizar_busca(self.busca.text()).split()
        fase, sit = self.f_fase.currentData(), self.f_sit.currentData()
        dia = self._dia_iso() if self.so_dia.isChecked() else None
        for p in self._itens:
            if fase and p.fase != fase:
                continue
            if not self.f_torre.aceita(p.torre_id):
                continue
            if sit and p.status_exibicao.value != sit:
                continue
            if dia and (p.data_referencia or "")[:10] != dia:
                continue
            if termos:
                alvo = normalizar_busca(f"{p.torre_identificacao} {p.responsavel or ''} "
                                        f"{p.observacoes or ''}")
                if not all(t in alvo for t in termos):
                    continue
            yield p

    def _preencher(self, *_):
        itens = list(self._filtrados())
        t = self.tabela
        t.setSortingEnabled(False)
        t.setRowCount(len(itens))
        for i, p in enumerate(itens):
            st = p.status_exibicao
            vals = [(formatar_data(p.data_referencia),
                     (p.data_referencia or "") + (p.hora or "99:99")),
                    (p.hora or "", p.hora or "99:99"),
                    (p.torre_identificacao, p.torre_ordem), (self.ctx.fases.nome(p.fase), None),
                    (st.label, None), (formatar_data(p.data_prevista), p.data_prevista or ""),
                    (formatar_data(p.data_execucao), p.data_execucao or ""),
                    (p.responsavel or "", None), (p.observacoes or "", None)]
            for j, (texto, chave) in enumerate(vals):
                it = _Item(texto)
                if chave is not None:
                    it.setData(Qt.UserRole, chave)
                if j == 0:
                    it.setData(Qt.UserRole + 1, p.id)
                if j == 3:
                    it.setForeground(QColor(self.ctx.fases.cor(p.fase)))
                if j == 4:
                    it.setForeground(QColor(CORES[st.value]))
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                t.setItem(i, j, it)
        t.setSortingEnabled(True)
        if not getattr(self, "_ordenado", False):
            t.sortItems(0, Qt.AscendingOrder)
            self._ordenado = True
        t.resizeColumnsToContents()
        self.lbl_total.setText(f"{len(itens)} de {len(self._itens)} programações")

    def _preencher_quadro(self):
        trecho = next((c for c in self.ctx.campos.listar() if c.chave == "trecho"), None)
        por = {(p.torre_id, p.fase): p for p in self._itens}
        torres = [t for t in self.ctx.torres.listar_resumo() if self.f_torre.aceita(t.id)]
        q = self.quadro
        q.setSortingEnabled(False)
        q.setRowCount(len(torres))
        for i, t in enumerate(torres):
            linha = [(t.identificacao, t.ordem), (t.valores.get(trecho.id, "") if trecho else "",
                                                  None)]
            for fase in self.ctx.fases.listar():
                p = por.get((t.id, fase.id))
                if p:
                    st = p.status_exibicao
                    linha += [(st.label, None), (formatar_data(p.data_referencia),
                                                 p.data_referencia or "")]
                else:
                    linha += [("—", None), ("", "")]
            for j, (texto, chave) in enumerate(linha):
                it = _Item(texto)
                if chave is not None:
                    it.setData(Qt.UserRole, chave)
                if j == 0:
                    it.setData(Qt.UserRole + 1, t.id)
                if j >= 2 and j % 2 == 0 and texto in {s.label for s in StatusProgramacao}:
                    st = next(s for s in StatusProgramacao if s.label == texto)
                    it.setForeground(QColor(CORES[st.value]))
                q.setItem(i, j, it)
        q.setSortingEnabled(True)
        q.resizeColumnsToContents()

    # ------------------------------------------------------------------ ações
    def _selecionados(self) -> list[int]:
        linhas = {i.row() for i in self.tabela.selectedIndexes()}
        return [self.tabela.item(r, 0).data(Qt.UserRole + 1) for r in sorted(linhas)]

    def _novo(self):
        if ProgramacaoFormDialog(self.ctx, data=self._dia_iso(), parent=self).exec():
            self.recarregar()

    def _lote(self):
        if ProgramacaoLoteDialog(self.ctx, self._dia_iso(), self).exec():
            self.recarregar()

    def _editar(self, *_):
        if not pode_editar(self):
            return
        sel = self._selecionados()
        if not sel:
            erro(self, "Selecione uma programação na lista.")
            return
        if ProgramacaoFormDialog(self.ctx, sel[0], parent=self).exec():
            self.recarregar()

    def _editar_quadro(self, index):
        if not pode_editar(self):
            return
        tid = self.quadro.item(index.row(), 0).data(Qt.UserRole + 1)
        fases = self.ctx.fases.ids()
        if index.column() < 2:
            return
        fase = fases[min(len(fases) - 1, (index.column() - 2) // 2)]
        existente = self.ctx.programacao.existe(tid, fase)
        dlg = (ProgramacaoFormDialog(self.ctx, existente, parent=self) if existente else
               ProgramacaoFormDialog(self.ctx, torre_id=tid, fase=fase, data=self._dia_iso(),
                                     parent=self))
        if dlg.exec():
            self.recarregar()

    def _marcar_executada(self):
        sel = self._selecionados()
        data = self.data_exec.valor()
        if not sel or not data:
            erro(self, "Selecione as programações e informe a data de execução.")
            return
        if not confirmar(self, f"Marcar {len(sel)} programação(ões) como executada(s) em "
                               f"{formatar_data(data)}?"):
            return
        for pid in sel:
            self.ctx.programacao.marcar_executada(pid, data)
        self.recarregar()

    def _excluir(self):
        sel = self._selecionados()
        if not sel:
            erro(self, "Selecione as programações na lista (Ctrl/Shift para várias, ou "
                       "“Selecionar todas da lista” depois de filtrar).")
            return
        if confirmar(self, f"Excluir {len(sel)} programação(ões)?", "Excluir", perigoso=True):
            self.ctx.programacao.excluir_lote(sel)
            self.recarregar()

    def _editar_lote(self):
        sel = self._selecionados()
        if not sel:
            erro(self, "Selecione as programações na lista (Ctrl/Shift para várias, ou "
                       "“Selecionar todas da lista” depois de filtrar).")
            return
        from ..dialogs.programacao_dialogs import EdicaoLoteDialog
        if EdicaoLoteDialog(self.ctx, sel, self).exec():
            self.recarregar()

    def _whatsapp(self):
        from ...services.compartilhar import texto_programacao
        from ..dialogs.programacao_dialogs import PeriodoDialog
        from ..dialogs.whatsapp_dialog import WhatsAppDialog
        dlg = PeriodoDialog(self.ctx, "Compartilhar programação no WhatsApp", self._dia_iso(), self)
        if dlg.exec():
            de, ate = dlg.periodo()
            fases = dlg.fases()
            WhatsAppDialog("Programação para o WhatsApp",
                           lambda _: texto_programacao(self.ctx, de, ate, fases), parent=self).exec()

    def _exportar(self, formato: str):
        from ..dialogs.acesso_dialogs import executar_com_espera
        from ..dialogs.programacao_dialogs import PeriodoDialog
        from ..relatorios_ui import _concluido
        dlg = PeriodoDialog(self.ctx, f"Exportar programação ({formato.upper()})", self._dia_iso(),
                            self)
        if not dlg.exec():
            return
        de, ate = dlg.periodo()
        fases = dlg.fases()
        if formato == "pdf":
            from ...services.relatorio_pdf import RelatorioProgramacao
            funcao = lambda: RelatorioProgramacao(self.ctx).gerar_periodo(de, ate, fases)  # noqa: E731
        else:
            from ...services.exportacao_excel import ExportadorExcel
            funcao = lambda: ExportadorExcel(self.ctx).exportar_programacao(de, ate, fases)  # noqa: E731
        try:
            arq = executar_com_espera("Exportar programação", "Gerando arquivo…", funcao, self)
        except Exception as e:  # noqa: BLE001
            erro(self, f"Não foi possível exportar:\n{e}")
            return
        _concluido(self, "Exportar programação", [arq])
