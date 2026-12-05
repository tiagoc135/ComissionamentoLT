"""Diário / Semanário / Mês: resumo na tela, com PDF e WhatsApp."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (QButtonGroup, QDateEdit, QDialog, QHBoxLayout, QLabel,
                               QRadioButton, QTextBrowser, QVBoxLayout)

from ...services import resumo_periodico as rp
from ..layout_util import LinhaFluxo, ajustar_a_tela
from ..mensagens import botao, erro


class ResumoPeriodoDialog(QDialog):
    def __init__(self, ctx, tipo: str = "DIA", parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setSizeGripEnabled(True)
        ajustar_a_tela(self, 920, 760)
        self.radios = {}
        grupo = QButtonGroup(self)
        linha = LinhaFluxo()
        for k, rot in rp.PERIODOS.items():
            r = QRadioButton(rot)
            grupo.addButton(r)
            self.radios[k] = r
            r.toggled.connect(lambda c, k=k: c and self._gerar())
            linha.add(r)
        self.data = QDateEdit(QDate.currentDate())
        self.data.setCalendarPopup(True)
        self.data.setDisplayFormat("dd/MM/yyyy")
        self.data.dateChanged.connect(lambda *_: self._gerar())
        b_ant, b_hoje, b_prox = botao("◀"), botao("Hoje"), botao("▶")
        b_ant.setToolTip("Período anterior")
        b_prox.setToolTip("Próximo período")
        b_ant.clicked.connect(lambda: self._mover(-1))
        b_prox.clicked.connect(lambda: self._mover(1))
        b_hoje.clicked.connect(lambda: self.data.setDate(QDate.currentDate()))
        linha.add(QLabel("   Data de referência:"), b_ant, self.data, b_prox, b_hoje)
        self.texto = QTextBrowser()
        self.texto.setOpenExternalLinks(False)
        b_zap = botao("Compartilhar no WhatsApp")
        b_zap.clicked.connect(self._whatsapp)
        b_pdf = botao("Gerar PDF")
        b_pdf.clicked.connect(self._pdf)
        b_f = botao("Fechar")
        b_f.clicked.connect(self.accept)
        rod = QHBoxLayout()
        dica = QLabel("Os dados vêm do projeto aberto; as notificações são as deste computador.")
        dica.setProperty("secundario", True)
        rod.addWidget(dica, 1)
        for b in (b_zap, b_pdf, b_f):
            rod.addWidget(b)
        lay = QVBoxLayout(self)
        lay.addWidget(linha)
        lay.addWidget(self.texto, 1)
        lay.addLayout(rod)
        self.r = None
        self.radios.get(tipo, self.radios["DIA"]).setChecked(True)

    @property
    def tipo(self) -> str:
        return next(k for k, r in self.radios.items() if r.isChecked())

    def _ref(self) -> date:
        return date.fromisoformat(self.data.date().toString("yyyy-MM-dd"))

    def _mover(self, n: int):
        ref = self._ref()
        if self.tipo == "DIA":
            ref += timedelta(days=n)
        elif self.tipo == "SEMANA":
            ref += timedelta(days=7 * n)
        else:
            m = ref.month - 1 + n
            ref = date(ref.year + m // 12, m % 12 + 1, 1)
        self.data.setDate(QDate(ref.year, ref.month, ref.day))

    def _gerar(self):
        self.r = rp.gerar(self.ctx, self.tipo, self._ref())
        self.setWindowTitle(f"{self.r.titulo} — {self.r.periodo}")
        pos = self.texto.verticalScrollBar().value()
        self.texto.setHtml(rp.html(self.ctx, self.r))
        self.texto.verticalScrollBar().setValue(pos)

    def _whatsapp(self):
        from .whatsapp_dialog import WhatsAppDialog
        WhatsAppDialog(f"Compartilhar {self.r.titulo.lower()}",
                       lambda _b: rp.texto_whatsapp(self.ctx, self.r), None, self).exec()

    def _pdf(self):
        from ...services.relatorio_pdf import RelatorioResumoPeriodo
        from ..relatorios_ui import _concluido
        from .acesso_dialogs import executar_com_espera
        try:
            arq = executar_com_espera("Gerar PDF", f"Gerando o {self.r.titulo.lower()}…",
                                      lambda: RelatorioResumoPeriodo(self.ctx).gerar_resumo(self.r),
                                      self)
        except Exception as e:  # noqa: BLE001
            erro(self, f"Não foi possível gerar o PDF:\n{e}")
            return
        _concluido(self, "Gerar PDF", [arq])
