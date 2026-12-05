"""Diálogos da programação: item individual e programação em lote."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit)

from ...core import tipos_pendencia as tp
from ...core.enums import StatusProgramacao
from ...core.regras import chave_ordenacao_natural
from ...services.erros import ErroValidacao
from ...services.programacao_service import Programacao
from ..layout_util import DialogoRolavel, LinhaFluxo
from ..mensagens import botao, confirmar, erro, info
from ..widgets.campo_dinamico import DataOpcional, HoraOpcional
from .pendencia_form_dialog import combo_editavel
from ..edicao import requer_edicao


def _responsaveis(ctx) -> list[str]:
    usados = [r[0] for r in ctx.db.query(
        "SELECT DISTINCT responsavel FROM programacao WHERE COALESCE(responsavel,'')<>'' "
        "ORDER BY responsavel")]
    return ctx.listas.sugestoes("equipes", ctx.listas.valores("responsaveis") + usados)


class ProgramacaoFormDialog(DialogoRolavel):
    def __init__(self, ctx, programacao_id: int | None = None, torre_id: int | None = None,
                 fase: str | None = None, data: str | None = None, parent=None):
        self.ctx = ctx
        self.item = (ctx.programacao.obter(programacao_id) if programacao_id else
                     Programacao(None, torre_id or 0, fase or ctx.fases.ids()[0],
                                 data_prevista=data or date.today().isoformat()))
        super().__init__("Editar programação" if programacao_id else "Programar fase",
                         560, 560, parent)
        it = self.item

        g = QGroupBox("Programação da fase")
        f = QFormLayout(g)
        self.torre = QComboBox()
        self.torre.setEditable(True)
        self.torre.setInsertPolicy(QComboBox.NoInsert)
        for t in ctx.torres.listar_resumo():
            self.torre.addItem(t.identificacao, t.id)
        if it.torre_id:
            self.torre.setCurrentIndex(self.torre.findData(it.torre_id))
        self.torre.completer().setFilterMode(Qt.MatchContains)
        self.fase = QComboBox()
        for fa in ctx.fases.listar():
            self.fase.addItem(f"{fa.ordem}. {fa.nome}", fa.id)
        self.fase.setCurrentIndex(max(0, self.fase.findData(it.fase)))
        self.status = QComboBox()
        for s in (StatusProgramacao.PROGRAMADA, StatusProgramacao.EXECUTADA,
                  StatusProgramacao.CANCELADA):
            self.status.addItem(s.label, s.value)
        self.status.setCurrentIndex(self.status.findData(it.status))
        self.prevista = DataOpcional()
        self.prevista.definir(it.data_prevista)
        self.hora = HoraOpcional()
        self.hora.definir(it.hora)
        self.execucao = DataOpcional()
        self.execucao.definir(it.data_execucao)
        self.resp = combo_editavel(_responsaveis(ctx), it.responsavel)
        self.obs = QPlainTextEdit(it.observacoes or "")
        self.obs.setFixedHeight(80)
        f.addRow("Torre *", self.torre)
        f.addRow("Fase *", self.fase)
        f.addRow("Situação", self.status)
        f.addRow("Data programada", self.prevista)
        f.addRow("Horário", self.hora)
        f.addRow("Data de execução", self.execucao)
        f.addRow("Responsável / equipe", self.resp)
        f.addRow("Observações", self.obs)
        self.corpo.addWidget(g)
        self.aviso = QLabel()
        self.aviso.setWordWrap(True)
        self.aviso.setStyleSheet("color:#C62828;")
        self.corpo.addWidget(self.aviso)
        self.corpo.addStretch()
        self.status.currentIndexChanged.connect(self._status_mudou)
        self.torre.currentIndexChanged.connect(self._checar_impeditivas)
        self.fase.currentIndexChanged.connect(self._checar_impeditivas)

        b_c = botao("Cancelar")
        b_c.clicked.connect(self.reject)
        b_s = botao("Salvar", primario=True)
        b_s.setDefault(True)
        b_s.clicked.connect(self._salvar)
        requer_edicao(b_s)
        self.rodape.addStretch()
        self.rodape.addWidget(b_c)
        self.rodape.addWidget(b_s)
        self._status_mudou()

    def _status_mudou(self):
        executada = self.status.currentData() == StatusProgramacao.EXECUTADA.value
        self.execucao.setEnabled(executada)
        if executada and not self.execucao.valor():
            self.execucao.definir(date.today().isoformat())
        self._checar_impeditivas()

    def _impeditivas_abertas(self) -> int:
        tid = self.torre.currentData()
        if not tid:
            return 0
        return sum(1 for p in self.ctx.pendencias.listar_por_torre(tid)
                   if tp.impeditiva(p.classificacao) and p.status not in ("SANADA", "CANCELADA"))

    def _checar_impeditivas(self):
        avisos = []
        n = self._impeditivas_abertas()
        if n:
            avisos.append(f"Esta torre tem {n} pendência(s) impeditiva(s) aberta(s).")
        tid = self.torre.currentData()
        if tid and self.status.currentData() == StatusProgramacao.EXECUTADA.value:
            antes = self.ctx.programacao.fases_anteriores_pendentes(tid, self.fase.currentData())
            if antes:
                avisos.append("Fases anteriores ainda não executadas nesta torre: "
                              + ", ".join(antes) + ".")
        self.aviso.setText("\n".join(avisos))

    def _salvar(self):
        it = self.item
        if self.torre.currentData() is None or self.torre.findText(self.torre.currentText()) < 0:
            erro(self, "Escolha uma torre da lista.")
            return
        it.torre_id = self.torre.currentData()
        it.fase = self.fase.currentData()
        it.status = self.status.currentData()
        it.data_prevista = self.prevista.valor() or None
        it.hora = self.hora.valor()
        it.data_execucao = self.execucao.valor() if self.execucao.isEnabled() else None
        it.data_execucao = it.data_execucao or None
        it.responsavel = self.resp.currentText().strip() or None
        it.observacoes = self.obs.toPlainText().strip() or None
        if it.status == "EXECUTADA" and self.aviso.text() and not confirmar(
                self, self.aviso.text() + "\n\nRegistrar como executada mesmo assim?",
                "Atenção", perigoso=True):
            return
        try:
            self.ctx.programacao.salvar(it)
        except ErroValidacao as e:
            erro(self, str(e))
            return
        self.accept()


class ProgramacaoLoteDialog(DialogoRolavel):
    """Programa a mesma fase e data para várias torres de uma vez."""

    def __init__(self, ctx, data: str | None = None, parent=None):
        super().__init__("Programar torres em lote", 640, 720, parent)
        self.ctx = ctx
        g = QGroupBox("Fase e data")
        f = QFormLayout(g)
        self.fase = QComboBox()
        for fa in ctx.fases.listar():
            self.fase.addItem(f"{fa.ordem}. {fa.nome}", fa.id)
        self.data = DataOpcional()
        self.data.definir(data or date.today().isoformat())
        self.hora = HoraOpcional()
        self.resp = combo_editavel(_responsaveis(ctx))
        self.atualizar = QCheckBox("Reprogramar torres que já têm essa fase programada "
                                   "(as já executadas não mudam)")
        f.addRow("Fase *", self.fase)
        f.addRow("Data programada *", self.data)
        f.addRow("Horário", self.hora)
        f.addRow("Responsável / equipe", self.resp)
        f.addRow("", self.atualizar)
        self.corpo.addWidget(g)

        g2 = QGroupBox("Torres")
        from PySide6.QtWidgets import QVBoxLayout
        l2 = QVBoxLayout(g2)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Filtrar lista (ex.: T-01, Trecho 2)…")
        self.busca.textChanged.connect(self._filtrar)
        self.de, self.ate = QLineEdit(), QLineEdit()
        self.de.setPlaceholderText("de (ex.: T-001)")
        self.ate.setPlaceholderText("até (ex.: T-050)")
        b_faixa = botao("Marcar faixa")
        b_faixa.clicked.connect(self._marcar_faixa)
        b_todas = botao("Marcar visíveis")
        b_todas.clicked.connect(lambda: self._marcar_visiveis(True))
        b_nenhuma = botao("Desmarcar visíveis")
        b_nenhuma.clicked.connect(lambda: self._marcar_visiveis(False))
        linha = LinhaFluxo(espaco=6)
        linha.add(self.de, self.ate, b_faixa, b_todas, b_nenhuma)
        self.lista = QListWidget()
        self.lista.setMinimumHeight(240)
        trecho = next((c for c in ctx.campos.listar() if c.chave == "trecho"), None)
        for t in ctx.torres.listar_resumo():
            extra = t.valores.get(trecho.id, "") if trecho else ""
            item = QListWidgetItem(f"{t.identificacao}" + (f"  —  {extra}" if extra else ""))
            item.setData(Qt.UserRole, t.id)
            item.setData(Qt.UserRole + 1, t.identificacao)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            self.lista.addItem(item)
        self.lista.itemChanged.connect(self._contar)
        self.lbl = QLabel()
        self.lbl.setProperty("secundario", True)
        l2.addWidget(self.busca)
        l2.addWidget(linha)
        l2.addWidget(self.lista, 1)
        l2.addWidget(self.lbl)
        self.corpo.addWidget(g2, 1)

        b_c = botao("Cancelar")
        b_c.clicked.connect(self.reject)
        b_s = botao("Programar", primario=True)
        b_s.clicked.connect(self._salvar)
        requer_edicao(b_s)
        self.rodape.addStretch()
        self.rodape.addWidget(b_c)
        self.rodape.addWidget(b_s)
        self._contar()

    def _filtrar(self, texto):
        t = texto.lower()
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            it.setHidden(t not in it.text().lower())

    def _marcar_visiveis(self, marcar: bool):
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            if not it.isHidden():
                it.setCheckState(Qt.Checked if marcar else Qt.Unchecked)

    def _marcar_faixa(self):
        a, b = self.de.text().strip(), self.ate.text().strip()
        if not a or not b:
            erro(self, "Informe a primeira e a última torre da faixa.")
            return
        ka, kb = sorted([chave_ordenacao_natural(a), chave_ordenacao_natural(b)])
        n = 0
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            k = chave_ordenacao_natural(it.data(Qt.UserRole + 1))
            if ka <= k <= kb:
                it.setCheckState(Qt.Checked)
                n += 1
        if not n:
            erro(self, "Nenhuma torre encontrada nessa faixa.")

    def _marcadas(self) -> list[int]:
        return [self.lista.item(i).data(Qt.UserRole) for i in range(self.lista.count())
                if self.lista.item(i).checkState() == Qt.Checked]

    def _contar(self, *_):
        self.lbl.setText(f"{len(self._marcadas())} torre(s) marcada(s)")

    def _salvar(self):
        ids = self._marcadas()
        if not ids:
            erro(self, "Marque pelo menos uma torre.")
            return
        try:
            c, a, i = self.ctx.programacao.programar_lote(
                ids, self.fase.currentData(), self.data.valor(),
                self.resp.currentText().strip() or None, self.atualizar.isChecked(),
                hora=self.hora.valor())
        except ErroValidacao as e:
            erro(self, str(e))
            return
        msg = f"{c} programação(ões) criada(s)."
        if a:
            msg += f"\n{a} reprogramada(s)."
        if i:
            msg += f"\n{i} ignorada(s) (já programadas ou executadas)."
        info(self, msg)
        self.accept()


class EdicaoLoteDialog(DialogoRolavel):
    """Altera vários itens da programação de uma vez (só os campos marcados)."""

    def __init__(self, ctx, ids: list[int], parent=None):
        super().__init__(f"Editar {len(ids)} programação(ões) em lote", 560, 520, parent)
        self.ctx, self.ids = ctx, ids
        from PySide6.QtWidgets import QGridLayout
        g = QGroupBox("Marque o que deve ser alterado em todas as selecionadas")
        grade = QGridLayout(g)
        self.c_prev, self.c_exec, self.c_status, self.c_resp, self.c_obs, self.c_hora = (
            QCheckBox("Data programada"), QCheckBox("Data de execução"), QCheckBox("Situação"),
            QCheckBox("Responsável / equipe"), QCheckBox("Observações"), QCheckBox("Horário"))
        from PySide6.QtCore import QTime
        from PySide6.QtWidgets import QTimeEdit
        self.hora = QTimeEdit(QTime(8, 0))
        self.hora.setDisplayFormat("HH:mm")
        self.c_sem_hora = QCheckBox("sem horário (limpar)")
        self.prev, self.exec_ = DataOpcional(), DataOpcional()
        self.prev.definir(date.today().isoformat())
        self.exec_.definir(date.today().isoformat())
        self.status = QComboBox()
        for st in (StatusProgramacao.PROGRAMADA, StatusProgramacao.EXECUTADA,
                   StatusProgramacao.CANCELADA):
            self.status.addItem(st.label, st.value)
        self.resp = combo_editavel(_responsaveis(ctx))
        self.obs = QLineEdit()
        for i, (c, w) in enumerate(((self.c_prev, self.prev), (self.c_exec, self.exec_),
                                    (self.c_status, self.status), (self.c_resp, self.resp),
                                    (self.c_obs, self.obs), (self.c_hora, self.hora))):
            w.setEnabled(False)
            c.toggled.connect(w.setEnabled)
            grade.addWidget(c, i, 0)
            grade.addWidget(w, i, 1)
        self.c_sem_hora.setEnabled(False)
        self.c_hora.toggled.connect(self.c_sem_hora.setEnabled)
        self.c_sem_hora.toggled.connect(lambda c: self.hora.setEnabled(not c))
        grade.addWidget(self.c_sem_hora, 5, 2)
        dica = QLabel("Dica: marcar “Data de execução” já registra a fase como executada. "
                      "Deixe a data vazia para desfazer a execução.")
        dica.setWordWrap(True)
        dica.setProperty("secundario", True)
        self.corpo.addWidget(g)
        self.corpo.addWidget(dica)
        self.corpo.addStretch()
        b_c = botao("Cancelar")
        b_c.clicked.connect(self.reject)
        b_s = botao("Aplicar", primario=True)
        b_s.clicked.connect(self._aplicar)
        requer_edicao(b_s)
        self.rodape.addStretch()
        self.rodape.addWidget(b_c)
        self.rodape.addWidget(b_s)

    def _aplicar(self):
        from ...services.programacao_service import MANTER
        kw = {}
        if self.c_prev.isChecked():
            kw["data_prevista"] = self.prev.valor()
        if self.c_exec.isChecked():
            kw["data_execucao"] = self.exec_.valor()
        if self.c_status.isChecked():
            kw["status"] = self.status.currentData()
        if self.c_resp.isChecked():
            kw["responsavel"] = self.resp.currentText().strip()
        if self.c_obs.isChecked():
            kw["observacoes"] = self.obs.text().strip()
        if self.c_hora.isChecked():
            kw["hora"] = None if self.c_sem_hora.isChecked() else self.hora.time().toString("HH:mm")
        if not kw:
            erro(self, "Marque pelo menos um campo para alterar.")
            return
        try:
            n = self.ctx.programacao.editar_lote(self.ids, **kw)
        except ErroValidacao as e:
            erro(self, str(e))
            return
        info(self, f"{n} programação(ões) alterada(s).")
        self.accept()


class PeriodoDialog(DialogoRolavel):
    """Escolha de período e fases (compartilhar / exportar a programação)."""

    def __init__(self, ctx, titulo: str, de: str | None = None, parent=None):
        super().__init__(titulo, 460, 460, parent)
        from datetime import timedelta
        self.ctx = ctx
        g = QGroupBox("Período")
        f = QFormLayout(g)
        hoje = date.fromisoformat(de) if de else date.today()
        self.de, self.ate = DataOpcional(), DataOpcional()
        self.de.definir(hoje.isoformat())
        self.ate.definir((hoje + timedelta(days=6)).isoformat())
        atalhos = LinhaFluxo(espaco=6)
        for rot, a, b in (("Hoje", 0, 0), ("Amanhã", 1, 1), ("Próximos 7 dias", 0, 6),
                          ("Próximos 15 dias", 0, 14)):
            bt = botao(rot)
            bt.clicked.connect(lambda _=False, a=a, b=b: (
                self.de.definir((date.today() + timedelta(days=a)).isoformat()),
                self.ate.definir((date.today() + timedelta(days=b)).isoformat())))
            atalhos.add(bt)
        f.addRow("De", self.de)
        f.addRow("Até", self.ate)
        f.addRow("", atalhos)
        g2 = QGroupBox("Fases")
        from PySide6.QtWidgets import QVBoxLayout as _V
        l2 = _V(g2)
        self.checks = {}
        for fa in ctx.fases.listar():
            c = QCheckBox(f"{fa.ordem}. {fa.nome}")
            c.setChecked(True)
            self.checks[fa.id] = c
            l2.addWidget(c)
        self.corpo.addWidget(g)
        self.corpo.addWidget(g2)
        self.corpo.addStretch()
        b_c = botao("Cancelar")
        b_c.clicked.connect(self.reject)
        b_ok = botao("Continuar", primario=True)
        b_ok.clicked.connect(self._ok)
        self.rodape.addStretch()
        self.rodape.addWidget(b_c)
        self.rodape.addWidget(b_ok)

    def _ok(self):
        if not self.de.valor() or not self.ate.valor() or self.ate.valor() < self.de.valor():
            erro(self, "Informe um período válido.")
            return
        if not self.fases():
            erro(self, "Escolha pelo menos uma fase.")
            return
        self.accept()

    def periodo(self) -> tuple[str, str]:
        return self.de.valor(), self.ate.valor()

    def fases(self) -> list[str]:
        return [fid for fid, c in self.checks.items() if c.isChecked()]
