"""Cartão de uma pendência no resumo da torre (dados, evidências, soluções e ações)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from ...core import tipos_pendencia as tp
from ...core.enums import Classificacao, SituacaoPrazo, StatusPendencia
from ...core.regras import dias_para_prazo, formatar_data
from ..layout_util import LinhaFluxo
from ..mensagens import botao, confirmar
from .anexos_widget import AnexosWidget
from ..edicao import requer_edicao

CORES_STATUS = {"ABERTA": "#C62828", "EM_ANDAMENTO": "#1565C0",
                "AGUARDANDO_VERIFICACAO": "#6A1B9A", "SANADA": "#2E7D32", "CANCELADA": "#757575"}
CORES_PRAZO = {"VENCIDA": "#C62828", "A_VENCER": "#EF6C00", "NO_PRAZO": "#2E7D32",
               "SEM_PRAZO": "#757575", "FECHADA": "#757575"}


def chip(texto: str, cor: str, cheio: bool = True) -> QLabel:
    lbl = QLabel(texto)
    if cheio:
        lbl.setStyleSheet(f"background:{cor}; color:white; border-radius:9px; padding:2px 9px;"
                          "font-weight:600; font-size:9pt;")
    else:
        lbl.setStyleSheet(f"color:{cor}; border:1px solid {cor}; border-radius:9px;"
                          "padding:1px 8px; font-weight:600; font-size:9pt;")
    return lbl


def texto_prazo(p, situacao) -> str:
    if situacao == SituacaoPrazo.SEM_PRAZO:
        return "Sem prazo definido"
    if situacao == SituacaoPrazo.FECHADA:
        return f"Prazo era {formatar_data(p.data_prevista_resolucao)}"
    dias = dias_para_prazo(p.data_prevista_resolucao)
    if dias < 0:
        return f"Vencida há {-dias} dia(s)"
    if dias == 0:
        return "Vence hoje"
    return f"Vence em {dias} dia(s)"


class PendenciaCard(QFrame):
    alterado = Signal()
    cadastrar_solucao = Signal(int)
    editar = Signal(int)
    editar_solucao = Signal(int, int)

    def __init__(self, ctx, pendencia, parent=None):
        super().__init__(parent)
        self.setObjectName("Cartao")
        self.ctx, self.p = ctx, pendencia
        p = pendencia
        sinal = ctx.config.obter("sinalizacao")
        cor_cls = sinal.get(p.classificacao, {}).get("cor", "#999")
        situacao = ctx.pendencias.situacao(p)
        self.setStyleSheet(f"QFrame#Cartao {{ border-left: 5px solid {cor_cls}; }}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(6)

        topo = QHBoxLayout()
        titulo = QLabel(f"<b>{p.codigo}</b> · {p.titulo}")
        titulo.setWordWrap(True)
        titulo.setStyleSheet("font-size: 11pt;")
        topo.addWidget(titulo, 1)
        lay.addLayout(topo)

        chips = LinhaFluxo(espaco=6)
        if p.gravidade:
            chips.add(chip(f"Gravidade: {p.gravidade}", "#455A64", False))
        chips.add(chip(tp.rotulo(p.classificacao), cor_cls),
                  chip(StatusPendencia(p.status).label, CORES_STATUS.get(p.status, "#555"), False),
                  chip(texto_prazo(p, situacao), CORES_PRAZO[situacao.value],
                       situacao in (SituacaoPrazo.VENCIDA, SituacaoPrazo.A_VENCER)))
        lay.addWidget(chips)

        detalhes = [f"Identificada em <b>{formatar_data(p.data_identificacao)}</b> por "
                    f"<b>{p.identificado_por or '—'}</b>",
                    f"Prazo proposto: <b>{formatar_data(p.data_prevista_resolucao)}</b>",
                    f"Responsável: <b>{p.responsavel or '—'}</b>"]
        if p.categoria or p.local:
            detalhes.append(" · ".join(x for x in (p.categoria, p.local) if x))
        if p.data_resolucao:
            detalhes.append(f"Resolvida em <b>{formatar_data(p.data_resolucao)}</b>")
        info = QLabel("  ·  ".join(detalhes))
        info.setWordWrap(True)
        info.setProperty("secundario", True)
        lay.addWidget(info)
        if p.descricao:
            desc = QLabel(p.descricao)
            desc.setWordWrap(True)
            desc.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lay.addWidget(desc)

        evid = AnexosWidget(ctx, "PENDENCIA", p.id, editavel=False, compacta=True)
        if evid.quantidade():
            lbl = QLabel(f"Evidências ({evid.quantidade()}) — duplo clique para abrir")
            lbl.setProperty("secundario", True)
            lay.addWidget(lbl)
            lay.addWidget(evid)

        for s in ctx.pendencias.solucoes(p.id):
            caixa = QFrame()
            caixa.setStyleSheet("QFrame { background: rgba(46,125,50,0.07); border-radius: 6px; }")
            ls = QVBoxLayout(caixa)
            ls.setContentsMargins(10, 6, 10, 6)
            cab = QHBoxLayout()
            quem = " · ".join(x for x in (
                f"executada por {s.executado_por}" if s.executado_por else "",
                f"verificada por {s.verificado_por}" if s.verificado_por else "") if x)
            t = QLabel(f"✔ <b>Solução em {formatar_data(s.data_solucao)}</b>"
                       + (f" — {quem}" if quem else ""))
            t.setWordWrap(True)
            cab.addWidget(t, 1)
            b_ed = botao("Editar")
            b_ed.clicked.connect(lambda _=False, sid=s.id: self.editar_solucao.emit(p.id, sid))
            b_ex = botao("Excluir", perigo=True)
            b_ex.clicked.connect(lambda _=False, sid=s.id: self._excluir_solucao(sid))
            requer_edicao(b_ed)
            requer_edicao(b_ex)
            cab.addWidget(b_ed)
            cab.addWidget(b_ex)
            ls.addLayout(cab)
            d = QLabel(s.descricao)
            d.setWordWrap(True)
            ls.addWidget(d)
            ev = AnexosWidget(ctx, "SOLUCAO", s.id, editavel=False, compacta=True)
            if ev.quantidade():
                ls.addWidget(ev)
            lay.addWidget(caixa)

        acoes = LinhaFluxo(espaco=6)
        b_sol = botao("+ Cadastrar solução para essa pendência", primario=True)
        b_sol.clicked.connect(lambda: self.cadastrar_solucao.emit(p.id))
        b_edit = botao("Editar pendência")
        b_edit.clicked.connect(lambda: self.editar.emit(p.id))
        b_exc = botao("Excluir pendência", perigo=True)
        b_exc.clicked.connect(self._excluir)
        for b in (b_sol, b_edit, b_exc):
            requer_edicao(b)
        acoes.add(b_sol, b_edit, b_exc)
        lay.addWidget(acoes)

    def _excluir(self):
        if confirmar(self, f"Excluir a pendência {self.p.codigo} – {self.p.titulo}, suas soluções "
                           "e todos os arquivos anexados?", "Excluir pendência", perigoso=True):
            self.ctx.pendencias.excluir(self.p.id)
            self.alterado.emit()

    def _excluir_solucao(self, sid: int):
        if confirmar(self, "Excluir esta solução e seus arquivos anexados?", "Excluir solução",
                     perigoso=True):
            self.ctx.pendencias.excluir_solucao(sid, self.p.id)
            self.alterado.emit()
