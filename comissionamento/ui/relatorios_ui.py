"""Ações de relatório (PDF / Excel) — permitidas também em modo somente leitura."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QButtonGroup, QDialog, QFormLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QRadioButton, QVBoxLayout)

from ..core.enums import STATUS_PENDENCIA_FECHADOS, StatusPendencia
from ..core.regras import chave_ordenacao_natural
from .dialogs.acesso_dialogs import executar_com_espera
from .mensagens import botao, erro


def _abrir(caminho: Path):
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(caminho)))


def _concluido(parent, titulo: str, arquivos: list[Path]):
    box = QMessageBox(parent)
    box.setWindowTitle(titulo)
    box.setIcon(QMessageBox.Information)
    if len(arquivos) == 1:
        box.setText(f"Arquivo gerado:\n{arquivos[0]}")
    else:
        box.setText(f"{len(arquivos)} arquivos gerados em:\n{arquivos[0].parent}")
    b_abrir = box.addButton("Abrir arquivo" if len(arquivos) == 1 else "Abrir o primeiro",
                            QMessageBox.AcceptRole)
    b_pasta = box.addButton("Abrir pasta", QMessageBox.ActionRole)
    box.addButton("Fechar", QMessageBox.RejectRole)
    box.exec()
    if box.clickedButton() is b_abrir:
        _abrir(arquivos[0])
    elif box.clickedButton() is b_pasta:
        _abrir(arquivos[0].parent)


def gerar_pdf_torre(parent, ctx, torre_id: int):
    from ..services.relatorio_pdf import GeradorRelatorio
    try:
        arq = executar_com_espera("Relatório PDF", "Gerando o relatório PDF da torre…",
                                  lambda: GeradorRelatorio(ctx).gerar_torre(torre_id), parent)
    except Exception as e:  # noqa: BLE001
        erro(parent, f"Não foi possível gerar o PDF:\n{e}")
        return
    _concluido(parent, "Relatório PDF", [arq])


def exportar_excel(parent, ctx):
    from ..services.exportacao_excel import ExportadorExcel
    try:
        arq = executar_com_espera("Exportar para Excel", "Exportando todas as informações para "
                                  "Excel…", lambda: ExportadorExcel(ctx).exportar(), parent)
    except PermissionError:
        erro(parent, "Não foi possível salvar a planilha (arquivo aberto no Excel?).")
        return
    except Exception as e:  # noqa: BLE001
        erro(parent, f"Não foi possível exportar:\n{e}")
        return
    _concluido(parent, "Exportar para Excel", [arq])


class RelatoriosLoteDialog(QDialog):
    """Escolha das torres e do formato (PDF ou Excel) para exportar várias torres de uma vez."""

    def __init__(self, ctx, ids_visiveis: list[int] | None = None, parent=None,
                 formato: str = "pdf"):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Exportar torres em lote (PDF ou Excel)")
        self.setMinimumWidth(520)
        from .layout_util import ajustar_a_tela
        ajustar_a_tela(self, 600, 720)
        torres = ctx.torres.listar_resumo()
        self.todas = [t.id for t in torres]
        abertas = {p.torre_id for p in ctx.pendencias.listar_todas()
                   if StatusPendencia(p.status) not in STATUS_PENDENCIA_FECHADOS}
        self.com_abertas = [t.id for t in torres if t.id in abertas]
        self.visiveis = ids_visiveis or []
        self.ident = {t.id: t.identificacao for t in torres}

        g1 = QGroupBox("Torres")
        l1 = QVBoxLayout(g1)
        self.r_todas = QRadioButton(f"Todas as torres ({len(self.todas)})")
        self.r_abertas = QRadioButton(f"Somente torres com pendências abertas "
                                      f"({len(self.com_abertas)})")
        self.r_visiveis = QRadioButton(f"Torres filtradas na tela principal ({len(self.visiveis)})")
        self.r_faixa = QRadioButton("Faixa:")
        self.de, self.ate = QLineEdit(), QLineEdit()
        self.de.setPlaceholderText("de (ex.: T-001)")
        self.ate.setPlaceholderText("até (ex.: T-050)")
        faixa = QHBoxLayout()
        faixa.addWidget(self.r_faixa)
        faixa.addWidget(self.de)
        faixa.addWidget(self.ate)
        self.r_visiveis.setEnabled(bool(self.visiveis))
        self.r_lista = QRadioButton("Escolher na lista:")
        self.lista = QListWidget()
        self.lista.setMinimumHeight(180)
        for t in torres:
            it = QListWidgetItem(t.identificacao)
            it.setData(Qt.UserRole, t.id)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked)
            self.lista.addItem(it)
        self.lista.itemChanged.connect(lambda *_: (self.r_lista.setChecked(True), self._contar()))
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText("Filtrar a lista…")
        self.filtro.setClearButtonEnabled(True)
        self.filtro.textChanged.connect(self._filtrar)
        b_marcar = botao("Marcar visíveis")
        b_marcar.clicked.connect(lambda: self._marcar(True))
        b_desm = botao("Desmarcar todas")
        b_desm.clicked.connect(lambda: self._marcar(False))
        self.lbl_marcadas = QLabel()
        self.lbl_marcadas.setProperty("secundario", True)
        linha_l = QHBoxLayout()
        linha_l.addWidget(self.r_lista)
        linha_l.addWidget(self.filtro, 1)
        linha_b = QHBoxLayout()
        linha_b.addWidget(b_marcar)
        linha_b.addWidget(b_desm)
        linha_b.addWidget(self.lbl_marcadas, 1)
        grupo = QButtonGroup(self)
        for r in (self.r_todas, self.r_abertas, self.r_visiveis, self.r_faixa, self.r_lista):
            grupo.addButton(r)
        (self.r_visiveis if self.visiveis and len(self.visiveis) < len(self.todas)
         else self.r_todas).setChecked(True)
        l1.addWidget(self.r_todas)
        l1.addWidget(self.r_abertas)
        l1.addWidget(self.r_visiveis)
        l1.addLayout(faixa)
        l1.addLayout(linha_l)
        l1.addWidget(self.lista, 1)
        l1.addLayout(linha_b)

        g2 = QGroupBox("Formato")
        l2 = QVBoxLayout(g2)
        self.r_separados = QRadioButton("PDF — um arquivo por torre (numa subpasta)")
        self.r_unico = QRadioButton("PDF — um único arquivo com todas as torres")
        self.r_excel = QRadioButton("Excel (.xlsx) — uma planilha com todas as informações das "
                                    "torres escolhidas")
        (self.r_excel if formato == "xlsx" else self.r_separados).setChecked(True)
        l2.addWidget(self.r_separados)
        l2.addWidget(self.r_unico)
        l2.addWidget(self.r_excel)

        b_ok = botao("Gerar", primario=True)
        b_ok.clicked.connect(self._ok)
        b_c = botao("Cancelar")
        b_c.clicked.connect(self.reject)
        rod = QHBoxLayout()
        rod.addStretch()
        rod.addWidget(b_c)
        rod.addWidget(b_ok)
        lay = QVBoxLayout(self)
        lay.addWidget(g1, 1)
        lay.addWidget(g2)
        lay.addLayout(rod)
        self.ids: list[int] = []
        self._contar()

    @property
    def formato(self) -> str:
        return "xlsx" if self.r_excel.isChecked() else "pdf_unico" if self.r_unico.isChecked() else "pdf"

    def _filtrar(self, texto):
        t = texto.strip().lower()
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            it.setHidden(bool(t) and t not in it.text().lower())

    def _marcar(self, marcar: bool):
        self.lista.blockSignals(True)
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            if not marcar or not it.isHidden():
                it.setCheckState(Qt.Checked if marcar else Qt.Unchecked)
        self.lista.blockSignals(False)
        if marcar:
            self.r_lista.setChecked(True)
        self._contar()

    def _marcadas(self) -> list[int]:
        return [self.lista.item(i).data(Qt.UserRole) for i in range(self.lista.count())
                if self.lista.item(i).checkState() == Qt.Checked]

    def _contar(self):
        self.lbl_marcadas.setText(f"{len(self._marcadas())} marcada(s)")

    def _ok(self):
        if self.r_todas.isChecked():
            ids = self.todas
        elif self.r_abertas.isChecked():
            ids = self.com_abertas
        elif self.r_visiveis.isChecked():
            ids = self.visiveis
        elif self.r_lista.isChecked():
            ids = self._marcadas()
        else:
            a, b = self.de.text().strip(), self.ate.text().strip()
            if not a or not b:
                erro(self, "Informe a primeira e a última torre da faixa.")
                return
            ka, kb = sorted([chave_ordenacao_natural(a), chave_ordenacao_natural(b)])
            ids = [i for i in self.todas if ka <= chave_ordenacao_natural(self.ident[i]) <= kb]
        if not ids:
            erro(self, "Nenhuma torre selecionada.")
            return
        self.ids = ids
        self.accept()


def gerar_pdfs_varias(parent, ctx, ids_visiveis: list[int] | None = None, formato: str = "pdf"):
    from ..services.relatorio_pdf import GeradorRelatorio
    dlg = RelatoriosLoteDialog(ctx, ids_visiveis, parent, formato)
    if not dlg.exec():
        return
    if dlg.formato == "xlsx":
        from ..services.exportacao_excel import ExportadorExcel
        try:
            arq = executar_com_espera(
                "Exportar para Excel", f"Exportando {len(dlg.ids)} torre(s) para Excel…",
                lambda: ExportadorExcel(ctx).exportar(torre_ids=dlg.ids), parent)
        except PermissionError:
            erro(parent, "Não foi possível salvar a planilha (arquivo aberto no Excel?).")
            return
        except Exception as e:  # noqa: BLE001
            erro(parent, f"Não foi possível exportar:\n{e}")
            return
        _concluido(parent, "Exportar para Excel", [arq])
        return
    unico = dlg.r_unico.isChecked()
    try:
        arquivos = executar_com_espera(
            "Relatórios PDF", f"Gerando relatórios de {len(dlg.ids)} torre(s)…\n"
                              "Isso pode levar alguns minutos quando há muitas fotos.",
            lambda: GeradorRelatorio(ctx).gerar_varias(dlg.ids, unico), parent)
    except Exception as e:  # noqa: BLE001
        erro(parent, f"Não foi possível gerar os PDFs:\n{e}")
        return
    _concluido(parent, "Relatórios PDF", arquivos)
