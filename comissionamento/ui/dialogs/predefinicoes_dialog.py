"""Cadastros → Pré-definições: listas suspensas, tipos de torre e fases do projeto."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout,
                               QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QSpinBox, QSplitter,
                               QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from ...data.defaults import MAX_FASES
from ...services.cadastros_service import TipoTorre
from ...services.erros import ErroValidacao
from ..edicao import requer_edicao
from ..icones import icon
from ..layout_util import LinhaFluxo, ajustar_a_tela
from ..mensagens import botao, confirmar, erro, info
from ..widgets.seletores import SeletorCor, SeletorIcone


# ============================================================================ listas
class _AbaListas(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.alterado = False
        self.cats = ctx.listas.categorias()
        self.lst_cat = QListWidget()
        self.lst_cat.setMaximumWidth(260)
        for chave, (titulo, _) in self.cats.items():
            it = QListWidgetItem(titulo)
            it.setData(Qt.UserRole, chave)
            self.lst_cat.addItem(it)
        self.lst_cat.currentRowChanged.connect(self._mostrar)

        self.titulo = QLabel()
        self.titulo.setObjectName("Titulo")
        self.descr = QLabel()
        self.descr.setProperty("secundario", True)
        self.descr.setWordWrap(True)
        self.valores = QListWidget()
        self.valores.setDragDropMode(QAbstractItemView.InternalMove)
        self.valores.itemDoubleClicked.connect(self._editar)
        self.novo = QLineEdit()
        self.novo.setPlaceholderText("Digite uma opção e pressione Enter (ou cole várias linhas)")
        self.novo.returnPressed.connect(self._adicionar)
        b_add = botao("Adicionar", primario=True)
        b_add.clicked.connect(self._adicionar)
        b_ed = botao("Renomear")
        b_ed.clicked.connect(self._editar)
        b_rem = botao("Remover", perigo=True)
        b_rem.clicked.connect(self._remover)
        b_up, b_dn = botao("▲"), botao("▼")
        b_up.clicked.connect(lambda: self._mover(-1))
        b_dn.clicked.connect(lambda: self._mover(1))
        b_az = botao("Ordenar A–Z")
        b_az.clicked.connect(lambda: (self.valores.sortItems(), self._salvar()))
        b_colar = botao("Colar várias…")
        b_colar.clicked.connect(self._colar)
        for b in (b_add, b_ed, b_rem, b_up, b_dn, b_az, b_colar):
            requer_edicao(b)
        linha = QHBoxLayout()
        linha.addWidget(self.novo, 1)
        linha.addWidget(b_add)
        acoes = LinhaFluxo(espaco=6)
        acoes.add(b_ed, b_up, b_dn, b_az, b_colar, b_rem)
        dica = QLabel("As opções aparecem nas listas suspensas. Arraste para reordenar. Os campos "
                      "continuam aceitando digitação livre quando for preciso.")
        dica.setWordWrap(True)
        dica.setProperty("secundario", True)

        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.addWidget(self.titulo)
        ld.addWidget(self.descr)
        ld.addLayout(linha)
        ld.addWidget(self.valores, 1)
        ld.addWidget(acoes)
        ld.addWidget(dica)
        self.valores.model().rowsMoved.connect(lambda *_: self._salvar())

        div = QSplitter()
        div.addWidget(self.lst_cat)
        div.addWidget(direita)
        div.setStretchFactor(1, 1)
        lay = QVBoxLayout(self)
        lay.addWidget(div)
        self.lst_cat.setCurrentRow(0)

    def _cat(self):
        it = self.lst_cat.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _mostrar(self, *_):
        cat = self._cat()
        if not cat:
            return
        titulo, descr = self.cats[cat]
        self.titulo.setText(titulo)
        self.descr.setText(descr)
        self.valores.clear()
        self.valores.addItems(self.ctx.listas.valores(cat))

    def _itens(self):
        return [self.valores.item(i).text() for i in range(self.valores.count())]

    def _salvar(self):
        try:
            self.ctx.listas.definir(self._cat(), self._itens())
            self.alterado = True
        except ErroValidacao as e:
            erro(self, str(e))
        self._mostrar()

    def _adicionar(self):
        novos = [x.strip() for x in self.novo.text().splitlines() if x.strip()]
        if not novos:
            return
        existentes = {v.lower() for v in self._itens()}
        for n in novos:
            if n.lower() not in existentes:
                self.valores.addItem(n)
        self.novo.clear()
        self._salvar()

    def _colar(self):
        texto, ok = QInputDialog.getMultiLineText(self, "Colar várias opções",
                                                  "Uma opção por linha:")
        if ok and texto.strip():
            self.novo.setText("\n".join(texto.splitlines()))
            self._adicionar()

    def _editar(self, *_):
        it = self.valores.currentItem()
        if not it:
            return
        novo, ok = QInputDialog.getText(self, "Renomear opção", "Novo texto:", text=it.text())
        if ok and novo.strip():
            it.setText(novo.strip())
            self._salvar()

    def _remover(self):
        it = self.valores.currentItem()
        if it and confirmar(self, f"Remover “{it.text()}” da lista?\n(Os registros que já usam "
                                  "esse valor não são alterados.)"):
            self.valores.takeItem(self.valores.row(it))
            self._salvar()

    def _mover(self, delta):
        r = self.valores.currentRow()
        if r < 0:
            return
        j = max(0, min(self.valores.count() - 1, r + delta))
        it = self.valores.takeItem(r)
        self.valores.insertItem(j, it)
        self.valores.setCurrentRow(j)
        self._salvar()


# ============================================================================ tipos de torre
class _AbaTipos(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.alterado = False
        self.atual: TipoTorre | None = None
        self.tabela = QTableWidget(0, 4)
        self.tabela.setHorizontalHeaderLabels(["Tipo de torre", "Componentes", "Torres", "Descrição"])
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        h = self.tabela.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.Stretch)
        self.tabela.itemSelectionChanged.connect(self._selecionado)

        g = QGroupBox("Tipo selecionado")
        f = QFormLayout(g)
        self.nome = QLineEdit()
        self.spins = {}
        for chave, rot in (("pes", "Pés"), ("estais", "Estais (fundações de estai)"),
                           ("mastros", "Mastros"), ("fases", "Fases elétricas"), ("cabos", "Cabos")):
            sp = QSpinBox()
            sp.setRange(0, 52)
            sp.valueChanged.connect(self._previa)
            self.spins[chave] = sp
        self.n_fases = QPlainTextEdit()
        self.n_fases.setPlaceholderText("Opcional: nomes das fases, um por linha (ex.: Fase A)")
        self.n_fases.setFixedHeight(54)
        self.n_cabos = QPlainTextEdit()
        self.n_cabos.setPlaceholderText("Opcional: nomes dos cabos, um por linha "
                                        "(ex.: Para-raios OPGW)")
        self.n_cabos.setFixedHeight(54)
        self.desc = QLineEdit()
        self.previa = QLabel()
        self.previa.setWordWrap(True)
        self.previa.setProperty("secundario", True)
        for w in (self.n_fases, self.n_cabos):
            w.textChanged.connect(self._previa)
        f.addRow("Nome *", self.nome)
        linha = QWidget()
        hl = QHBoxLayout(linha)
        hl.setContentsMargins(0, 0, 0, 0)
        for chave, rot in (("pes", "Pés"), ("estais", "Estais"), ("mastros", "Mastros"),
                           ("fases", "Fases"), ("cabos", "Cabos")):
            hl.addWidget(QLabel(rot))
            hl.addWidget(self.spins[chave])
        hl.addStretch()
        f.addRow("Quantidades", linha)
        f.addRow("Nomes das fases", self.n_fases)
        f.addRow("Nomes dos cabos", self.n_cabos)
        f.addRow("Descrição", self.desc)
        f.addRow("Componentes", self.previa)

        b_novo = botao("+ Novo tipo")
        b_novo.clicked.connect(self._novo)
        b_salvar = botao("Salvar tipo", primario=True)
        b_salvar.clicked.connect(self._salvar)
        b_dup = botao("Duplicar como novo tipo")
        b_dup.setToolTip("Cria um novo tipo partindo das quantidades do tipo selecionado")
        b_dup.clicked.connect(self._duplicar)
        self.b_exc = b_exc = botao("Excluir tipo", perigo=True)
        b_exc.clicked.connect(self._excluir)
        for b in (b_novo, b_dup, b_salvar, b_exc):
            requer_edicao(b)
        acoes = LinhaFluxo(espaco=6)
        acoes.add(b_novo, b_dup, b_salvar, b_exc)
        dica = QLabel("Os tipos Autoportante, Estaiada monomastro e Estaiada dois mastros em V vêm "
                      "pré-definidos (podem ser ajustados, mas não excluídos). Crie quantos tipos "
                      "quiser (ancoragem, transposição, cross-rope…) e exclua os que não usar. "
                      "Cada pé, estai e mastro recebe o tipo de fundação no cadastro da torre; "
                      "fases e cabos recebem uma especificação. Esses componentes também viram "
                      "opções de “local na torre” nas pendências.")
        dica.setWordWrap(True)
        dica.setProperty("secundario", True)
        lay = QVBoxLayout(self)
        lay.addWidget(self.tabela, 1)
        lay.addWidget(g)
        lay.addWidget(acoes)
        lay.addWidget(dica)
        self._carregar()

    def _carregar(self, selecionar: int | None = None):
        self.tipos = self.ctx.tipos_torre.listar()
        self.tabela.setRowCount(len(self.tipos))
        linha_sel = 0
        for i, t in enumerate(self.tipos):
            for j, v in enumerate((t.nome + ("  (pré-definido)" if t.padrao else ""), t.resumo(),
                                   str(t.em_uso), t.descricao)):
                it = QTableWidgetItem(v)
                if j == 2:
                    it.setTextAlignment(Qt.AlignCenter)
                self.tabela.setItem(i, j, it)
            if t.id == selecionar:
                linha_sel = i
        if self.tipos:
            self.tabela.selectRow(linha_sel)
        else:
            self._novo()

    def _selecionado(self):
        linhas = self.tabela.selectionModel().selectedRows()
        if linhas:
            self._mostrar(self.tipos[linhas[0].row()])

    def _mostrar(self, t: TipoTorre):
        self.atual = t
        self.nome.setText(t.nome)
        for k, sp in self.spins.items():
            sp.setValue(getattr(t, k))
        self.n_fases.setPlainText(t.nomes_fases)
        self.n_cabos.setPlainText(t.nomes_cabos)
        self.desc.setText(t.descricao)
        if hasattr(self, "b_exc"):
            self.b_exc.setEnabled(bool(t.id) and not t.padrao)
            self.b_exc.setToolTip("Tipo pré-definido: não pode ser excluído" if t.padrao else "")
        self._previa()

    def _novo(self):
        self.tabela.clearSelection()
        self._mostrar(TipoTorre(None, "", 4, 0, 0, 3, 2))
        self.nome.setFocus()

    def _duplicar(self):
        base = self._form()
        self.tabela.clearSelection()
        base.id, base.nome = None, f"{base.nome} (cópia)" if base.nome else ""
        self._mostrar(base)
        self.nome.setFocus()
        self.nome.selectAll()

    def _form(self) -> TipoTorre:
        t = TipoTorre(self.atual.id if self.atual else None, self.nome.text(),
                      **{k: sp.value() for k, sp in self.spins.items()})
        t.nomes_fases = self.n_fases.toPlainText().strip()
        t.nomes_cabos = self.n_cabos.toPlainText().strip()
        t.descricao = self.desc.text().strip()
        return t

    def _previa(self, *_):
        comps = self._form().componentes()
        self.previa.setText(", ".join(c.rotulo for c in comps) or "—")

    def _salvar(self):
        t = self._form()
        try:
            tid = self.ctx.tipos_torre.salvar(t)
        except ErroValidacao as e:
            erro(self, str(e))
            return
        self.alterado = True
        self._carregar(tid)

    def _excluir(self):
        if not self.atual or not self.atual.id:
            return
        if confirmar(self, f"Excluir o tipo “{self.atual.nome}”?", "Excluir", perigoso=True):
            try:
                self.ctx.tipos_torre.excluir(self.atual.id)
            except ErroValidacao as e:
                erro(self, str(e))
                return
            self.alterado = True
            self._carregar()


# ============================================================================ fases
class _AbaFases(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.alterado = False
        self.lista = QListWidget()
        self.lista.currentRowChanged.connect(self._sel)
        self.nome = QLineEdit()
        self.cor = SeletorCor("#546E7A")
        g = QGroupBox("Fase selecionada")
        f = QFormLayout(g)
        f.addRow("Nome", self.nome)
        f.addRow("Cor", self.cor)
        b_add = botao("+ Nova fase")
        b_add.clicked.connect(self._nova)
        b_salvar = botao("Salvar fase", primario=True)
        b_salvar.clicked.connect(self._salvar)
        b_up, b_dn = botao("▲ Antes"), botao("▼ Depois")
        b_up.clicked.connect(lambda: self._mover(-1))
        b_dn.clicked.connect(lambda: self._mover(1))
        b_exc = botao("Excluir fase", perigo=True)
        b_exc.clicked.connect(self._excluir)
        for b in (b_add, b_salvar, b_up, b_dn, b_exc):
            requer_edicao(b)
        acoes = LinhaFluxo(espaco=6)
        acoes.add(b_add, b_salvar, b_up, b_dn, b_exc)
        dica = QLabel(f"Até {MAX_FASES} fases (ex.: completação mecânica, pré-comissionamento, "
                      "comissionamento, energização, ramp up). A ordem da lista é a ordem de "
                      "execução: ao registrar uma fase como executada, o programa avisa se as "
                      "anteriores ainda não foram concluídas naquela torre.")
        dica.setWordWrap(True)
        dica.setProperty("secundario", True)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Ordem de execução das fases:"))
        lay.addWidget(self.lista, 1)
        lay.addWidget(g)
        lay.addWidget(acoes)
        lay.addWidget(dica)
        self._carregar()

    def _carregar(self, selecionar: str | None = None):
        self.fases = self.ctx.fases.listar()
        self.lista.blockSignals(True)
        self.lista.clear()
        sel = 0
        for i, fa in enumerate(self.fases):
            it = QListWidgetItem(f"{fa.ordem}. {fa.nome}   ({self.ctx.fases.uso(fa.id)} programação(ões))")
            it.setIcon(icon("circulo_cheio", fa.cor, 18))
            it.setData(Qt.UserRole, fa.id)
            self.lista.addItem(it)
            if fa.id == selecionar:
                sel = i
        self.lista.blockSignals(False)
        self.lista.setCurrentRow(sel)
        self._sel(sel)

    def _sel(self, i):
        if 0 <= i < len(self.fases):
            self._id = self.fases[i].id
            self.nome.setText(self.fases[i].nome)
            self.cor.definir(self.fases[i].cor, emitir=False)

    def _nova(self):
        nome, ok = QInputDialog.getText(self, "Nova fase", "Nome da fase:")
        if ok and nome.strip():
            try:
                fa = self.ctx.fases.adicionar(nome, "#546E7A")
            except ErroValidacao as e:
                erro(self, str(e))
                return
            self.alterado = True
            self._carregar(fa.id)

    def _salvar(self):
        try:
            self.ctx.fases.editar(self._id, self.nome.text(), self.cor.cor())
        except ErroValidacao as e:
            erro(self, str(e))
            return
        self.alterado = True
        self._carregar(self._id)

    def _mover(self, delta):
        self.ctx.fases.mover(self._id, delta)
        self.alterado = True
        self._carregar(self._id)

    def _excluir(self):
        n = self.ctx.fases.uso(self._id)
        texto = f"Excluir a fase “{self.ctx.fases.nome(self._id)}”?"
        if n:
            texto += f"\n\n{n} programação(ões) desta fase também serão excluídas."
        if confirmar(self, texto, "Excluir fase", perigoso=True):
            try:
                self.ctx.fases.excluir(self._id)
            except ErroValidacao as e:
                erro(self, str(e))
                return
            self.alterado = True
            self._carregar()


class _AbaTiposPendencia(QWidget):
    """Tipos de pendência além de impeditiva / não impeditiva, com cor e ícone."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        from ...core import tipos_pendencia as tp
        self.tp = tp
        self.ctx = ctx
        self.alterado = False
        self._id = None
        self.lista = QListWidget()
        self.lista.currentRowChanged.connect(self._sel)
        self.nome = QLineEdit()
        self.efeito = QComboBox()
        for k, rot in tp.EFEITOS.items():
            self.efeito.addItem(rot, k)
        self.cor = SeletorCor("#546E7A")
        self.ico = SeletorIcone()
        self.cor.mudou.connect(lambda c: self.ico.recolorir(c))
        self.descricao = QLineEdit()
        self.descricao.setPlaceholderText("Quando usar este tipo (aparece como dica no cadastro)")
        g = QGroupBox("Tipo selecionado")
        f = QFormLayout(g)
        f.addRow("Nome", self.nome)
        f.addRow("Efeito no comissionamento", self.efeito)
        f.addRow("Cor da sinalização", self.cor)
        f.addRow("Ícone da sinalização", self.ico)
        f.addRow("Descrição", self.descricao)
        b_add = botao("+ Novo tipo")
        b_add.clicked.connect(self._novo)
        b_salvar = botao("Salvar tipo", primario=True)
        b_salvar.clicked.connect(self._salvar)
        b_up, b_dn = botao("▲ Mais prioritário"), botao("▼ Menos prioritário")
        b_up.clicked.connect(lambda: self._mover(-1))
        b_dn.clicked.connect(lambda: self._mover(1))
        self.b_exc = botao("Excluir tipo", perigo=True)
        self.b_exc.clicked.connect(self._excluir)
        for b in (b_add, b_salvar, b_up, b_dn, self.b_exc):
            requer_edicao(b)
        acoes = LinhaFluxo(espaco=6)
        acoes.add(b_add, b_salvar, b_up, b_dn, self.b_exc)
        dica = QLabel(f"Até {tp.MAX_TIPOS} tipos (ex.: Segurança, Documentação, Meio ambiente, "
                      "Qualidade). Cada tipo impede ou não o comissionamento. A ordem da lista é a "
                      "prioridade da sinalização: a torre aparece com a cor/ícone do primeiro tipo "
                      "que tiver pendência aberta. “Impeditiva” e “Não impeditiva” podem ser "
                      "renomeadas, mas não excluídas.")
        dica.setWordWrap(True)
        dica.setProperty("secundario", True)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Tipos de pendência (ordem = prioridade):"))
        lay.addWidget(self.lista, 1)
        lay.addWidget(g)
        lay.addWidget(acoes)
        lay.addWidget(dica)
        self._carregar()

    def _carregar(self, selecionar: str | None = None):
        self.tipos = self.ctx.tipos_pendencia.listar()
        sinal = self.ctx.config.obter("sinalizacao")
        self.lista.blockSignals(True)
        self.lista.clear()
        sel = 0
        for i, t in enumerate(self.tipos):
            si = sinal.get(t.id, {})
            efe = "impede" if t.impeditiva else "não impede"
            it = QListWidgetItem(f"{i + 1}. {t.nome}   ({efe} · "
                                 f"{self.ctx.tipos_pendencia.uso(t.id)} pendência(s))")
            it.setIcon(icon(si.get("icone", "circulo_cheio"), si.get("cor", "#999999"), 18))
            it.setData(Qt.UserRole, t.id)
            self.lista.addItem(it)
            if t.id == selecionar:
                sel = i
        self.lista.blockSignals(False)
        self.lista.setCurrentRow(sel)
        self._sel(sel)

    def _sel(self, i):
        if not 0 <= i < len(self.tipos):
            return
        t = self.tipos[i]
        si = self.ctx.config.obter("sinalizacao").get(t.id, {})
        self._id = t.id
        self.nome.setText(t.nome)
        self.efeito.setCurrentIndex(max(0, self.efeito.findData(t.efeito)))
        self.efeito.setEnabled(t.id not in self.tp.FIXOS)
        self.cor.definir(si.get("cor", "#546E7A"), emitir=False)
        self.ico.recolorir(si.get("cor", "#546E7A"))
        self.ico.setCurrentIndex(max(0, self.ico.findData(si.get("icone", "circulo_cheio"))))
        self.descricao.setText(t.descricao)
        self.b_exc.setVisible(t.id not in self.tp.FIXOS)

    def _novo(self):
        nome, ok = QInputDialog.getText(self, "Novo tipo de pendência", "Nome do tipo:")
        if not ok or not nome.strip():
            return
        impede = confirmar(self, f"Pendências do tipo “{nome.strip()}” impedem o comissionamento "
                                 "da torre?\n\nSim = impede · Não = não impede",
                           "Efeito no comissionamento")
        try:
            t = self.ctx.tipos_pendencia.adicionar(
                nome, "IMPEDITIVA" if impede else "NAO_IMPEDITIVA",
                "#6A1B9A" if impede else "#1565C0", "losango" if impede else "circulo_cheio")
        except ErroValidacao as e:
            erro(self, str(e))
            return
        self.alterado = True
        self._carregar(t.id)

    def _salvar(self):
        try:
            self.ctx.tipos_pendencia.editar(self._id, self.nome.text(), self.efeito.currentData(),
                                            self.cor.cor(), self.ico.nome(), self.descricao.text())
        except ErroValidacao as e:
            erro(self, str(e))
            return
        self.alterado = True
        self._carregar(self._id)

    def _mover(self, delta):
        self.ctx.tipos_pendencia.mover(self._id, delta)
        self.alterado = True
        self._carregar(self._id)

    def _excluir(self):
        n = self.ctx.tipos_pendencia.uso(self._id)
        nome = self.tp.rotulo(self._id)
        destino = None
        if n:
            outros = [t for t in self.tipos if t.id != self._id]
            escolha, ok = QInputDialog.getItem(
                self, "Excluir tipo", f"{n} pendência(s) são do tipo “{nome}”.\n"
                "Para qual tipo elas devem passar?", [t.nome for t in outros], 0, False)
            if not ok:
                return
            destino = next(t.id for t in outros if t.nome == escolha)
        elif not confirmar(self, f"Excluir o tipo “{nome}”?", "Excluir tipo", perigoso=True):
            return
        try:
            self.ctx.tipos_pendencia.excluir(self._id, destino)
        except ErroValidacao as e:
            erro(self, str(e))
            return
        self.alterado = True
        self._carregar()


