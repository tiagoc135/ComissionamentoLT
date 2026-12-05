"""Grade de torres: model + filtro + delegate (virtualizado, aguenta milhares de itens)."""
from __future__ import annotations

from PySide6.QtCore import (QAbstractListModel, QModelIndex, QRect, QRectF, QSize,
                            QSortFilterProxyModel, Qt, Signal)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QListView, QStyle, QStyledItemDelegate

from ...core import tipos_pendencia as tp
from ...core.enums import StatusTorre
from ...core.regras import normalizar_busca
from ..icones import pixmap

ROLE_TORRE = Qt.UserRole + 1
ROLE_STATUS = Qt.UserRole + 2
ROLE_BUSCA = Qt.UserRole + 3

CARD_W, CARD_H, ESPACO = 172, 100, 10
_ESCALA = [1.0]


def definir_escala(escala: float) -> None:
    """Acessibilidade: cartões maiores acompanham o tamanho da fonte."""
    _ESCALA[0] = max(0.8, min(1.8, float(escala or 1.0)))


def tamanho_card() -> QSize:
    return QSize(round(CARD_W * _ESCALA[0]), round(CARD_H * _ESCALA[0]))


class TorresModel(QAbstractListModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._itens = []          # [(TorreResumo, StatusTorre, texto_busca)]
        self.campos_card = []     # [Campo]

    def definir(self, torres, status_fn, campos_card, todos_campos):
        self.beginResetModel()
        self.campos_card = campos_card
        self._itens = []
        for t in torres:
            busca = " ".join([t.identificacao, t.sigla or ""]
                             + [t.valores.get(c.id, "") for c in todos_campos])
            self._itens.append((t, status_fn(t), normalizar_busca(busca)))
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._itens)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        t, status, busca = self._itens[index.row()]
        if role == Qt.DisplayRole:
            return t.identificacao
        if role == ROLE_TORRE:
            return t
        if role == ROLE_STATUS:
            return status.value
        if role == ROLE_BUSCA:
            return busca
        if role == Qt.ToolTipRole:
            linhas = [f"<b>{t.identificacao}</b> — {status.label}"]
            for c in self.campos_card:
                linhas.append(f"{c.rotulo}: {t.valores.get(c.id, '') or '—'}")
            if t.sigla:
                linhas.insert(1, f"Sigla: {t.sigla}")
            abertas = [f"{tp.rotulo(k)}: {n}" for k, n in t.abertas_por_tipo.items() if n]
            linhas.append("Pendências abertas — " + ("  ·  ".join(abertas) if abertas else "nenhuma"))
            return "<br>".join(linhas)
        return None

    def contagem_por_status(self) -> dict:
        cont = {s: 0 for s in tp.status_todos()}
        for _, status, _ in self._itens:
            cont[status] = cont.get(status, 0) + 1
        return cont


