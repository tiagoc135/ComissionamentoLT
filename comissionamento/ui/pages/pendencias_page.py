"""Aba Pendências: lista geral de todas as torres, com busca e filtros."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHeaderView, QLabel, QLineEdit,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ...core import tipos_pendencia as tp
from ...core.enums import Classificacao, SituacaoPrazo, StatusPendencia
from ...core.regras import dias_para_prazo, formatar_data, normalizar_busca
from ..layout_util import LinhaFluxo
from ..widgets.pendencia_card import CORES_PRAZO

COLUNAS = ["Torre", "Nº", "Título", "Classificação", "Gravidade", "Status", "Identificada em",
           "Identificada por", "Responsável", "Prazo", "Situação do prazo", "Anexos", "Soluções"]


class _Item(QTableWidgetItem):
    """Ordena pelo valor guardado em UserRole (datas ISO, números)."""

    def __lt__(self, outro):
        a, b = self.data(Qt.UserRole), outro.data(Qt.UserRole)
        if a is not None and b is not None and type(a) is type(b):
            return a < b
        # não chamar super().__lt__ (no PySide6 pode recursar e derrubar o programa)
        return self.text().casefold() < outro.text().casefold()


class PendenciasPage(QWidget):
    abrir_torre = Signal(int)

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName("Pagina")
        self.ctx = ctx

        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar torre, título, responsável…")
        self.busca.setClearButtonEnabled(True)
        self.busca.setMinimumWidth(240)
        self.f_cls = QComboBox()
        self.f_cls.addItem("Todas as classificações", None)
        for v, r in [(t.id, t.nome) for t in tp.listar()]:
            self.f_cls.addItem(r, v)
        self.f_status = QComboBox()
        self.f_status.addItem("Abertas (não encerradas)", "ABERTAS")
        self.f_status.addItem("Todos os status", None)
        for v, r in StatusPendencia.choices():
            self.f_status.addItem(r, v)
        self.f_prazo = QComboBox()
        self.f_prazo.addItem("Qualquer prazo", None)
        for s in (SituacaoPrazo.VENCIDA, SituacaoPrazo.A_VENCER, SituacaoPrazo.NO_PRAZO,
                  SituacaoPrazo.SEM_PRAZO):
            self.f_prazo.addItem(s.label, s.value)
        self.lbl = QLabel()
        self.lbl.setProperty("secundario", True)

        from ..widgets.filtro_torres import FiltroTrechoSigla
        self.f_torre = FiltroTrechoSigla(self)
        self.f_torre.mudou.connect(self._preencher)
        barra = LinhaFluxo()
        barra.add(self.busca, self.f_cls, self.f_status, self.f_prazo, *self.f_torre.widgets(),
                  self.lbl)

        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setSortingEnabled(True)
        self.tabela.setWordWrap(False)
        h = self.tabela.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        h.setMinimumSectionSize(50)
        self.tabela.doubleClicked.connect(self._abrir)
        dica = QLabel("Duplo clique abre o resumo da torre, onde é possível editar a pendência "
                      "e cadastrar a solução.")
        dica.setProperty("secundario", True)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 8)
        lay.addWidget(barra)
        lay.addWidget(self.tabela, 1)
        lay.addWidget(dica)

        for w in (self.f_cls, self.f_status, self.f_prazo):
            w.currentIndexChanged.connect(self._preencher)
        self.busca.textChanged.connect(self._preencher)
        self._todas = []

    def recarregar(self):
        self._todas = self.ctx.pendencias.listar_todas()
        self.f_torre.atualizar(self.ctx)
        self._preencher()

    def filtrar_prazo(self, situacao: str | None):
        """Usado pela central de notificações / dashboard."""
        self.f_status.setCurrentIndex(0)
        self.f_prazo.setCurrentIndex(max(0, self.f_prazo.findData(situacao)))

    def _preencher(self, *_):
        termos = normalizar_busca(self.busca.text()).split()
        cls, st, pr = self.f_cls.currentData(), self.f_status.currentData(), self.f_prazo.currentData()
        sinal = self.ctx.config.obter("sinalizacao")
        linhas = []
        for p in self._todas:
            sit = self.ctx.pendencias.situacao(p)
            if cls and p.classificacao != cls:
                continue
            if not self.f_torre.aceita(p.torre_id):
                continue
            if st == "ABERTAS" and sit == SituacaoPrazo.FECHADA:
                continue
            if st and st != "ABERTAS" and p.status != st:
                continue
            if pr and sit.value != pr:
                continue
            if termos:
                alvo = normalizar_busca(" ".join(filter(None, [
                    p.torre_identificacao, p.titulo, p.descricao, p.responsavel,
                    p.identificado_por, p.categoria, p.local, p.codigo, p.gravidade])))
                if not all(t in alvo for t in termos):
                    continue
            linhas.append((p, sit))

        self.tabela.setSortingEnabled(False)
        self.tabela.setRowCount(len(linhas))
        for i, (p, sit) in enumerate(linhas):
            dias = dias_para_prazo(p.data_prevista_resolucao)
            txt_sit = sit.label
            if sit in (SituacaoPrazo.VENCIDA, SituacaoPrazo.A_VENCER) and dias is not None:
                txt_sit = f"Vencida há {-dias} d" if dias < 0 else f"Vence em {dias} d"
            valores = [
                (p.torre_identificacao, None), (p.codigo, p.numero), (p.titulo, None),
                (tp.rotulo(p.classificacao), None), (p.gravidade or "", None),
                (StatusPendencia(p.status).label, None),
                (formatar_data(p.data_identificacao), p.data_identificacao or ""),
                (p.identificado_por or "", None), (p.responsavel or "", None),
                (formatar_data(p.data_prevista_resolucao), p.data_prevista_resolucao or "9999"),
                (txt_sit, dias if dias is not None and sit != SituacaoPrazo.FECHADA else 99999),
                (str(p.qtd_anexos), p.qtd_anexos), (str(p.qtd_solucoes), p.qtd_solucoes)]
            for j, (texto, chave) in enumerate(valores):
                it = _Item(texto)
                if chave is not None:
                    it.setData(Qt.UserRole, chave)
                if j == 0:
                    it.setData(Qt.UserRole + 1, p.torre_id)
                if j == 3:
                    it.setForeground(QColor(sinal.get(p.classificacao, {}).get("cor", "#000")))
                if j == 10:
                    it.setForeground(QColor(CORES_PRAZO[sit.value]))
                if j in (1, 11, 12):
                    it.setTextAlignment(Qt.AlignCenter)
                self.tabela.setItem(i, j, it)
        self.tabela.setSortingEnabled(True)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.lbl.setText(f"{len(linhas)} de {len(self._todas)} pendências")

    def _abrir(self, index):
        it = self.tabela.item(index.row(), 0)
        if it:
            self.abrir_torre.emit(it.data(Qt.UserRole + 1))
