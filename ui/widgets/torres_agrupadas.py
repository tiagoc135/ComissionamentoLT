"""Torres agrupadas por trecho: uma seção recolhível por trecho, cada uma com sua grade."""
from __future__ import annotations

import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QLabel, QScrollArea, QSizePolicy, QToolButton,
                               QVBoxLayout, QWidget)

from ...core import tipos_pendencia as tp
from ...core.enums import StatusTorre
from .torre_grid import ROLE_TORRE, TorreGrid

SEM_TRECHO = "(sem trecho)"


class _Secao(QWidget):
    def __init__(self, nome: str, parent=None):
        super().__init__(parent)
        self.nome = nome
        self.botao = QToolButton()
        self.botao.setCheckable(True)
        self.botao.setChecked(True)
        self.botao.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.botao.setArrowType(Qt.DownArrow)
        self.botao.setStyleSheet("QToolButton { border: none; font-weight: 700; font-size: 11pt;"
                                 "padding: 4px 2px; text-align: left; }")
        self.botao.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.botao.toggled.connect(self._alternar)
        self.grade = TorreGrid()
        self.grade.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.grade.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        linha = QFrame()
        linha.setFrameShape(QFrame.HLine)
        linha.setStyleSheet("color: rgba(0,0,0,0.12);")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.setSpacing(2)
        lay.addWidget(self.botao)
        lay.addWidget(linha)
        lay.addWidget(self.grade)

    def _alternar(self, aberto: bool):
        self.botao.setArrowType(Qt.DownArrow if aberto else Qt.RightArrow)
        self.grade.setVisible(aberto)

    def ajustar_altura(self, largura: int):
        g = self.grade.gridSize()
        colunas = max(1, (largura - 12) // g.width())
        linhas = math.ceil(self.grade.filtro.rowCount() / colunas)
        self.grade.setFixedHeight(max(1, linhas) * g.height() + 10)


class TorresAgrupadas(QScrollArea):
    torre_ativada = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.conteudo = QWidget()
        self.conteudo.setObjectName("Pagina")
        self.lay = QVBoxLayout(self.conteudo)
        self.lay.setContentsMargins(0, 0, 8, 0)
        self.setWidget(self.conteudo)
        self.secoes: list[_Secao] = []
        self.vazio = QLabel("Nenhuma torre corresponde aos filtros.")
        self.vazio.setObjectName("Vazio")
        self.vazio.setAlignment(Qt.AlignCenter)
        self.fechados: set[str] = set()

    def definir(self, torres, status_fn, campos_card, todos_campos, trecho_cid, ordem_trechos,
                tema, sinalizacao):
        self.fechados = {s.nome for s in self.secoes if not s.botao.isChecked()}
        while self.lay.count():
            item = self.lay.takeAt(0)
            if item.widget() and item.widget() is not self.vazio:
                item.widget().deleteLater()
        self.secoes = []
        grupos: dict[str, list] = {}
        for t in torres:
            k = (t.valores.get(trecho_cid, "") if trecho_cid else "") or SEM_TRECHO
            grupos.setdefault(k, []).append(t)
        posicao = {n.lower(): i for i, n in enumerate(ordem_trechos)}
        nomes = sorted(grupos, key=lambda n: (n == SEM_TRECHO, posicao.get(n.lower(), 999), n.lower()))
        self.status_fn = status_fn
        for nome in nomes:
            s = _Secao(nome)
            s.grade.modelo.definir(grupos[nome], status_fn, campos_card, todos_campos)
            s.grade.aplicar_tema(tema, sinalizacao)
            s.grade.torre_ativada.connect(self.torre_ativada)
            if nome in self.fechados:
                s.botao.setChecked(False)
            self.secoes.append(s)
            self.lay.addWidget(s)
        self.lay.addWidget(self.vazio)
        self.lay.addStretch()

    def filtrar(self, texto, status, campo_id, valor):
        alguma = False
        for s in self.secoes:
            f = s.grade.filtro
            f.definir_texto(texto)
            f.definir_status(status)
            f.definir_campo(campo_id, valor)
            n = f.rowCount()
            s.setVisible(n > 0)
            alguma |= n > 0
            cont = {st: 0 for st in tp.status_todos()}
            for i in range(n):
                cont.setdefault(self.status_fn(f.index(i, 0).data(ROLE_TORRE)), 0)
                cont[self.status_fn(f.index(i, 0).data(ROLE_TORRE))] += 1
            total = s.grade.modelo.rowCount()
            extra = []
            for t in tp.listar():
                if cont.get(t.id):
                    extra.append(f"{cont[t.id]} c/ {t.nome.lower()}")
            extra.append(f"{cont.get('LIBERADA', 0)} liberada(s)")
            s.botao.setText(f"{s.nome}  —  {n}{'' if n == total else f' de {total}'} torre(s)  ·  "
                            + "  ·  ".join(extra))
        self.vazio.setVisible(not alguma)
        self._ajustar()

    def ids_visiveis(self) -> list[int]:
        ids = []
        for s in self.secoes:
            f = s.grade.filtro
            ids += [f.index(i, 0).data(ROLE_TORRE).id for i in range(f.rowCount())]
        return ids

    def _ajustar(self):
        larg = self.viewport().width() - 10
        for s in self.secoes:
            s.ajustar_altura(larg)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._ajustar()