class TorresFiltro(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._texto = ""
        self._status: str | None = None
        self._campo_filtro: tuple[int, str] | None = None   # (campo_id, valor)

    def definir_texto(self, texto: str):
        self._texto = normalizar_busca(texto)
        self.invalidateFilter()

    def definir_status(self, status):
        self._status = tp.StatusT(status).value if status else None
        self.invalidateFilter()

    def definir_campo(self, campo_id: int | None, valor: str | None):
        self._campo_filtro = (campo_id, valor) if campo_id and valor is not None else None
        self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        idx = self.sourceModel().index(row, 0, parent)
        if self._status is not None and idx.data(ROLE_STATUS) != self._status:
            return False
        if self._campo_filtro:
            cid, valor = self._campo_filtro
            if (idx.data(ROLE_TORRE).valores.get(cid, "") or "") != valor:
                return False
        if self._texto:
            termos = self._texto.split()
            busca = idx.data(ROLE_BUSCA)
            return all(t in busca for t in termos)
        return True


class TorreDelegate(QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.tema: dict = {}
        self.sinalizacao: dict = {}

    def sizeHint(self, option, index):
        return tamanho_card()

    def paint(self, p: QPainter, option, index):
        t = index.data(ROLE_TORRE)
        sinal = self.sinalizacao.get(index.data(ROLE_STATUS), {})
        cor_status = QColor(sinal.get("cor", "#90A4AE"))
        tema = self.tema
        r = QRectF(option.rect).adjusted(3, 3, -3, -3)

        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        caminho = QPainterPath()
        caminho.addRoundedRect(r, 8, 8)
        hover = option.state & QStyle.State_MouseOver
        selecionado = option.state & QStyle.State_Selected
        p.fillPath(caminho, QColor(tema.get("superficie", "#FFFFFF")))
        borda = QColor(tema.get("primaria")) if (hover or selecionado) else QColor(tema.get("borda"))
        p.setPen(QPen(borda, 2 if (hover or selecionado) else 1))
        p.drawPath(caminho)

        # faixa lateral com a cor do status
        p.setClipPath(caminho)
        p.fillRect(QRectF(r.left(), r.top(), 6, r.height()), cor_status)
        p.setClipping(False)

        # ícone do status
        tam = 22
        px = pixmap(sinal.get("icone", "circulo_cheio"), cor_status.name(), tam)
        p.drawPixmap(int(r.right() - tam - 8), int(r.top() + 8), px)

        # identificação
        x = int(r.left() + 16)
        largura = int(r.width() - 16 - tam - 14)
        fonte = QFont(option.font)
        fonte.setPointSizeF(fonte.pointSizeF() * 1.25)
        fonte.setBold(True)
        p.setFont(fonte)
        p.setPen(QColor(tema.get("texto", "#1E2329")))
        fm = QFontMetrics(fonte)
        p.drawText(QRect(x, int(r.top() + 8), largura, fm.height()), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(t.identificacao, Qt.ElideRight, largura))
        y = int(r.top() + 10 + fm.height())

        # sigla (logo abaixo do nome)
        if t.sigla:
            fs = QFont(option.font)
            fs.setPointSizeF(fs.pointSizeF() * 0.95)
            fs.setBold(True)
            p.setFont(fs)
            fms = QFontMetrics(fs)
            p.setPen(QColor(cor_status.darker(115) if cor_status.lightnessF() > 0.55 else cor_status))
            p.drawText(QRect(x, y - 2, largura, fms.height()), Qt.AlignLeft | Qt.AlignVCenter,
                       fms.elidedText(t.sigla, Qt.ElideRight, largura))
            y += fms.height() - 1

        # campos do cartão
        fonte2 = QFont(option.font)
        fonte2.setPointSizeF(fonte2.pointSizeF() * 0.9)
        p.setFont(fonte2)
        fm2 = QFontMetrics(fonte2)
        p.setPen(QColor(tema.get("texto_secundario", "#5B6573")))
        largura2 = int(r.width() - 24)
        for campo in index.model().sourceModel().campos_card[:1 if t.sigla else 2] if hasattr(
                index.model(), "sourceModel") else []:
            valor = t.valores.get(campo.id, "") or "—"
            p.drawText(QRect(x, y, largura2, fm2.height()), Qt.AlignLeft | Qt.AlignVCenter,
                       fm2.elidedText(valor, Qt.ElideRight, largura2))
            y += fm2.height() + 1

        # contadores de pendências abertas
        yb = int(r.bottom() - fm2.height() - 8)
        xb = x
        ordem = tp.ids()
        por_tipo = sorted(t.abertas_por_tipo.items(),
                          key=lambda kv: ordem.index(kv[0]) if kv[0] in ordem else 99)
        for chave, qtd in por_tipo:
            if qtd <= 0:
                continue
            cor = QColor(self.sinalizacao.get(chave, {}).get("cor", "#999999"))
            texto = str(qtd)
            w = fm2.horizontalAdvance(texto) + 14
            badge = QRectF(xb, yb, w, fm2.height() + 4)
            p.setPen(Qt.NoPen)
            p.setBrush(cor)
            p.drawRoundedRect(badge, badge.height() / 2, badge.height() / 2)
            p.setPen(QColor("#FFFFFF") if cor.lightnessF() < 0.62 else QColor("#1E2329"))
            p.drawText(badge, Qt.AlignCenter, texto)
            xb += w + 4
        p.restore()


class TorreGrid(QListView):
    torre_ativada = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("GradeTorres")
        self.setViewMode(QListView.IconMode)
        self.setResizeMode(QListView.Adjust)
        self.setMovement(QListView.Static)
        self.setUniformItemSizes(True)
        self.setSpacing(ESPACO // 2)
        self.setGridSize(tamanho_card() + QSize(ESPACO, ESPACO))
        self.setMouseTracking(True)
        self.setSelectionMode(QListView.SingleSelection)
        self.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.setLayoutMode(QListView.Batched)
        self.setBatchSize(200)

        self.modelo = TorresModel(self)
        self.filtro = TorresFiltro(self)
        self.filtro.setSourceModel(self.modelo)
        self.setModel(self.filtro)
        self.delegate = TorreDelegate(self)
        self.setItemDelegate(self.delegate)
        self.clicked.connect(self._ativar)
        self.activated.connect(self._ativar)

    def _ativar(self, index):
        t = index.data(ROLE_TORRE)
        if t:
            self.torre_ativada.emit(t.id)

    def aplicar_tema(self, tema: dict, sinalizacao: dict):
        from ..theme.qss_builder import tema_efetivo
        self.delegate.tema = tema_efetivo(tema)
        self.delegate.sinalizacao = sinalizacao
        self.viewport().update()
