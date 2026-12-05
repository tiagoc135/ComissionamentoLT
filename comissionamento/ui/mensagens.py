from PySide6.QtWidgets import QMessageBox


def erro(parent, texto: str, titulo: str = "Atenção"):
    QMessageBox.warning(parent, titulo, texto)


def info(parent, texto: str, titulo: str = "Informação"):
    QMessageBox.information(parent, titulo, texto)


def confirmar(parent, texto: str, titulo: str = "Confirmar", perigoso: bool = False) -> bool:
    box = QMessageBox(QMessageBox.Warning if perigoso else QMessageBox.Question, titulo, texto,
                      QMessageBox.Yes | QMessageBox.No, parent)
    box.button(QMessageBox.Yes).setText("Sim")
    box.button(QMessageBox.No).setText("Não")
    box.setDefaultButton(QMessageBox.No if perigoso else QMessageBox.Yes)
    return box.exec() == QMessageBox.Yes


def botao(texto: str, primario: bool = False, perigo: bool = False, parent=None):
    from PySide6.QtWidgets import QPushButton
    b = QPushButton(texto, parent)
    if primario:
        b.setProperty("primario", True)
    if perigo:
        b.setProperty("perigo", True)
    return b
