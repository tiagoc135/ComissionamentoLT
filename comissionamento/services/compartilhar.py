"""Textos-resumo para compartilhar no WhatsApp (formatação *negrito* / _itálico_)."""
from __future__ import annotations

from datetime import date, datetime
from urllib.parse import quote

from ..core import tipos_pendencia as tp
from ..core.enums import (Classificacao, STATUS_PENDENCIA_FECHADOS, StatusInspecao,
                          StatusPendencia)
from ..core.regras import calcular_status_torre, dias_para_prazo, formatar_data

ICONES_STATUS = {"IMPEDITIVA": "🔴", "NAO_IMPEDITIVA": "🟡", "LIBERADA": "🟢",
                 "NAO_INSPECIONADA": "⚪"}
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


def url_whatsapp(texto: str, telefone: str | None = None) -> str:
    """Abre o WhatsApp (aplicativo ou web) com o texto pronto para enviar."""
    numero = "".join(ch for ch in (telefone or "") if ch.isdigit())
    base = f"https://wa.me/{numero}" if numero else "https://api.whatsapp.com/send"
    sep = "?" if numero else "?"
    return f"{base}{sep}text={quote(texto)}"


def _cabecalho(ctx) -> str:
    proj = ctx.config.obter("projeto") or {}
    return f"*{proj.get('nome_lt') or 'Comissionamento LT'}*"


def texto_torre(ctx, torre_id: int, incluir_encerradas: bool = False) -> str:
    t = ctx.torres.obter(torre_id)
    campos = ctx.campos.listar(True)
    por_chave = {c.chave: c for c in campos}
    pend = ctx.pendencias.listar_por_torre(torre_id)
    abertas = [p for p in pend if StatusPendencia(p.status) not in STATUS_PENDENCIA_FECHADOS]
    imp = [p for p in abertas if tp.impeditiva(p.classificacao)]
    status = calcular_status_torre(t.status_inspecao, [p.classificacao for p in abertas])
    linhas = [_cabecalho(ctx), f"🗼 *Torre {t.identificacao}*" + (f" ({t.sigla})" if t.sigla else ""),
              f"{ICONES_STATUS.get(status.value, '')} Situação: *{status.label}*"]
    for chave, rot in (("trecho", "Trecho"), ("tipo_torre", "Tipo")):
        c = por_chave.get(chave)
        if c and t.valores.get(c.id):
            linhas.append(f"{rot}: {t.valores[c.id]}")
    insp = StatusInspecao(t.status_inspecao).label
    linhas.append(f"Inspeção: {insp}" + (f" em {formatar_data(t.data_inspecao)}"
                                         if t.data_inspecao else ""))
    prog = ctx.programacao.por_torre(torre_id)
    if prog:
        linhas += ["", "📅 *Fases*"]
        for f in ctx.fases.listar():
            g = prog.get(f.id)
            if not g:
                linhas.append(f"• {f.nome}: não programada")
            elif g.data_execucao:
                linhas.append(f"• {f.nome}: ✅ executada em {formatar_data(g.data_execucao)}")
            else:
                linhas.append(f"• {f.nome}: {g.status_exibicao.label.lower()} para "
                              f"{formatar_data(g.data_prevista)}")
    linhas += ["", f"📋 *Pendências*: {len(abertas)} aberta(s) "
                   f"({len(imp)} impeditiva(s)) · {len(pend) - len(abertas)} encerrada(s)"]
    lista = pend if incluir_encerradas else abertas
    for p in sorted(lista, key=lambda p: (not tp.impeditiva(p.classificacao), p.numero)):
        marca = "🔴" if tp.impeditiva(p.classificacao) else "🟡"
        if StatusPendencia(p.status) in STATUS_PENDENCIA_FECHADOS:
            marca = "✅"
        prazo = ""
        if p.data_prevista_resolucao and marca != "✅":
            d = dias_para_prazo(p.data_prevista_resolucao)
            prazo = (f" — ⚠️ vencida há {-d} dia(s)" if d < 0 else
                     f" — prazo {formatar_data(p.data_prevista_resolucao)}")
        linhas.append(f"{marca} *{p.codigo}* {p.titulo} "
                      f"_({tp.rotulo(p.classificacao).lower()}"
                      f"{', ' + p.gravidade.lower() if p.gravidade else ''})_{prazo}"
                      + (f" · resp.: {p.responsavel}" if p.responsavel else ""))
    if not lista:
        linhas.append("Nenhuma pendência aberta. 👍")
    linhas += ["", f"_Atualizado em {datetime.now():%d/%m/%Y %H:%M}_"]
    return "\n".join(linhas)


def texto_programacao(ctx, de: str, ate: str, fases: list[str] | None = None) -> str:
    itens = ctx.programacao.no_periodo(de, ate, fases)
    ordem = ctx.fases.ids()
    linhas = [_cabecalho(ctx),
              f"📅 *Programação de {formatar_data(de)} a {formatar_data(ate)}*"]
    if not itens:
        linhas.append("Nenhuma atividade programada no período.")
        return "\n".join(linhas)
    dias: dict[str, dict[str, list]] = {}
    for p in itens:
        dias.setdefault(p.data_referencia[:10], {}).setdefault(p.fase, []).append(p)
    for dia in sorted(dias):
        d = date.fromisoformat(dia)
        linhas += ["", f"*{d:%d/%m} ({DIAS[d.weekday()]})*"]
        for fase in sorted(dias[dia], key=lambda f: ordem.index(f) if f in ordem else 9):
            lista = sorted(dias[dia][fase], key=lambda p: (p.hora or "99", p.torre_ordem))
            torres = ", ".join((f"{p.hora} " if p.hora else "") + p.torre_identificacao
                               + (" ✅" if p.status == "EXECUTADA" else "") for p in lista)
            resp = sorted({p.responsavel for p in lista if p.responsavel})
            linhas.append(f"▪️ _{ctx.fases.nome(fase)}_ ({len(lista)}): {torres}"
                          + (f" — {', '.join(resp)}" if resp else ""))
    total = len(itens)
    feitas = sum(1 for p in itens if p.status == "EXECUTADA")
    linhas += ["", f"Total: {total} atividade(s) · {feitas} executada(s)",
               f"_Atualizado em {datetime.now():%d/%m/%Y %H:%M}_"]
    return "\n".join(linhas)
