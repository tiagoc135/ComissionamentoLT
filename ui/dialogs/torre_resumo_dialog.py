"""Resumo geral de uma torre: dados cadastrais, programação e pendências."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QGridLayout, QGroupBox, QHBoxLayout,
                               QLabel, QScrollArea, QVBoxLayout, QWidget)

from ...core import tipos_pendencia as tp
from ...core.enums import StatusInspecao, TipoCampo, STATUS_PENDENCIA_FECHADOS
from ...core.enums import StatusPendencia
from ...core.regras import calcular_status_torre, formatar_data
from ..icones import icon, pixmap
from ..layout_util import LinhaFluxo, ajustar_a_tela
from ..mensagens import botao, confirmar
from ..widgets.pendencia_card import chip
from .torre_form_dialog import TorreFormDialog
from ..edicao import requer_edicao

CORES_PROG = {"PROGRAMADA": "#1565C0", "EXECUTADA": "#2E7D32", "CANCELADA": "#757575",
              "ATRASADA": "#C62828"}


class TorreResumoDialog(QDialog):
    def __init__(self, ctx, torre_id: int, parent=None, pendencia_foco: int | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self.torre_id = torre_id
        self.alterado = False
        self.filtro = "TODAS"
        self.setSizeGripEnabled(True)
        self.setMinimumSize(420, 320)
        ajustar_a_tela(self, 980, 820)
        self._lay = QVBoxLayout(self)
        self._montar()

    # ------------------------------------------------------------------ montagem
    def _limpar(self):
        while self._lay.count():
            item = self._lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                _apagar_layout(item.layout())

    def _montar(self):
        posicao = getattr(self, "_scroll", None)
        valor_scroll = posicao.verticalScrollBar().value() if posicao else 0
        self._limpar()
        t = self.ctx.torres.obter(self.torre_id)
        if t is None:
            self.reject()
            return
        self.setWindowTitle(f"Torre {t.identificacao}")
        pendencias = self.ctx.pendencias.listar_por_torre(t.id)
        abertas = [p for p in pendencias if StatusPendencia(p.status) not in STATUS_PENDENCIA_FECHADOS]
        imp = sum(1 for p in abertas if tp.impeditiva(p.classificacao))
        status = calcular_status_torre(t.status_inspecao, [p.classificacao for p in abertas])
        sinal = self.ctx.config.obter("sinalizacao").get(status.value, {})

        # ---- cabeçalho
        topo = QHBoxLayout()
        ic = QLabel()
        ic.setPixmap(pixmap(sinal.get("icone", "circulo_cheio"), sinal.get("cor", "#999"), 36))
        titulo = QLabel(f"Torre {t.identificacao}" + (f"  ·  {t.sigla}" if t.sigla else ""))
        titulo.setObjectName("Titulo")
        sub = QLabel(status.label)
        sub.setStyleSheet(f"color: {sinal.get('cor', '#999')}; font-weight: 600;")
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(titulo)
        col.addWidget(sub)
        topo.addWidget(ic)
        topo.addLayout(col, 1)
        acoes = LinhaFluxo(espaco=6)
        b_pend = botao("+ Cadastrar pendência", primario=True)
        b_pend.clicked.connect(self._nova_pendencia)
        b_editar = botao("Editar dados")
        b_editar.clicked.connect(self._editar)
        b_excluir = botao("Excluir torre", perigo=True)
        b_excluir.clicked.connect(self._excluir)
        for b in (b_pend, b_editar, b_excluir):
            requer_edicao(b)
        b_pdf = botao("Gerar relatório PDF")
        b_pdf.clicked.connect(self._gerar_pdf)
        b_zap = botao("Compartilhar no WhatsApp")
        b_zap.setIcon(icon("whatsapp", "#25D366", 16))
        b_zap.clicked.connect(self._whatsapp)
        acoes.add(b_pend, b_pdf, b_zap, b_editar, b_excluir)
        topo.addWidget(acoes, 2)
        self._lay.addLayout(topo)

        # ---- conteúdo rolável
        conteudo = QWidget()
        conteudo.setObjectName("Pagina")
        lc = QVBoxLayout(conteudo)

        g_insp = QGroupBox("Inspeção")
        gi = QGridLayout(g_insp)
        self._par(gi, 0, 0, "Status", StatusInspecao(t.status_inspecao).label)
        self._par(gi, 0, 1, "Data", formatar_data(t.data_inspecao))
        self._par(gi, 1, 0, "Inspecionado por", t.inspecionado_por or "—")
        self._par(gi, 1, 1, "Atualizado em", formatar_data(t.atualizado_em))
        if t.observacoes:
            self._par(gi, 2, 0, "Observações", t.observacoes, span=2)
        lc.addWidget(g_insp)

        # programação das fases
        g_prog = QGroupBox("Programação das fases")
        gp = QGridLayout(g_prog)
        prog = self.ctx.programacao.por_torre(t.id)
        for i, fase in enumerate(self.ctx.fases.listar()):
            item = prog.get(fase.id)
            if item:
                st = item.status_exibicao
                txt = (f"Executada em {formatar_data(item.data_execucao)}"
                       if item.data_execucao else f"Programada para {formatar_data(item.data_prevista)}")
                if item.responsavel:
                    txt += f" · {item.responsavel}"
                caixa = QVBoxLayout()
                r = QLabel(f"{fase.ordem}. {fase.nome}")
                r.setProperty("secundario", True)
                linha = QHBoxLayout()
                linha.addWidget(chip(st.label, CORES_PROG[st.value]))
                linha.addWidget(QLabel(txt), 1)
                caixa.addWidget(r)
                caixa.addLayout(linha)
                gp.addLayout(caixa, i // 2, i % 2)
            else:
                self._par(gp, i // 2, i % 2, f"{fase.ordem}. {fase.nome}", "Não programada")
        lc.addWidget(g_prog)

        # estrutura / fundações conforme o tipo de torre
        tipo_cid = next((c.id for c in self.ctx.campos.listar(False) if c.chave == "tipo_torre"), None)
        nome_tipo = t.valores.get(tipo_cid, "") if tipo_cid else ""
        comps = self.ctx.tipos_torre.componentes_da_torre(t.id, nome_tipo)
        if comps:
            tipo = self.ctx.tipos_torre.por_nome(nome_tipo)
            g_comp = QGroupBox("Estrutura e fundações" + (f" — {tipo.nome} ({tipo.resumo()})"
                                                          if tipo else ""))
            gc = QGridLayout(g_comp)
            vals = t.componentes or {}
            for i, c in enumerate(comps):
                v, obs = vals.get(c.chave, ("", ""))
                texto = (v or "—") + (f"  ·  {obs}" if obs else "")
                self._par(gc, i // 3, i % 3, c.rotulo, texto)
            for col in range(3):
                gc.setColumnStretch(col, 1)
            lc.addWidget(g_comp)

        grupos: dict[str, tuple[QGridLayout, list[int]]] = {}
        for campo in self.ctx.campos.listar(somente_ativos=True):
            if campo.grupo not in grupos:
                box = QGroupBox(campo.grupo)
                grupos[campo.grupo] = (QGridLayout(box), [0])
                lc.addWidget(box)
            grid, cont = grupos[campo.grupo]
            valor = t.valores.get(campo.id, "") or "—"
            if campo.tipo == TipoCampo.DATA.value and valor != "—":
                valor = formatar_data(valor)
            n = cont[0]
            self._par(grid, n // 2, n % 2, campo.rotulo, valor)
            cont[0] += 1

        # ---- pendências
        g_pend = QGroupBox(f"Pendências ({len(pendencias)})")
        lp = QVBoxLayout(g_pend)
        barra = QHBoxLayout()
        lbl = QLabel(f"{len(abertas)} aberta(s): {imp} impeditiva(s), "
                     f"{len(abertas) - imp} não impeditiva(s) · "
                     f"{len(pendencias) - len(abertas)} encerrada(s)")
        lbl.setProperty("secundario", True)
        lbl.setWordWrap(True)
        barra.addWidget(lbl, 1)
        self.c_filtro = QComboBox()
        for v, r in (("TODAS", "Todas"), ("ABERTAS", "Somente abertas"),
                     ("ENCERRADAS", "Somente sanadas/canceladas")):
            self.c_filtro.addItem(r, v)
        self.c_filtro.setCurrentIndex(self.c_filtro.findData(self.filtro))
        self.c_filtro.currentIndexChanged.connect(self._mudar_filtro)
        barra.addWidget(self.c_filtro)
        b_pend2 = botao("+ Cadastrar pendência", primario=True)
        b_pend2.clicked.connect(self._nova_pendencia)
        requer_edicao(b_pend2)
        barra.addWidget(b_pend2)
        lp.addLayout(barra)

        from ..widgets.pendencia_card import PendenciaCard
        visiveis = [p for p in pendencias if self.filtro == "TODAS"
                    or (self.filtro == "ABERTAS") == (p in abertas)]
        visiveis.sort(key=lambda p: (p not in abertas, not tp.impeditiva(p.classificacao), p.numero))
        for p in visiveis:
            card = PendenciaCard(self.ctx, p)
            card.alterado.connect(self._recarregar)
            card.cadastrar_solucao.connect(self._nova_solucao)
            card.editar.connect(self._editar_pendencia)
            card.editar_solucao.connect(self._editar_solucao)
            lp.addWidget(card)
        if not visiveis:
            vazio = QLabel("Nenhuma pendência cadastrada para esta torre." if not pendencias
                           else "Nenhuma pendência neste filtro.")
            vazio.setObjectName("Vazio")
            vazio.setAlignment(Qt.AlignCenter)
            lp.addWidget(vazio)
        lc.addWidget(g_pend)
        lc.addStretch()

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setWidget(conteudo)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._lay.addWidget(self._scroll, 1)
        self._scroll.verticalScrollBar().setValue(valor_scroll)

        rodape = QHBoxLayout()
        rodape.addStretch()
        b_fechar = botao("Fechar")
        b_fechar.clicked.connect(self.accept)
        rodape.addWidget(b_fechar)
        self._lay.addLayout(rodape)

    @staticmethod
    def _par(grid: QGridLayout, linha: int, coluna: int, rotulo: str, valor: str, span: int = 1):
        r = QLabel(rotulo)
        r.setProperty("secundario", True)
        v = QLabel(valor)
        v.setWordWrap(True)
        v.setTextInteractionFlags(Qt.TextSelectableByMouse)
        caixa = QVBoxLayout()
        caixa.setSpacing(1)
        caixa.addWidget(r)
        caixa.addWidget(v)
        grid.addLayout(caixa, linha, coluna, 1, span)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

    # ------------------------------------------------------------------ ações
    def _recarregar(self):
        self.alterado = True
        self._montar()

    def _mudar_filtro(self):
        self.filtro = self.c_filtro.currentData()
        self._montar()

    def _nova_pendencia(self):
        from .pendencia_form_dialog import PendenciaFormDialog
        if PendenciaFormDialog(self.ctx, self.torre_id, parent=self).exec():
            self._recarregar()

    def _editar_pendencia(self, pid: int):
        from .pendencia_form_dialog import PendenciaFormDialog
        dlg = PendenciaFormDialog(self.ctx, self.torre_id, pid, parent=self)
        dlg.exec()
        self._recarregar()   # anexos podem ter sido removidos mesmo cancelando

    def _nova_solucao(self, pid: int):
        from .solucao_form_dialog import SolucaoFormDialog
        if SolucaoFormDialog(self.ctx, pid, parent=self).exec():
            self._recarregar()

    def _editar_solucao(self, pid: int, sid: int):
        from .solucao_form_dialog import SolucaoFormDialog
        SolucaoFormDialog(self.ctx, pid, sid, parent=self).exec()
        self._recarregar()

    def _whatsapp(self):
        from ...services.compartilhar import texto_torre
        from .whatsapp_dialog import WhatsAppDialog
        t = self.ctx.torres.obter(self.torre_id)
        WhatsAppDialog(f"Compartilhar torre {t.identificacao}",
                       lambda encerradas: texto_torre(self.ctx, self.torre_id, encerradas),
                       opcao="Incluir pendências já sanadas/canceladas", parent=self).exec()

    def _gerar_pdf(self):
        from ..relatorios_ui import gerar_pdf_torre
        gerar_pdf_torre(self, self.ctx, self.torre_id)

    def _editar(self):
        dlg = TorreFormDialog(self.ctx, self.torre_id, self)
        if dlg.exec() or dlg.campos_alterados:
            self._recarregar()

    def _excluir(self):
        t = self.ctx.torres.obter(self.torre_id)
        if confirmar(self, f"Excluir a torre {t.identificacao} e todas as suas pendências, "
                           "soluções, programação e arquivos anexados?\n\n"
                           "Esta ação não pode ser desfeita.", "Excluir torre", perigoso=True):
            self.ctx.excluir_torre(self.torre_id)
            self.alterado = True
            self.accept()


def _apagar_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            _apagar_layout(item.layout())
