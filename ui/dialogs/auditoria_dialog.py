"""Auditoria dos dados: lista erros, alertas e sugestões com orientação para corrigir."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QSplitter,
                               QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from ...services.auditoria_service import ALERTA, ERRO, INFO, NIVEIS, AuditoriaService, resumo
from ..layout_util import LinhaFluxo, ajustar_a_tela
from ..mensagens import botao, erro

CORES = {ERRO: "#C62828", ALERTA: "#EF6C00", INFO: "#1565C0"}


class AuditoriaDialog(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.alterou = False
        self.setWindowTitle("Auditoria dos dados")
        self.setSizeGripEnabled(True)
        ajustar_a_tela(self, 1080, 720)
        self.lbl = QLabel()
        self.lbl.setTextFormat(Qt.RichText)
        self.lbl.setWordWrap(True)
        self.f_nivel = QComboBox()
        self.f_nivel.addItem("Todos os níveis", None)
        for k, r in NIVEIS.items():
            self.f_nivel.addItem(r, k)
        self.f_area = QComboBox()
        self.f_nivel.currentIndexChanged.connect(self._preencher)
        self.f_area.currentIndexChanged.connect(self._preencher)
        b_rodar = botao("Executar novamente")
        b_rodar.clicked.connect(self.executar)
        b_xls = botao("Exportar lista (Excel)")
        b_xls.clicked.connect(self._exportar)
        barra = LinhaFluxo()
        barra.add(QLabel("Mostrar:"), self.f_nivel, QLabel("Área:"), self.f_area, b_rodar, b_xls)

        self.arvore = QTreeWidget()
        self.arvore.setHeaderLabels(["Problema / item", "Qtd."])
        self.arvore.setColumnWidth(0, 430)
        self.arvore.currentItemChanged.connect(self._mostrar)
        self.arvore.itemDoubleClicked.connect(lambda *_: self._abrir())
        self.detalhe = QTextBrowser()
        self.b_abrir = botao("Abrir para corrigir", primario=True)
        self.b_abrir.clicked.connect(self._abrir)
        dir_ = QWidget()
        ld = QVBoxLayout(dir_)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.detalhe, 1)
        ld.addWidget(self.b_abrir)
        sp = QSplitter()
        sp.addWidget(self.arvore)
        sp.addWidget(dir_)
        sp.setSizes([600, 420])
        b_f = botao("Fechar")
        b_f.clicked.connect(self.accept)
        rod = QHBoxLayout()
        dica = QLabel("Erros: dados contraditórios ou inválidos · Atenção: cadastro incompleto que "
                      "afeta alertas/indicadores · Sugestões: informações que melhoram os relatórios.")
        dica.setProperty("secundario", True)
        dica.setWordWrap(True)
        rod.addWidget(dica, 1)
        rod.addWidget(b_f)
        lay = QVBoxLayout(self)
        lay.addWidget(self.lbl)
        lay.addWidget(barra)
        lay.addWidget(sp, 1)
        lay.addLayout(rod)
        self.achados = []
        self.executar()

    def executar(self):
        self.achados = AuditoriaService(self.ctx).executar()
        r = resumo(self.achados)
        self.lbl.setText(
            f"<b style='font-size:12pt'>Auditoria concluída às {datetime.now():%H:%M}</b> — "
            f"<span style='color:{CORES[ERRO]}'><b>{r[ERRO]}</b> erro(s)</span> · "
            f"<span style='color:{CORES[ALERTA]}'><b>{r[ALERTA]}</b> ponto(s) de atenção</span> · "
            f"<span style='color:{CORES[INFO]}'><b>{r[INFO]}</b> sugestão(ões)</span>"
            + ("" if self.achados else " — <b style='color:#2E7D32'>nenhum problema encontrado.</b>"))
        atual = self.f_area.currentData()
        self.f_area.blockSignals(True)
        self.f_area.clear()
        self.f_area.addItem("Todas", None)
        for a in sorted({a.area for a in self.achados}):
            self.f_area.addItem(a, a)
        self.f_area.setCurrentIndex(max(0, self.f_area.findData(atual)))
        self.f_area.blockSignals(False)
        self._preencher()

    def _preencher(self, *_):
        nivel, area = self.f_nivel.currentData(), self.f_area.currentData()
        self.arvore.clear()
        grupos: dict[tuple, list] = {}
        for a in self.achados:
            if (nivel and a.nivel != nivel) or (area and a.area != area):
                continue
            grupos.setdefault((a.nivel, a.area, a.regra), []).append(a)
        for (nv, ar, regra), itens in grupos.items():
            g = QTreeWidgetItem([f"{NIVEIS[nv]} · {ar}: {regra}", str(len(itens))])
            g.setForeground(0, QBrush(QColor(CORES[nv])))
            f = g.font(0)
            f.setBold(True)
            g.setFont(0, f)
            g.setData(0, Qt.UserRole, None)
            for a in itens:
                it = QTreeWidgetItem([a.item, ""])
                it.setData(0, Qt.UserRole, a)
                it.setToolTip(0, a.detalhe)
                g.addChild(it)
            self.arvore.addTopLevelItem(g)
            g.setExpanded(len(grupos) <= 6 and len(itens) <= 15)
        if self.arvore.topLevelItemCount():
            self.arvore.setCurrentItem(self.arvore.topLevelItem(0))
        else:
            self.detalhe.setHtml("<p>Nada a mostrar com os filtros atuais.</p>")

    def _atual(self):
        it = self.arvore.currentItem()
        if it is None:
            return None
        a = it.data(0, Qt.UserRole)
        if a is None and it.childCount():
            a = it.child(0).data(0, Qt.UserRole)
        return a

    def _mostrar(self, *_):
        it = self.arvore.currentItem()
        a = self._atual()
        if a is None:
            self.b_abrir.setEnabled(False)
            return
        if it.data(0, Qt.UserRole) is None:
            self.detalhe.setHtml(f"<h3 style='color:{CORES[a.nivel]}'>{a.regra}</h3>"
                                 f"<p>{it.childCount()} ocorrência(s). Selecione um item à "
                                 f"esquerda.</p><p><b>Como corrigir:</b> {a.como_corrigir}</p>")
            self.b_abrir.setEnabled(False)
            return
        self.detalhe.setHtml(f"<h3 style='color:{CORES[a.nivel]}'>{NIVEIS[a.nivel]}: {a.regra}</h3>"
                             f"<p><b>Onde:</b> {a.area} — {a.item}</p><p>{a.detalhe}</p>"
                             f"<p><b>Como corrigir:</b> {a.como_corrigir}</p>")
        self.b_abrir.setEnabled(a.ref is not None)

    def _abrir(self):
        a = self._atual()
        it = self.arvore.currentItem()
        if a is None or a.ref is None or it is None or it.data(0, Qt.UserRole) is None:
            return
        tipo, *ids = a.ref
        ctx, dlg = self.ctx, None
        if tipo == "TORRE":
            from .torre_resumo_dialog import TorreResumoDialog
            dlg = TorreResumoDialog(ctx, ids[0], self)
        elif tipo == "PENDENCIA":
            from .pendencia_form_dialog import PendenciaFormDialog
            from .torre_resumo_dialog import TorreResumoDialog
            if ctx.somente_leitura:
                dlg = TorreResumoDialog(ctx, ids[0], self)
            else:
                dlg = PendenciaFormDialog(ctx, ids[0], ids[1], self)
        elif tipo == "PROGRAMACAO":
            from .programacao_dialogs import ProgramacaoFormDialog
            dlg = ProgramacaoFormDialog(ctx, ids[0], parent=self)
        elif tipo == "EQUIPAMENTO":
            from ..pages.equipamentos_page import EquipamentoDialog
            dlg = EquipamentoDialog(ctx, ids[0], parent=self)
        elif tipo == "EVENTO":
            from ..pages.agenda_page import EventoDialog
            dlg = EventoDialog(ctx, ids[0], parent=self)
        if dlg is None:
            return
        dlg.exec()
        self.alterou = True
        self.executar()

    def _exportar(self):
        from openpyxl import Workbook
        from openpyxl.styles import Font
        padrao = str(self.ctx.paths.exportacoes / f"Auditoria_{datetime.now():%Y%m%d-%H%M}.xlsx")
        arq, _ = QFileDialog.getSaveFileName(self, "Exportar auditoria", padrao, "Excel (*.xlsx)")
        if not arq:
            return
        wb = Workbook()
        ws = wb.active
        ws.title = "Auditoria"
        ws.append(["Nível", "Área", "Problema", "Onde", "Detalhe", "Como corrigir"])
        for c in ws[1]:
            c.font = Font(bold=True)
        for a in self.achados:
            ws.append([NIVEIS[a.nivel], a.area, a.regra, a.item, a.detalhe, a.como_corrigir])
        for col, w in zip("ABCDEF", (10, 14, 34, 26, 70, 60)):
            ws.column_dimensions[col].width = w
        ws.auto_filter.ref = ws.dimensions
        ws.freeze_panes = "A2"
        try:
            wb.save(arq)
        except PermissionError:
            erro(self, "Não foi possível salvar (arquivo aberto no Excel?).")
            return
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(arq))
