"""Evidências anexadas: lista com miniaturas, arrastar-e-soltar, abrir e remover."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QListView, QListWidget,
                               QListWidgetItem, QVBoxLayout, QWidget)

from ...services.anexo_service import tamanho_legivel, tipo_arquivo
from ..icones import icon
from ..mensagens import botao, confirmar

_ICONES = {"imagem": "imagem", "video": "video", "documento": "documento", "arquivo": "arquivo"}
_ROLE_ANEXO, _ROLE_NOVO = Qt.UserRole + 1, Qt.UserRole + 2


def icone_anexo(ctx, anexo, tamanho: int = 72) -> QIcon:
    mini = ctx.anexos.miniatura(anexo, 160)
    if mini:
        return QIcon(QPixmap(str(mini)))
    return icon(_ICONES[tipo_arquivo(anexo.nome_original)], "#5B6573", tamanho)


def abrir_arquivo(caminho: Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(caminho)))


class _Lista(QListWidget):
    arquivos_soltos = Signal(list)

    def __init__(self, compacta: bool):
        super().__init__()
        self.setViewMode(QListView.IconMode)
        self.setResizeMode(QListView.Adjust)
        self.setMovement(QListView.Static)
        self.setWordWrap(True)
        tam = 56 if compacta else 80
        self.setIconSize(QSize(tam, tam))
        self.setGridSize(QSize(tam + 48, tam + 40))
        self.setAcceptDrops(True)
        self.setSelectionMode(QListWidget.ExtendedSelection)
        if compacta:
            self.setFixedHeight(tam + 50)
            self.setFlow(QListView.LeftToRight)
            self.setWrapping(False)
            self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)

    def dragEnterEvent(self, e):
        e.acceptProposedAction() if e.mimeData().hasUrls() else super().dragEnterEvent(e)

    def dragMoveEvent(self, e):
        e.acceptProposedAction() if e.mimeData().hasUrls() else super().dragMoveEvent(e)

    def dropEvent(self, e):
        if e.mimeData().hasUrls():
            caminhos = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
            self.arquivos_soltos.emit([c for c in caminhos if Path(c).is_file()])
            e.acceptProposedAction()
        else:
            super().dropEvent(e)


class AnexosWidget(QWidget):
    """editavel=True: permite adicionar (arquivos pendentes até salvar) e remover."""
    alterado = Signal()

    def __init__(self, ctx, entidade: str | None = None, entidade_id: int | None = None,
                 editavel: bool = True, compacta: bool = False, parent=None):
        super().__init__(parent)
        self.ctx, self.entidade, self.entidade_id = ctx, entidade, entidade_id
        self.editavel = editavel
        self._novos: list[str] = []

        self.lista = _Lista(compacta)
        self.lista.itemDoubleClicked.connect(self._abrir)
        self.lista.arquivos_soltos.connect(self.adicionar_arquivos)
        self.lista.setAcceptDrops(editavel)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        if editavel:
            barra = QHBoxLayout()
            b_add = botao("Anexar arquivos…")
            b_add.setIcon(icon("clipe", "#5B6573", 16))
            b_add.clicked.connect(self._escolher)
            b_rem = botao("Remover selecionado(s)")
            b_rem.clicked.connect(self._remover)
            dica = QLabel("Fotos, vídeos, documentos ou qualquer arquivo — também é possível "
                          "arrastar e soltar aqui. Duplo clique abre o arquivo.")
            dica.setProperty("secundario", True)
            dica.setWordWrap(True)
            barra.addWidget(b_add)
            barra.addWidget(b_rem)
            barra.addStretch()
            lay.addLayout(barra)
            lay.addWidget(dica)
        lay.addWidget(self.lista)
        self.recarregar()

    # ------------------------------------------------------------------
    def recarregar(self):
        self.lista.clear()
        if self.entidade and self.entidade_id:
            for a in self.ctx.anexos.listar(self.entidade, self.entidade_id):
                item = QListWidgetItem(icone_anexo(self.ctx, a), _curto(a.nome_original))
                item.setToolTip(f"{a.nome_original}\n{tamanho_legivel(a.tamanho_bytes)} · "
                                f"anexado em {a.criado_em}")
                item.setData(_ROLE_ANEXO, a)
                self.lista.addItem(item)
        for caminho in self._novos:
            nome = Path(caminho).name
            ic = icon(_ICONES[tipo_arquivo(nome)], "#2E75B6", 72)
            if tipo_arquivo(nome) == "imagem":
                px = QPixmap(caminho)
                if not px.isNull():
                    ic = QIcon(px.scaled(160, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            item = QListWidgetItem(ic, _curto(nome) + "\n(novo)")
            item.setToolTip(f"{caminho}\nSerá copiado ao salvar.")
            item.setData(_ROLE_NOVO, caminho)
            self.lista.addItem(item)
        if self.lista.count() == 0 and not self.editavel:
            self.setVisible(False)

    def quantidade(self) -> int:
        return self.lista.count()

    def novos_arquivos(self) -> list[str]:
        return list(self._novos)

    def adicionar_arquivos(self, caminhos: list[str]):
        if not self.editavel:
            return
        for c in caminhos:
            if c not in self._novos:
                self._novos.append(c)
        self.recarregar()
        self.alterado.emit()

    def _escolher(self):
        arquivos, _ = QFileDialog.getOpenFileNames(
            self, "Anexar evidências", "",
            "Todos os arquivos (*.*);;Imagens (*.jpg *.jpeg *.png *.bmp *.gif *.webp *.tif);;"
            "Vídeos (*.mp4 *.mov *.avi *.mkv *.wmv);;Documentos (*.pdf *.doc *.docx *.xls *.xlsx)")
        if arquivos:
            self.adicionar_arquivos(arquivos)

    def _remover(self):
        itens = self.lista.selectedItems()
        if not itens:
            return
        existentes = [i.data(_ROLE_ANEXO) for i in itens if i.data(_ROLE_ANEXO)]
        if existentes and not confirmar(
                self, f"Remover {len(existentes)} arquivo(s) já salvo(s)? O arquivo será apagado "
                      "do diretório de dados.", "Remover anexos", perigoso=True):
            return
        for i in itens:
            if i.data(_ROLE_NOVO):
                self._novos.remove(i.data(_ROLE_NOVO))
        for a in existentes:
            self.ctx.anexos.remover(a)
        self.recarregar()
        self.alterado.emit()

    def _abrir(self, item):
        a = item.data(_ROLE_ANEXO)
        abrir_arquivo(self.ctx.anexos.caminho(a) if a else Path(item.data(_ROLE_NOVO)))


def _curto(nome: str, n: int = 22) -> str:
    return nome if len(nome) <= n else nome[: n - 8] + "…" + nome[-7:]