class PredefinicoesDialog(QDialog):
    def __init__(self, ctx, aba: int = 0, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pré-definições — listas, tipos de torre, fases e tipos de pendência")
        self.setSizeGripEnabled(True)
        self.setMinimumSize(560, 420)
        ajustar_a_tela(self, 980, 720)
        self.abas = QTabWidget()
        self.a_listas, self.a_tipos, self.a_fases = _AbaListas(ctx), _AbaTipos(ctx), _AbaFases(ctx)
        self.abas.addTab(self.a_listas, "Listas suspensas")
        self.abas.addTab(self.a_tipos, "Tipos de torre")
        self.abas.addTab(self.a_fases, "Fases do projeto")
        self.a_tpend = _AbaTiposPendencia(ctx)
        self.abas.addTab(self.a_tpend, "Tipos de pendência")
        self.abas.setCurrentIndex(aba)
        b = botao("Fechar")
        b.clicked.connect(self.accept)
        rod = QHBoxLayout()
        rod.addStretch()
        rod.addWidget(b)
        lay = QVBoxLayout(self)
        lay.addWidget(self.abas, 1)
        lay.addLayout(rod)

    @property
    def alterado(self) -> bool:
        return (self.a_listas.alterado or self.a_tipos.alterado or self.a_fases.alterado
                or self.a_tpend.alterado)
