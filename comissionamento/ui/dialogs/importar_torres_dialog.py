"""Importar torres de uma planilha Excel: modelo, prévia com erros/avisos e confirmação."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QFileDialog, QHeaderView, QLabel,
                               QTableWidget, QTableWidgetItem)

from ...services.erros import ErroValidacao
from ...services.importacao_torres import ImportadorTorres
from ..edicao import requer_edicao
from ..layout_util import DialogoRolavel, LinhaFluxo
from ..mensagens import botao, erro, info


class ImportarTorresDialog(DialogoRolavel):
    def __init__(self, ctx, parent=None):
        self.ctx = ctx
        self.imp = ImportadorTorres(ctx)
        self.analise = None
        super().__init__("Importar torres de planilha Excel", 900, 680, parent)
        passo = QLabel("<b>1.</b> Baixe o modelo (opcional — também é possível usar uma planilha "
                       "própria com cabeçalhos como Torre, Sigla, Trecho, Tipo de torre, Pé A…). "
                       "<b>2.</b> Escolha a planilha preenchida. <b>3.</b> Confira a prévia e "
                       "importe.")
        passo.setWordWrap(True)
        passo.setTextFormat(Qt.RichText)
        b_modelo = botao("Baixar modelo (.xlsx)…")
        b_modelo.clicked.connect(self._modelo)
        b_abrir = botao("Escolher planilha…", primario=True)
        b_abrir.clicked.connect(self._abrir)
        self.lbl_arq = QLabel("Nenhuma planilha escolhida.")
        self.lbl_arq.setProperty("secundario", True)
        linha = LinhaFluxo()
        linha.add(b_modelo, b_abrir, self.lbl_arq)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.resumo.setTextFormat(Qt.RichText)
        self.tabela = QTableWidget(0, 5)
        self.tabela.setHorizontalHeaderLabels(["Linha", "Torre", "Situação", "Sigla / Tipo",
                                               "Observações"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.tabela.setMinimumHeight(300)
        self.c_atualizar = QCheckBox("Atualizar as torres que já existem (células vazias da "
                                     "planilha não apagam dados)")
        self.c_atualizar.toggled.connect(self._resumir)
        self.corpo.addWidget(passo)
        self.corpo.addWidget(linha)
        self.corpo.addWidget(self.resumo)
        self.corpo.addWidget(self.tabela, 1)
        self.corpo.addWidget(self.c_atualizar)
        b_c = botao("Fechar")
        b_c.clicked.connect(self.reject)
        self.b_imp = botao("Importar", primario=True)
        self.b_imp.setEnabled(False)
        self.b_imp.clicked.connect(self._importar)
        requer_edicao(self.b_imp)
        self.rodape.addStretch()
        self.rodape.addWidget(b_c)
        self.rodape.addWidget(self.b_imp)
        self.importou = False

    def _modelo(self):
        padrao = str(self.ctx.paths.exportacoes / "Modelo_importacao_torres.xlsx")
        arq, _ = QFileDialog.getSaveFileName(self, "Salvar modelo", padrao, "Excel (*.xlsx)")
        if not arq:
            return
        try:
            self.imp.gerar_modelo(arq)
        except PermissionError:
            erro(self, "Não foi possível salvar (o arquivo está aberto no Excel?).")
            return
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(arq))

    def _abrir(self):
        arq, _ = QFileDialog.getOpenFileName(self, "Escolher planilha", str(self.ctx.paths.exportacoes),
                                             "Excel (*.xlsx *.xlsm)")
        if arq:
            self.carregar(arq)

    def carregar(self, arq: str):
        try:
            self.analise = self.imp.analisar(arq)
        except ErroValidacao as e:
            self.analise = None
            erro(self, str(e))
            self._resumir()
            return
        self.lbl_arq.setText(f"{Path(arq).name} — aba “{self.analise.aba}”")
        a = self.analise
        cid_tipo = next((c.id for c in self.ctx.campos.listar(False) if c.chave == "tipo_torre"), None)
        linhas = [(l.linha, l.identificacao, "Já existe" if l.existente_id else "Nova",
                   " / ".join(filter(None, [l.torre.sigla, l.torre.valores.get(cid_tipo, "")])),
                   "; ".join(l.avisos)) for l in a.linhas]
        linhas += [(n, "", "Erro", "", msg) for n, msg in a.erros]
        linhas.sort(key=lambda x: x[0])
        self.tabela.setRowCount(len(linhas))
        cores = {"Nova": "#2E7D32", "Já existe": "#1565C0", "Erro": "#C62828"}
        for i, l in enumerate(linhas):
            for j, v in enumerate(l):
                it = QTableWidgetItem(str(v))
                if j == 2:
                    it.setForeground(QColor(cores[v]))
                if j == 4 and v:
                    it.setToolTip(str(v))
                self.tabela.setItem(i, j, it)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self._resumir()

    def _resumir(self, *_):
        a = self.analise
        if a is None:
            self.resumo.setText("")
            self.b_imp.setEnabled(False)
            return
        n_novas, n_exist = len(a.novas), len(a.existentes)
        txt = (f"<b>{n_novas}</b> torre(s) nova(s) · <b>{n_exist}</b> já existente(s) "
               f"({'serão atualizadas' if self.c_atualizar.isChecked() else 'serão ignoradas'})")
        if a.erros:
            txt += f" · <span style='color:#C62828'><b>{len(a.erros)}</b> linha(s) com erro " \
                   "(não serão importadas)</span>"
        txt += "<br>Colunas reconhecidas: " + ", ".join(dict.fromkeys(a.colunas.values()))
        for av in a.avisos:
            txt += f"<br><span style='color:#EF6C00'>⚠ {av}</span>"
        self.resumo.setText(txt)
        self.b_imp.setEnabled(bool(n_novas or (n_exist and self.c_atualizar.isChecked())))

    def _importar(self):
        try:
            c, a, i = self.imp.importar(self.analise, self.c_atualizar.isChecked())
        except ErroValidacao as e:
            erro(self, f"Nada foi importado.\n\n{e}")
            return
        self.importou = True
        info(self, f"Importação concluída: {c} torre(s) criada(s), {a} atualizada(s), "
                   f"{i} ignorada(s).")
        self.accept()
