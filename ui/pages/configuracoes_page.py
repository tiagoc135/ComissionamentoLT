"""Aba Configurações: projeto, cores (interface e PDF), logomarcas, sinalização, cabeçalho do
PDF, diretório de dados e backup."""
from __future__ import annotations

import copy
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QGridLayout,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QVBoxLayout,
                               QWidget)

from ...core import tipos_pendencia as tp
from ...core.enums import StatusTorre
from ...data.defaults import PALETAS
from ..edicao import requer_edicao
from ..icones import pixmap
from ..layout_util import LinhaFluxo
from ..mensagens import botao, erro, info
from ..widgets.campo_dinamico import DataOpcional
from ..widgets.seletores import SeletorCor, SeletorIcone

TOKENS = [("primaria", "Cor principal (cabeçalho, botões)"), ("secundaria", "Cor secundária"),
          ("destaque", "Destaque"), ("fundo", "Fundo"), ("superficie", "Cartões e campos"),
          ("texto", "Texto"), ("texto_secundario", "Texto secundário"), ("borda", "Bordas")]
TOKENS_PDF = [("primaria", "Títulos, faixas e tabelas"), ("texto", "Texto"),
              ("texto_secundario", "Texto secundário"), ("borda", "Linhas")]
PERSONALIZADA = "(personalizada)"


