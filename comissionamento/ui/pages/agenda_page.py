"""Aba Agenda: marcos e eventos importantes (calendário + lista)."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QTextCharFormat
from PySide6.QtWidgets import (QAbstractItemView, QCalendarWidget, QCheckBox, QComboBox,
                               QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QPlainTextEdit, QSplitter, QTableWidget,
                               QTableWidgetItem, QTimeEdit, QVBoxLayout, QWidget)

from ...core.regras import formatar_data
from ...services.agenda_service import Evento
from ...services.erros import ErroValidacao
from ..dialogs.pendencia_form_dialog import combo_editavel
from ..edicao import pode_editar, requer_edicao
from ..layout_util import DialogoRolavel, LinhaFluxo
from ..mensagens import botao, confirmar, erro
from ..widgets.campo_dinamico import DataOpcional

CORES_TIPO = ["#1565C0", "#6A1B9A", "#00838F", "#EF6C00", "#2E7D32", "#AD1457", "#4E342E",
              "#546E7A"]


class EventoDialog(DialogoRolavel):
    def __init__(self, ctx, evento_id: int | None = None, data: str | None = None, parent=None):
        self.ctx = ctx
        self.ev = (ctx.agenda.obter(evento_id) if evento_id else
                   Evento(None, "", data or date.today().isoformat()))
        super().__init__("Editar evento" if evento_id else "Novo marco / evento", 560, 600, parent)
        e = self.ev
        g = QGroupBox("Marco / evento")
        f = QFormLayout(g)
        self.titulo = QLineEdit(e.titulo)
        self.titulo.setPlaceholderText("Ex.: Energização do trecho 1, Reunião de liberação…")
        self.tipo = combo_editavel(ctx.listas.sugestoes("tipos_evento"), e.tipo)
        self.data = DataOpcional()
        self.data.definir(e.data)
        self.data_fim = DataOpcional()
        self.data_fim.definir(e.data_fim)
        self.c_hora = QCheckBox("Definir horário")
        self.hora = QTimeEdit()
        self.hora.setDisplayFormat("HH:mm")
        if e.hora:
            from PySide6.QtCore import QTime
            self.hora.setTime(QTime.fromString(e.hora, "HH:mm"))
            self.c_hora.setChecked(True)
        self.hora.setEnabled(self.c_hora.isChecked())
        self.c_hora.toggled.connect(self.hora.setEnabled)
        lh = QHBoxLayout()
        lh.addWidget(self.c_hora)
        lh.addWidget(self.hora)
        lh.addStretch()
        self.resp = combo_editavel(ctx.listas.valores("responsaveis"), e.responsavel)
        self.local = QLineEdit(e.local or "")
        self.torre = QComboBox()
        self.torre.addItem("(nenhuma)", None)
        for t in ctx.torres.listar_resumo():
            self.torre.addItem(t.identificacao, t.id)
        self.torre.setCurrentIndex(max(0, self.torre.findData(e.torre_id)))
        self.desc = QPlainTextEdit(e.descricao or "")
        self.desc.setFixedHeight(100)
        self.concluido = QCheckBox("Concluído / realizado")
        self.concluido.setChecked(e.concluido)
        f.addRow("Título *", self.titulo)
        f.addRow("Tipo", self.tipo)
        f.addRow("Data *", self.data)
        f.addRow("Data final (opcional)", self.data_fim)
        f.addRow("Horário", lh)
        f.addRow("Responsável", self.resp)
        f.addRow("Local", self.local)
        f.addRow("Torre relacionada", self.torre)
        f.addRow("Descrição", self.desc)
        f.addRow("", self.concluido)
        self.corpo.addWidget(g)
        self.corpo.addStretch()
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
        e = self.ev
        e.titulo = self.titulo.text()
        e.tipo = self.tipo.currentText().strip() or None
        e.data = self.data.valor()
        e.data_fim = self.data_fim.valor() or None
        e.hora = self.hora.time().toString("HH:mm") if self.c_hora.isChecked() else None
        e.responsavel = self.resp.currentText().strip() or None
        e.local = self.local.text().strip() or None
        e.torre_id = self.torre.currentData()
        e.descricao = self.desc.toPlainText().strip() or None
        e.concluido = self.concluido.isChecked()
        try:
            self.ctx.agenda.salvar(e)
        except ErroValidacao as ex:
            erro(self, str(ex))
            return
        self.accept()


class AgendaPage(QWidget):
    COLS = ["Data", "Horário", "Evento", "Tipo", "Responsável", "Torre", "Situação"]

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName("Pagina")
        self.ctx = ctx
        self._datas_marcadas: list[QDate] = []

        self.cal = QCalendarWidget()
        self.cal.setGridVisible(True)
        self.cal.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.cal.setMinimumSize(300, 240)
        self.cal.selectionChanged.connect(self._dia_escolhido)
        self.cal.currentPageChanged.connect(lambda *_: self._marcar_calendario())
        self.lbl_dia = QLabel()
        self.lbl_dia.setWordWrap(True)
        self.lbl_dia.setTextFormat(Qt.RichText)
        self.lbl_dia.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        esq = QWidget()
        le = QVBoxLayout(esq)
        le.setContentsMargins(0, 0, 0, 0)
        le.addWidget(self.cal)
        le.addWidget(self.lbl_dia, 1)

        self.f_periodo = QComboBox()
        for rot, v in (("Próximos 30 dias + atrasados", "30"), ("Próximos 90 dias", "90"),
                       ("Mês do calendário", "mes"), ("Todos", "todos"),
                       ("Somente atrasados", "atrasados"), ("Concluídos", "concluidos")):
            self.f_periodo.addItem(rot, v)
        self.f_periodo.currentIndexChanged.connect(self._preencher)
        self.f_tipo = QComboBox()
        self.f_tipo.currentIndexChanged.connect(self._preencher)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar…")
        self.busca.setClearButtonEnabled(True)
        self.busca.textChanged.connect(self._preencher)
        b_novo = botao("Novo marco / evento", primario=True)
        b_novo.clicked.connect(lambda: self._novo())
        requer_edicao(b_novo)
        self.b_ed = botao("Editar")
        self.b_ed.clicked.connect(self._editar)
        self.b_conc = botao("Marcar como concluído")
        self.b_conc.clicked.connect(self._concluir)
        requer_edicao(self.b_conc)
        self.b_exc = botao("Excluir", perigo=True)
        self.b_exc.clicked.connect(self._excluir)
        requer_edicao(self.b_exc)
        barra = LinhaFluxo()
        barra.add(QLabel("Exibir:"), self.f_periodo, QLabel("Tipo:"), self.f_tipo, self.busca,
                  b_novo, self.b_ed, self.b_conc, self.b_exc)

        self.tabela = QTableWidget(0, len(self.COLS))
        self.tabela.setHorizontalHeaderLabels(self.COLS)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.tabela.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tabela.doubleClicked.connect(self._editar)
        self.lbl_total = QLabel()
        self.lbl_total.setProperty("secundario", True)
        dir_ = QWidget()
        ld = QVBoxLayout(dir_)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(barra)
        ld.addWidget(self.tabela, 1)
        ld.addWidget(self.lbl_total)

        sp = QSplitter()
        sp.addWidget(esq)
        sp.addWidget(dir_)
        sp.setStretchFactor(1, 1)
        sp.setSizes([340, 900])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        tit = QLabel("Agenda de marcos e eventos")
        tit.setObjectName("Titulo")
        lay.addWidget(tit)
        lay.addWidget(sp, 1)
        self.eventos: list[Evento] = []

    # ------------------------------------------------------------------
    def recarregar(self):
        self.eventos = self.ctx.agenda.listar()
        atual = self.f_tipo.currentData()
        self.f_tipo.blockSignals(True)
        self.f_tipo.clear()
        self.f_tipo.addItem("Todos", None)
        for t in sorted({e.tipo for e in self.eventos if e.tipo}, key=str.lower):
            self.f_tipo.addItem(t, t)
        self.f_tipo.setCurrentIndex(max(0, self.f_tipo.findData(atual)))
        self.f_tipo.blockSignals(False)
        self._marcar_calendario()
        self._preencher()
        self._dia_escolhido()

    def _cor_tipo(self, tipo: str | None) -> str:
        tipos = sorted({e.tipo for e in self.eventos if e.tipo}, key=str.lower)
        return CORES_TIPO[tipos.index(tipo) % len(CORES_TIPO)] if tipo in tipos else "#1565C0"

    def _marcar_calendario(self):
        for d in self._datas_marcadas:
            self.cal.setDateTextFormat(d, QTextCharFormat())
        self._datas_marcadas = []
        hoje = date.today().isoformat()
        for e in self.eventos:
            ini = date.fromisoformat(e.data[:10])
            fim = date.fromisoformat((e.data_fim or e.data)[:10])
            d = ini
            while d <= fim and (d - ini).days < 370:
                fmt = QTextCharFormat()
                cor = ("#9E9E9E" if e.concluido else "#C62828" if e.atrasado
                       else self._cor_tipo(e.tipo))
                fmt.setBackground(QBrush(QColor(cor).lighter(170)))
                fmt.setForeground(QBrush(QColor(cor).darker(130)))
                fmt.setFontWeight(QFont.Bold)
                fmt.setToolTip(e.titulo)
                qd = QDate.fromString(d.isoformat(), "yyyy-MM-dd")
                self.cal.setDateTextFormat(qd, fmt)
                self._datas_marcadas.append(qd)
                d += timedelta(days=1)
        _ = hoje

    def _filtrados(self) -> list[Evento]:
        modo = self.f_periodo.currentData()
        hoje = date.today()
        tipo = self.f_tipo.currentData()
        txt = self.busca.text().strip().lower()
        res = []
        for e in self.eventos:
            fim = e.data_fim or e.data
            if modo in ("30", "90"):
                lim = (hoje + timedelta(days=int(modo))).isoformat()
                if not (e.atrasado or (not e.concluido and e.data <= lim and fim >= hoje.isoformat())):
                    continue
            elif modo == "mes":
                ini_m = date(self.cal.yearShown(), self.cal.monthShown(), 1)
                fim_m = (ini_m + timedelta(days=32)).replace(day=1) - timedelta(days=1)
                if e.data > fim_m.isoformat() or fim < ini_m.isoformat():
                    continue
            elif modo == "atrasados" and not e.atrasado:
                continue
            elif modo == "concluidos" and not e.concluido:
                continue
            if tipo and e.tipo != tipo:
                continue
            if txt and txt not in " ".join(filter(None, (e.titulo, e.descricao, e.responsavel,
                                                         e.local, e.torre_identificacao))).lower():
                continue
            res.append(e)
        return res

    def _preencher(self, *_):
        itens = self._filtrados()
        self.tabela.setRowCount(len(itens))
        for i, e in enumerate(itens):
            data = formatar_data(e.data) + (f" a {formatar_data(e.data_fim)}" if e.data_fim else "")
            sit = "Concluído" if e.concluido else "Atrasado" if e.atrasado else "Previsto"
            for j, v in enumerate((data, e.hora or "", e.titulo, e.tipo or "", e.responsavel or "",
                                   e.torre_identificacao, sit)):
                it = QTableWidgetItem(v)
                if j == 0:
                    it.setData(Qt.UserRole, e.id)
                if j == 6:
                    it.setForeground(QColor({"Concluído": "#2E7D32", "Atrasado": "#C62828"}
                                            .get(sit, "#1565C0")))
                if j == 3 and e.tipo:
                    it.setForeground(QColor(self._cor_tipo(e.tipo)))
                self.tabela.setItem(i, j, it)
        self.tabela.resizeColumnToContents(0)
        atras = sum(1 for e in self.eventos if e.atrasado)
        self.lbl_total.setText(f"{len(itens)} evento(s) exibido(s) · {len(self.eventos)} no total"
                               + (f" · {atras} atrasado(s)" if atras else ""))

    def _dia_escolhido(self):
        d = self.cal.selectedDate().toString("yyyy-MM-dd")
        do_dia = [e for e in self.eventos if e.data <= d <= (e.data_fim or e.data)]
        cab = f"<b>{formatar_data(d)}</b>"
        if not do_dia:
            self.lbl_dia.setText(cab + "<br><i>Nenhum evento neste dia.</i> "
                                       "Use “Novo marco / evento” para cadastrar.")
            return
        linhas = [f"• {('<s>' if e.concluido else '')}{e.hora + ' ' if e.hora else ''}{e.titulo}"
                  f"{('</s>' if e.concluido else '')}"
                  + (f" <i>({e.tipo})</i>" if e.tipo else "") for e in do_dia]
        self.lbl_dia.setText(cab + "<br>" + "<br>".join(linhas))

    def _id_sel(self) -> int | None:
        linhas = self.tabela.selectionModel().selectedRows()
        if not linhas:
            return None
        return self.tabela.item(linhas[0].row(), 0).data(Qt.UserRole)

    def _novo(self):
        if not pode_editar(self):
            return
        if EventoDialog(self.ctx, data=self.cal.selectedDate().toString("yyyy-MM-dd"),
                        parent=self).exec():
            self.recarregar()

    def _editar(self, *_):
        eid = self._id_sel()
        if eid is None:
            erro(self, "Selecione um evento na lista.")
            return
        if EventoDialog(self.ctx, eid, parent=self).exec():
            self.recarregar()

    def _concluir(self):
        eid = self._id_sel()
        if eid is None or not pode_editar(self):
            return
        ev = self.ctx.agenda.obter(eid)
        self.ctx.agenda.marcar_concluido(eid, not ev.concluido)
        self.recarregar()

    def _excluir(self):
        eid = self._id_sel()
        if eid is None or not pode_editar(self):
            return
        ev = self.ctx.agenda.obter(eid)
        if confirmar(self, f"Excluir o evento “{ev.titulo}”?", perigoso=True):
            self.ctx.agenda.excluir(eid)
            self.recarregar()
