from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class PlaceholderPage(QWidget):
    """Página reservada para uma etapa futura do desenvolvimento."""

    def __init__(self, titulo: str, descricao: str, parent=None):
        super().__init__(parent)
        self.setObjectName("Pagina")
        lay = QVBoxLayout(self)
        lay.addStretch()
        t = QLabel(titulo)
        t.setObjectName("Titulo")
        t.setAlignment(Qt.AlignCenter)
        d = QLabel(descricao)
        d.setObjectName("Vazio")
        d.setAlignment(Qt.AlignCenter)
        d.setWordWrap(True)
        lay.addWidget(t)
        lay.addWidget(d)
        lay.addStretch()
