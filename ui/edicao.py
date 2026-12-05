"""Estado global "pode editar?" — habilita/desabilita todos os controles de edição.

Uso:  requer_edicao(botao)   → o botão fica desabilitado em somente leitura / sem conexão.
      pode_editar(parent)    → checagem antes de abrir uma ação por duplo clique etc.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMessageBox


class EstadoEdicao(QObject):
    mudou = Signal(bool)
    _instancia: "EstadoEdicao | None" = None

    def __init__(self):
        super().__init__()
        self.pode = True
        self.motivo = ""

    @classmethod
    def instancia(cls) -> "EstadoEdicao":
        if cls._instancia is None:
            cls._instancia = EstadoEdicao()
        return cls._instancia

    def definir(self, pode: bool, motivo: str = "") -> None:
        mudou = pode != self.pode or motivo != self.motivo
        self.pode, self.motivo = pode, motivo
        if mudou:
            self.mudou.emit(pode)


def requer_edicao(controle):
    """Registra um QWidget/QAction que só pode ser usado por quem está editando."""
    est = EstadoEdicao.instancia()
    dica_original = controle.toolTip() if hasattr(controle, "toolTip") else ""

    def aplicar(pode: bool, c=controle, dica=dica_original):
        try:
            c.setEnabled(pode)
            if hasattr(c, "setToolTip"):
                c.setToolTip(dica if pode else f"Bloqueado: {est.motivo}")
        except RuntimeError:        # objeto C++ já destruído
            pass

    aplicar(est.pode)
    est.mudou.connect(aplicar)
    controle.destroyed.connect(lambda *_: _desconectar(est, aplicar))
    return controle


def _desconectar(est, fn):
    try:
        est.mudou.disconnect(fn)
    except (RuntimeError, TypeError):
        pass


def pode_editar(parent=None, avisar: bool = True) -> bool:
    est = EstadoEdicao.instancia()
    if not est.pode and avisar and parent is not None:
        QMessageBox.information(parent, "Somente leitura",
                                f"Edição bloqueada.\n\n{est.motivo}")
    return est.pode
