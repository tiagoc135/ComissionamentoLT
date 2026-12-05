"""Escolha do modo de uso (individual, equipe ou exemplo) e da pasta onde os dados ficam."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtWidgets import (QButtonGroup, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QRadioButton, QVBoxLayout, QWidget)

from ...app.paths import DataPaths
from ..mensagens import botao, erro

INDIVIDUAL, EQUIPE, EXEMPLO = "INDIVIDUAL", "EQUIPE", "EXEMPLO"


def _documentos() -> Path:
    return Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
                or str(Path.home()))


def _onedrive() -> list[Path]:
    try:
        from ...services.conectividade import pastas_onedrive
        return list(pastas_onedrive())
    except Exception:  # noqa: BLE001
        return []


def sugestao(modo: str) -> str:
    if modo == EQUIPE:
        od = _onedrive()
        if od:
            return str(od[0] / "Comissionamento LT")
    if modo == EXEMPLO:
        return str(_documentos() / "Comissionamento LT - Exemplo")
    return str(_documentos() / "Comissionamento LT")


def sugestao_padrao() -> str:          # compatibilidade
    return sugestao(EQUIPE)


def dentro_do_onedrive(caminho: str) -> bool:
    try:
        alvo = Path(caminho).resolve()
    except OSError:
        return False
    for raiz in _onedrive():
        try:
            alvo.relative_to(raiz.resolve())
            return True
        except (ValueError, OSError):
            continue
    return False


def pasta_de_equipe(caminho: str) -> bool:
    """A pasta já é usada no modo equipe (tem a pasta de sessões com travas/presença)."""
    return (Path(caminho) / ".sessao").is_dir()


class _Opcao(QFrame):
    def __init__(self, radio: QRadioButton, texto: str, parent=None):
        super().__init__(parent)
        self.setObjectName("Cartao")
        self.radio = radio
        f = radio.font()
        f.setBold(True)
        f.setPointSizeF(f.pointSizeF() * 1.08)
        radio.setFont(f)
        desc = QLabel(texto)
        desc.setWordWrap(True)
        desc.setTextFormat(Qt.RichText)
        desc.setProperty("secundario", True)
        desc.setContentsMargins(26, 0, 0, 0)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(2)
        lay.addWidget(radio)
        lay.addWidget(desc)

    def mousePressEvent(self, e):
        self.radio.setChecked(True)
        super().mousePressEvent(e)


class DiretorioDialog(QDialog):
    """Retorna `escolhido` (pasta), `modo` (INDIVIDUAL/EQUIPE) e `exemplo` (bool)."""

    def __init__(self, atual: str | None = None, primeira_vez: bool = False, parent=None,
                 modo_atual: str | None = None):
        super().__init__(parent)
        self.setWindowTitle("Bem-vindo" if primeira_vez else "Pasta de dados e modo de uso")
        self.setMinimumWidth(660)
        self.escolhido: str | None = None
        self.modo = INDIVIDUAL
        self.exemplo = False
        self._editado = False

        titulo = QLabel("Bem-vindo ao Comissionamento LT Simplificado" if primeira_vez
                        else "Pasta de dados e modo de uso")
        titulo.setObjectName("Titulo")
        sub = QLabel("Como você vai usar o programa?")
        sub.setStyleSheet("font-weight: 600;")

        self.r_ind = QRadioButton("Uso individual — pasta no meu computador")
        self.r_eq = QRadioButton("Trabalho em equipe — pasta compartilhada do OneDrive / SharePoint")
        self.r_ex = QRadioButton("Conhecer o programa com um projeto de exemplo")
        grupo = QButtonGroup(self)
        opcoes = [
            (self.r_ind, "Os dados ficam numa pasta do seu computador. <b>Não precisa de internet "
                         "nem de OneDrive.</b> Ideal para começar, testar ou usar sozinho."),
            (self.r_eq, "Várias pessoas usam a mesma pasta sincronizada: uma edita por vez e as "
                        "outras acompanham em modo leitura (com “Solicitar edição”). Exige "
                        "internet e o aplicativo OneDrive sincronizando a pasta."),
            (self.r_ex, "Abre uma LT fictícia com 120 torres, pendências, programação, agenda e "
                        "equipamentos, para explorar tudo sem cadastrar nada. Pode ser apagado "
                        "depois."),
        ]
        caixa = QVBoxLayout()
        caixa.setSpacing(8)
        for r, txt in opcoes:
            grupo.addButton(r)
            caixa.addWidget(_Opcao(r, txt))
            r.toggled.connect(self._modo_mudou)

        self.l_pasta = QLabel("Pasta onde ficam todos os dados (banco, fotos, documentos, "
                              "relatórios e backups):")
        self.l_pasta.setWordWrap(True)
        self.caminho = QLineEdit()
        self.caminho.textEdited.connect(lambda *_: setattr(self, "_editado", True))
        self.procurar = botao("Procurar…")
        self.procurar.clicked.connect(self._procurar)
        linha = QHBoxLayout()
        linha.addWidget(self.caminho, 1)
        linha.addWidget(self.procurar)
        self.estado = QLabel()
        self.estado.setProperty("secundario", True)
        self.estado.setWordWrap(True)
        self.caminho.textChanged.connect(self._atualizar_estado)
        self.area_pasta = QWidget()
        lp = QVBoxLayout(self.area_pasta)
        lp.setContentsMargins(0, 0, 0, 0)
        lp.addWidget(self.l_pasta)
        lp.addLayout(linha)
        lp.addWidget(self.estado)

        self.ok = botao("Continuar", primario=True)
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._confirmar)
        cancelar = botao("Sair" if primeira_vez else "Cancelar")
        cancelar.clicked.connect(self.reject)
        rodape = QHBoxLayout()
        dica = QLabel("Dá para trocar depois em Arquivo → Trocar pasta de dados / modo.")
        dica.setProperty("secundario", True)
        rodape.addWidget(dica, 1)
        rodape.addWidget(cancelar)
        rodape.addWidget(self.ok)

        lay = QVBoxLayout(self)
        lay.addWidget(titulo)
        lay.addWidget(sub)
        lay.addLayout(caixa)
        lay.addSpacing(6)
        lay.addWidget(self.area_pasta)
        lay.addSpacing(6)
        lay.addLayout(rodape)

        inicial = modo_atual or (EQUIPE if atual and pasta_de_equipe(atual) else INDIVIDUAL)
        {INDIVIDUAL: self.r_ind, EQUIPE: self.r_eq}.get(inicial, self.r_ind).setChecked(True)
        if atual:
            self.caminho.setText(atual)
            self._editado = True
        self._modo_mudou()

    # ------------------------------------------------------------------
    def _modo_sel(self) -> str:
        return EQUIPE if self.r_eq.isChecked() else EXEMPLO if self.r_ex.isChecked() else INDIVIDUAL

    def _modo_mudou(self, *_):
        m = self._modo_sel()
        if not self._editado or m == EXEMPLO:
            self.caminho.blockSignals(True)
            self.caminho.setText(sugestao(m))
            self.caminho.blockSignals(False)
            if m == EXEMPLO:
                self._editado = False
        self.l_pasta.setText("Pasta do projeto de exemplo:" if m == EXEMPLO else
                             "Pasta compartilhada do OneDrive/SharePoint (todos da equipe devem "
                             "apontar para a mesma pasta):" if m == EQUIPE else
                             "Pasta onde ficam todos os dados (banco, fotos, documentos, "
                             "relatórios e backups):")
        self.ok.setText("Abrir o exemplo" if m == EXEMPLO else "Continuar")
        self._atualizar_estado()

    def _procurar(self):
        pasta = QFileDialog.getExistingDirectory(self, "Escolher a pasta de dados",
                                                 self.caminho.text())
        if pasta:
            self._editado = True
            self.caminho.setText(pasta)

    def _atualizar_estado(self):
        c = self.caminho.text().strip()
        m = self._modo_sel()
        if c and DataPaths.parece_diretorio_de_dados(c):
            txt = "✔ Esta pasta já contém dados do programa — eles serão abertos."
        elif c and Path(c).exists():
            txt = "Pasta existente — um novo projeto será criado nela."
        else:
            txt = "A pasta será criada."
        if m == INDIVIDUAL and c and dentro_do_onedrive(c):
            txt += ("<br><span style='color:#EF6C00'>⚠ Esta pasta está dentro do OneDrive. No uso "
                    "individual, prefira uma pasta que não seja sincronizada (o OneDrive pode "
                    "atrapalhar o banco de dados aberto). Para guardar na nuvem, use o modo "
                    "equipe.</span>")
        if m == EQUIPE and c and not dentro_do_onedrive(c) and _onedrive():
            txt += ("<br><span style='color:#EF6C00'>⚠ Esta pasta não parece estar dentro do "
                    "OneDrive.</span>")
        self.estado.setTextFormat(Qt.RichText)
        self.estado.setText(txt)

    def _confirmar(self):
        c = self.caminho.text().strip()
        m = self._modo_sel()
        if not c:
            erro(self, "Informe uma pasta.")
            return
        if m != EQUIPE and pasta_de_equipe(c):
            QMessageBox.information(
                self, "Pasta de equipe",
                "Esta pasta já é usada no modo equipe (OneDrive). Para evitar conflitos com os "
                "outros usuários, ela será aberta no modo equipe.")
            self.r_eq.setChecked(True)
            m = EQUIPE
        if m == INDIVIDUAL and dentro_do_onedrive(c) and not DataPaths.parece_diretorio_de_dados(c):
            r = QMessageBox.question(
                self, "Pasta dentro do OneDrive",
                "A pasta escolhida está dentro do OneDrive.\n\nNo uso individual o banco de dados "
                "fica aberto diretamente na pasta, e a sincronização do OneDrive pode causar "
                "conflitos. Recomendamos uma pasta fora do OneDrive (ex.: Documentos local) ou o "
                "modo equipe.\n\nUsar esta pasta mesmo assim?")
            if r != QMessageBox.Yes:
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
        self.exemplo = m == EXEMPLO
        self.modo = EQUIPE if m == EQUIPE else INDIVIDUAL
        self.accept()