class _EditorPaleta(QWidget):
    """Combo de paletas prontas + seletor de cada cor (HEX)."""

    def __init__(self, cores: dict, nome_paleta: str, tokens, parent=None):
        super().__init__(parent)
        self.tokens = tokens
        self.combo = QComboBox()
        self.combo.addItems(list(PALETAS) + [PERSONALIZADA])
        self.seletores: dict[str, SeletorCor] = {}
        grade = QGridLayout()
        grade.setHorizontalSpacing(14)
        for i, (chave, rotulo) in enumerate(tokens):
            s = SeletorCor(cores.get(chave, "#000000"))
            s.mudou.connect(self._editado)
            self.seletores[chave] = s
            grade.addWidget(QLabel(rotulo), i // 2, (i % 2) * 2)
            grade.addWidget(s, i // 2, (i % 2) * 2 + 1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Paleta pronta:"))
        linha.addWidget(self.combo)
        linha.addStretch()
        lay.addLayout(linha)
        lay.addLayout(grade)
        self._carregando = True
        self.combo.setCurrentText(nome_paleta if nome_paleta in PALETAS else PERSONALIZADA)
        self._carregando = False
        self.combo.currentTextChanged.connect(self._paleta)

    def _paleta(self, nome):
        if self._carregando or nome not in PALETAS:
            return
        self._carregando = True
        for chave, s in self.seletores.items():
            s.definir(PALETAS[nome][chave])
        self._carregando = False

    def _editado(self, *_):
        if not self._carregando:
            self._carregando = True
            self.combo.setCurrentText(PERSONALIZADA)
            self._carregando = False

    def valores(self, base: dict) -> tuple[str, dict]:
        cores = dict(base)
        cores.update({k: s.cor() for k, s in self.seletores.items()})
        return self.combo.currentText(), cores


class ConfiguracoesPage(QWidget):
    trocar_diretorio = Signal()
    backup_agora = Signal()
    aparencia_alterada = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName("Pagina")
        self.ctx = ctx
        self._logos_novos: dict[int, str | None] = {}   # slot -> caminho escolhido (None = remover)

        self.conteudo = QWidget()
        self.conteudo.setObjectName("Pagina")
        self.lc = QVBoxLayout(self.conteudo)
        self.lc.setContentsMargins(16, 16, 16, 16)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(self.conteudo)

        aviso = QLabel("As configurações de aparência valem para todos os usuários (ficam na pasta "
                       "compartilhada) e só podem ser alteradas por quem está editando.")
        aviso.setWordWrap(True)
        aviso.setProperty("secundario", True)
        self.lc.addWidget(aviso)
        self._montar()

        self.b_salvar = botao("Salvar configurações de aparência e relatório", primario=True)
        self.b_salvar.clicked.connect(self._salvar)
        requer_edicao(self.b_salvar)
        b_desfazer = botao("Descartar alterações")
        b_desfazer.clicked.connect(self.recarregar_formulario)
        rod = QHBoxLayout()
        rod.setContentsMargins(16, 6, 16, 8)
        rod.addStretch()
        rod.addWidget(b_desfazer)
        rod.addWidget(self.b_salvar)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(scroll, 1)
        lay.addLayout(rod)
        self.recarregar()

    # ================================================================== montagem
    def _montar(self):
        cfg = self.ctx.config
        # ---- projeto
        g = QGroupBox("Projeto")
        f = QFormLayout(g)
        self.e_lt = QLineEdit()
        self.e_lt.setPlaceholderText("ex.: LT 500 kV Subestação A – Subestação B")
        self.e_emp = QLineEdit()
        f.addRow("Nome da linha de transmissão", self.e_lt)
        f.addRow("Empresa / cliente", self.e_emp)
        self.lc.addWidget(g)

        # ---- cores da interface
        t = cfg.obter("tema.interface")
        g = QGroupBox("Cores da interface")
        l = QVBoxLayout(g)
        self.pal_ui = _EditorPaleta(t["cores"], t.get("paleta", ""), TOKENS)
        l.addWidget(self.pal_ui)
        self.lc.addWidget(g)

        # ---- cores do PDF
        tpdf = cfg.obter("tema.pdf")
        g = QGroupBox("Cores do relatório PDF")
        l = QVBoxLayout(g)
        self.c_pdf_igual = QCheckBox("Usar as mesmas cores da interface")
        self.pal_pdf = _EditorPaleta(tpdf.get("cores") or t["cores"], tpdf.get("paleta", ""), TOKENS_PDF)
        self.c_pdf_igual.toggled.connect(lambda v: self.pal_pdf.setEnabled(not v))
        l.addWidget(self.c_pdf_igual)
        l.addWidget(self.pal_pdf)
        self.lc.addWidget(g)

        # ---- logomarcas
        g = QGroupBox("Logomarcas (até 3)")
        grade = QGridLayout(g)
        self.logo_prev, self.logo_ui, self.logo_pdf, self.logo_nome = [], [], [], []
        for i in range(3):
            prev = QLabel()
            prev.setFixedSize(130, 52)
            prev.setAlignment(Qt.AlignCenter)
            prev.setStyleSheet("border:1px dashed #B0BEC5; border-radius:6px; background:white;")
            nome = QLabel()
            nome.setProperty("secundario", True)
            b_esc = botao("Escolher imagem…")
            b_esc.clicked.connect(lambda _=False, i=i: self._escolher_logo(i))
            b_rem = botao("Remover")
            b_rem.clicked.connect(lambda _=False, i=i: self._remover_logo(i))
            c_ui, c_pdf = QCheckBox("Na interface"), QCheckBox("No PDF")
            grade.addWidget(QLabel(f"Logo {i + 1}"), i, 0)
            grade.addWidget(prev, i, 1)
            grade.addWidget(b_esc, i, 2)
            grade.addWidget(b_rem, i, 3)
            grade.addWidget(c_ui, i, 4)
            grade.addWidget(c_pdf, i, 5)
            grade.addWidget(nome, i, 6)
            for b in (b_esc, b_rem):
                requer_edicao(b)
            self.logo_prev.append(prev)
            self.logo_ui.append(c_ui)
            self.logo_pdf.append(c_pdf)
            self.logo_nome.append(nome)
        grade.setColumnStretch(6, 1)
        dica = QLabel("PNG com fundo transparente fica melhor. A imagem é copiada para a pasta "
                      "logos/ da pasta de dados.")
        dica.setProperty("secundario", True)
        dica.setWordWrap(True)
        grade.addWidget(dica, 3, 0, 1, 7)
        self.lc.addWidget(g)

        # ---- sinalização
        g = QGroupBox("Sinalização das torres na tela principal")
        grade = QGridLayout(g)
        self.sin_cor, self.sin_ico, self.sin_prev = {}, {}, {}
        for i, s in enumerate(tp.status_todos()):
            prev = QLabel()
            prev.setFixedSize(30, 30)
            cor = SeletorCor()
            ico = SeletorIcone()
            ico.setMinimumWidth(200)
            cor.mudou.connect(lambda c, s=s: self._prev_sinal(s))
            ico.currentIndexChanged.connect(lambda _=0, s=s: self._prev_sinal(s))
            self.sin_cor[s.value], self.sin_ico[s.value], self.sin_prev[s.value] = cor, ico, prev
            grade.addWidget(prev, i, 0)
            grade.addWidget(QLabel(s.label), i, 1)
            grade.addWidget(QLabel("Cor:"), i, 2)
            grade.addWidget(cor, i, 3)
            grade.addWidget(QLabel("Ícone:"), i, 4)
            grade.addWidget(ico, i, 5)
        grade.setColumnStretch(6, 1)
        self.lc.addWidget(g)

        # ---- cabeçalho do PDF
        g = QGroupBox("Relatório PDF — cabeçalho")
        f = QFormLayout(g)
        self.e_titulo = QLineEdit()
        self.e_codigo = QLineEdit()
        self.e_codigo.setPlaceholderText("ex.: RT-LT500-COM-001")
        self.e_rev = QLineEdit()
        self.e_rev.setPlaceholderText("ex.: 00")
        self.d_data = DataOpcional()
        self.c_m_cod, self.c_m_rev, self.c_m_data = (QCheckBox("Mostrar no PDF"),
                                                      QCheckBox("Mostrar no PDF"),
                                                      QCheckBox("Mostrar no PDF"))

        def linha(campo, check, dica=""):
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(campo, 1)
            h.addWidget(check)
            if dica:
                lb = QLabel(dica)
                lb.setProperty("secundario", True)
                h.addWidget(lb)
            return w
        f.addRow("Título do relatório", self.e_titulo)
        f.addRow("Código do documento", linha(self.e_codigo, self.c_m_cod))
        f.addRow("Revisão do documento", linha(self.e_rev, self.c_m_rev))
        f.addRow("Data de atualização", linha(self.d_data, self.c_m_data,
                                              "vazio = data em que o PDF for gerado"))
        self.lc.addWidget(g)

        # ---- diretório e backup
        g = QGroupBox("Diretório de dados e backup")
        f = QFormLayout(g)
        self.lbl_dir = QLabel()
        self.lbl_dir.setWordWrap(True)
        self.lbl_dir.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_info = QLabel()
        self.lbl_info.setProperty("secundario", True)
        f.addRow("Pasta compartilhada", self.lbl_dir)
        f.addRow("", self.lbl_info)
        acoes = LinhaFluxo(espaco=6)
        b_abrir = botao("Abrir pasta")
        b_abrir.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(self.ctx.paths.raiz))))
        b_trocar = botao("Trocar diretório…")
        b_trocar.clicked.connect(self.trocar_diretorio)
        b_backup = botao("Fazer backup agora")
        b_backup.clicked.connect(self.backup_agora)
        requer_edicao(b_backup)
        acoes.add(b_abrir, b_trocar, b_backup)
        f.addRow("", acoes)
        self.lc.addWidget(g)
        self.lc.addStretch()

    # ================================================================== dados
    def recarregar(self):
        self.lbl_dir.setText(str(self.ctx.paths.raiz))
        self.lbl_info.setText(f"{self.ctx.torres.contar()} torres cadastradas · cópia local em "
                              f"{self.ctx.paths.local}")
        self.recarregar_formulario()

    def recarregar_formulario(self):
        cfg = self.ctx.config
        proj = cfg.obter("projeto") or {}
        self.e_lt.setText(proj.get("nome_lt", ""))
        self.e_emp.setText(proj.get("empresa", ""))
        t = cfg.obter("tema.interface")
        self.pal_ui._carregando = True
        for k, s in self.pal_ui.seletores.items():
            s.definir(t["cores"].get(k, "#000000"), emitir=False)
        self.pal_ui.combo.setCurrentText(t.get("paleta") if t.get("paleta") in PALETAS
                                         else PERSONALIZADA)
        self.pal_ui._carregando = False
        tpdf = cfg.obter("tema.pdf")
        self.c_pdf_igual.setChecked(tpdf.get("usar_tema_interface", True))
        self.pal_pdf.setEnabled(not self.c_pdf_igual.isChecked())
        self.pal_pdf._carregando = True
        for k, s in self.pal_pdf.seletores.items():
            s.definir((tpdf.get("cores") or t["cores"]).get(k, "#000000"), emitir=False)
        self.pal_pdf.combo.setCurrentText(tpdf.get("paleta") if tpdf.get("paleta") in PALETAS
                                          else PERSONALIZADA)
        self.pal_pdf._carregando = False
        self._logos_novos.clear()
        self._logos = copy.deepcopy(cfg.obter("logos") or [])
        while len(self._logos) < 3:
            self._logos.append({"arquivo": None, "na_interface": True, "no_pdf": True})
        for i in range(3):
            self.logo_ui[i].setChecked(self._logos[i].get("na_interface", True))
            self.logo_pdf[i].setChecked(self._logos[i].get("no_pdf", True))
            arq = self._logos[i].get("arquivo")
            self._mostrar_logo(i, str(self.ctx.paths.absoluto(arq)) if arq else None)
        sinal = cfg.obter("sinalizacao")
        for s in tp.status_todos():
            if s.value not in self.sin_cor:     # tipo criado depois de montar a página
                continue
            d = sinal.get(s.value, {})
            self.sin_cor[s.value].definir(d.get("cor", "#999999"), emitir=False)
            i = self.sin_ico[s.value].findData(d.get("icone"))
            self.sin_ico[s.value].setCurrentIndex(max(0, i))
            self._prev_sinal(s)
        cab = cfg.obter("pdf.cabecalho")
        self.e_titulo.setText(cab.get("titulo", ""))
        self.e_codigo.setText(cab.get("codigo", ""))
        self.e_rev.setText(cab.get("revisao", ""))
        self.d_data.definir(cab.get("data") or "")
        self.c_m_cod.setChecked(cab.get("mostrar_codigo", True))
        self.c_m_rev.setChecked(cab.get("mostrar_revisao", True))
        self.c_m_data.setChecked(cab.get("mostrar_data", True))

    def _prev_sinal(self, s):
        cor = self.sin_cor[s.value].cor()
        self.sin_ico[s.value].recolorir(cor)
        self.sin_prev[s.value].setPixmap(pixmap(self.sin_ico[s.value].nome(), cor, 26))

    def _mostrar_logo(self, i, caminho):
        prev = self.logo_prev[i]
        if caminho and Path(caminho).exists():
            px = QPixmap(caminho)
            prev.setPixmap(px.scaled(124, 46, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.logo_nome[i].setText(Path(caminho).name)
        else:
            prev.clear()
            prev.setText("(sem logo)")
            self.logo_nome[i].setText("")

    def _escolher_logo(self, i):
        arq, _ = QFileDialog.getOpenFileName(self, f"Escolher logomarca {i + 1}", "",
                                             "Imagens (*.png *.jpg *.jpeg *.bmp *.gif *.webp)")
        if arq:
            if QPixmap(arq).isNull():
                erro(self, "Não foi possível abrir essa imagem.")
                return
            self._logos_novos[i] = arq
            self._mostrar_logo(i, arq)

    def _remover_logo(self, i):
        self._logos_novos[i] = None
        self._mostrar_logo(i, None)

    def _salvar(self):
        cfg, paths = self.ctx.config, self.ctx.paths
        try:
            with self.ctx.db.transacao():
                cfg.definir("projeto", {"nome_lt": self.e_lt.text().strip(),
                                        "empresa": self.e_emp.text().strip()})
                nome, cores = self.pal_ui.valores(cfg.obter("tema.interface")["cores"])
                cfg.definir("tema.interface", {"paleta": nome, "cores": cores})
                nome_p, cores_p = self.pal_pdf.valores(cores)
                cfg.definir("tema.pdf", {"usar_tema_interface": self.c_pdf_igual.isChecked(),
                                         "paleta": nome_p, "cores": cores_p})
                for i in range(3):
                    if i in self._logos_novos:
                        antigo = self._logos[i].get("arquivo")
                        novo = self._logos_novos[i]
                        if novo:
                            destino = paths.logos / f"logo_{i + 1}{Path(novo).suffix.lower()}"
                            for velho in paths.logos.glob(f"logo_{i + 1}.*"):
                                if velho != destino:
                                    velho.unlink(missing_ok=True)
                            if Path(novo).resolve() != destino.resolve():
                                shutil.copy2(novo, destino)
                            self._logos[i]["arquivo"] = f"logos/{destino.name}"
                        else:
                            if antigo:
                                paths.absoluto(antigo).unlink(missing_ok=True)
                            self._logos[i]["arquivo"] = None
                    self._logos[i]["na_interface"] = self.logo_ui[i].isChecked()
                    self._logos[i]["no_pdf"] = self.logo_pdf[i].isChecked()
                cfg.definir("logos", self._logos)
                sinal = cfg.obter("sinalizacao")
                sinal.update({k: {"cor": self.sin_cor[k].cor(), "icone": self.sin_ico[k].nome()}
                              for k in self.sin_cor})
                cfg.definir("sinalizacao", sinal)
                cab = cfg.obter("pdf.cabecalho")
                cab.update({"titulo": self.e_titulo.text().strip(),
                            "codigo": self.e_codigo.text().strip(),
                            "revisao": self.e_rev.text().strip(),
                            "data": self.d_data.valor(),
                            "mostrar_codigo": self.c_m_cod.isChecked(),
                            "mostrar_revisao": self.c_m_rev.isChecked(),
                            "mostrar_data": self.c_m_data.isChecked()})
                cfg.definir("pdf.cabecalho", cab)
        except OSError as e:
            erro(self, f"Não foi possível copiar a logomarca:\n{e}")
            return
        self._logos_novos.clear()
        info(self, "Configurações salvas. A aparência será atualizada agora.")
        self.aparencia_alterada.emit()
