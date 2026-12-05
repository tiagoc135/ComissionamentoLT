"""Escolha do diretório onde todos os dados do programa serão salvos."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QVBoxLayout)

from ...app.paths import DataPaths
from ..mensagens import botao, erro


def sugestao_padrao() -> str:
    from ...services.conectividade import pastas_onedrive
    od = pastas_onedrive()
    if od:
        return str(od[0] / "Comissionamento LT")
    docs = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or str(Path.home())
    return str(Path(docs) / "Comissionamento LT")


class DiretorioDialog(QDialog):
    def __init__(self, atual: str | None = None, primeira_vez: bool = False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Diretório de dados")
        self.setMinimumWidth(600)
        self.escolhido: str | None = None

        titulo = QLabel("Bem-vindo ao Comissionamento LT Simplificado" if primeira_vez
                        else "Diretório de dados")
        titulo.setObjectName("Titulo")
        texto = QLabel(
            "Escolha a <b>pasta compartilhada do OneDrive</b> (ou biblioteca do SharePoint/Teams "
            "sincronizada) onde o programa vai guardar <b>todas</b> as informações: banco de "
            "dados, anexos (fotos, vídeos, documentos), logomarcas, relatórios PDF, planilhas "
            "exportadas e backups.<br><br>"
            "Todos os usuários devem apontar para a <b>mesma pasta</b>. Se ela já contiver "
            "dados do programa, eles serão abertos.")
        texto.setWordWrap(True)

        self.caminho = QLineEdit(atual or sugestao_padrao())
        procurar = botao("Procurar…")
        procurar.clicked.connect(self._procurar)
        linha = QHBoxLayout()
        linha.addWidget(self.caminho, 1)
        linha.addWidget(procurar)

        self.estado = QLabel()
        self.estado.setProperty("secundario", True)
        self.caminho.textChanged.connect(self._atualizar_estado)

        ok = botao("Usar esta pasta", primario=True)
        ok.clicked.connect(self._confirmar)
        cancelar = botao("Sair" if primeira_vez else "Cancelar")
        cancelar.clicked.connect(self.reject)
        rodape = QHBoxLayout()
        rodape.addStretch()
        rodape.addWidget(cancelar)
        rodape.addWidget(ok)

        lay = QVBoxLayout(self)
        lay.addWidget(titulo)
        lay.addWidget(texto)
        lay.addSpacing(8)
        lay.addLayout(linha)
        lay.addWidget(self.estado)
        lay.addSpacing(8)
        lay.addLayout(rodape)
        self._atualizar_estado()

    def _procurar(self):
        pasta = QFileDialog.getExistingDirectory(self, "Escolher diretório de dados",
                                                 self.caminho.text())
        if pasta:
            self.caminho.setText(pasta)

    def _atualizar_estado(self):
        c = self.caminho.text().strip()
        if c and DataPaths.parece_diretorio_de_dados(c):
            self.estado.setText("✔ Esta pasta já contém dados do programa — eles serão abertos.")
        elif c and Path(c).exists():
            self.estado.setText("Pasta existente — um novo banco de dados será criado nela.")
        else:
            self.estado.setText("A pasta será criada.")

    def _confirmar(self):
        c = self.caminho.text().strip()
        if not c:
            erro(self, "Informe uma pasta.")
            return
        try:
            Path(c).mkdir(parents=True, exist_ok=True)
            teste = Path(c) / ".teste_escrita"
            teste.write_text("ok")
            teste.unlink()
        except OSError as e:
            erro(self, f"Não foi possível usar esta pasta:\n{e}")
            return
        self.escolhido = c
        self.accept()
