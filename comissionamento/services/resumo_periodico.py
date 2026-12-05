"""Diário, Semanário e Mês: resumo do que vence, do que está programado e do que é importante.

O mesmo conteúdo sai em três formatos: HTML (tela), texto (WhatsApp) e PDF.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from html import escape

from ..core import tipos_pendencia as tp
from ..core.regras import _data, formatar_data

PERIODOS = {"DIA": "Diário", "SEMANA": "Semanário", "MES": "Mês"}
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]
FECHADOS = {"SANADA", "CANCELADA"}


def intervalo(tipo: str, ref: date) -> tuple[date, date]:
    if tipo == "DIA":
        return ref, ref
    if tipo == "SEMANA":
        ini = ref - timedelta(days=ref.weekday())
        return ini, ini + timedelta(days=6)
    ini = ref.replace(day=1)
    return ini, ref.replace(day=calendar.monthrange(ref.year, ref.month)[1])


def descricao_periodo(tipo: str, de: date, ate: date) -> str:
    if tipo == "DIA":
        return f"{DIAS[de.weekday()].capitalize()}, {de:%d/%m/%Y}"
    if tipo == "SEMANA":
        return f"Semana de {de:%d/%m} a {ate:%d/%m/%Y}"
    return f"{MESES[de.month - 1].capitalize()} de {de.year}"


@dataclass
class ResumoPeriodo:
    tipo: str
    de: date
    ate: date
    gerado_em: datetime
    vencem: list = field(default_factory=list)        # abertas com prazo no período
    vencidas: list = field(default_factory=list)      # abertas com prazo antes do período
    novas: list = field(default_factory=list)         # identificadas no período
    sanadas: list = field(default_factory=list)       # resolvidas no período
    programacao: list = field(default_factory=list)   # programações do período
    atrasadas: list = field(default_factory=list)     # programadas antes do período sem execução
    agenda: list = field(default_factory=list)        # eventos do período
    agenda_atrasada: list = field(default_factory=list)
    calibracoes: list = field(default_factory=list)   # equipamentos: validade vence no período/vencida
    notificacoes: list = field(default_factory=list)  # notificações não lidas (deste computador)
    abertas_total: int = 0
    impeditivas_abertas: int = 0

    @property
    def titulo(self) -> str:
        return PERIODOS[self.tipo]

    @property
    def periodo(self) -> str:
        return descricao_periodo(self.tipo, self.de, self.ate)


def gerar(ctx, tipo: str, ref: date | None = None) -> ResumoPeriodo:
    ref = ref or date.today()
    de, ate = intervalo(tipo, ref)
    r = ResumoPeriodo(tipo, de, ate, datetime.now())
    ini, fim = de.isoformat(), ate.isoformat()
    corte = max(ini, date.today().isoformat())     # antes disso a pendência já está vencida
    for p in ctx.pendencias.listar_todas():
        aberta = p.status not in FECHADOS
        prazo = (p.data_prevista_resolucao or "")[:10]
        if aberta:
            r.abertas_total += 1
            if tp.impeditiva(p.classificacao):
                r.impeditivas_abertas += 1
            if prazo and corte <= prazo <= fim:
                r.vencem.append(p)
            elif prazo and prazo < corte:
                r.vencidas.append(p)
        if ini <= (p.data_identificacao or "")[:10] <= fim:
            r.novas.append(p)
        if p.status == "SANADA" and ini <= (p.data_resolucao or "")[:10] <= fim:
            r.sanadas.append(p)
    chave_p = lambda p: (p.data_prevista_resolucao or "", not tp.impeditiva(p.classificacao),
                         p.torre_identificacao)
    for lst in (r.vencem, r.vencidas):
        lst.sort(key=chave_p)
    ordem = ctx.fases.ids()
    for g in ctx.programacao.listar():
        if g.status == "CANCELADA":
            continue
        ref_d = (g.data_referencia or "")[:10]
        if ref_d and ini <= ref_d <= fim:
            r.programacao.append(g)
        elif g.status == "PROGRAMADA" and (g.data_prevista or "")[:10] < ini and g.data_prevista:
            r.atrasadas.append(g)
    r.programacao.sort(key=lambda g: (g.data_referencia, g.hora or "99",
                                      ordem.index(g.fase) if g.fase in ordem else 9, g.torre_ordem))
    r.atrasadas.sort(key=lambda g: (g.data_prevista, g.torre_ordem))
    for e in ctx.agenda.listar():
        e_fim = (e.data_fim or e.data)[:10]
        if e.data[:10] <= fim and e_fim >= ini:
            r.agenda.append(e)
        elif not e.concluido and e_fim < ini:
            r.agenda_atrasada.append(e)
    r.agenda.sort(key=lambda e: (e.data, e.hora or "99"))
    for e in ctx.equipamentos.listar():
        v = (e.validade_calibracao or "")[:10]
        if v and (v <= fim) and e.situacao_calibracao() in ("VENCIDA", "A_VENCER", "OK"):
            r.calibracoes.append(e)
    r.calibracoes.sort(key=lambda e: e.validade_calibracao)
    try:
        r.notificacoes = ctx.notificacoes.listar(somente_nao_lidas=True, limite=30)
    except Exception:  # noqa: BLE001
        r.notificacoes = []
    return r


# --------------------------------------------------------------------------- formatos
def _quando(p, hoje: date) -> str:
    d = _data(p.data_prevista_resolucao)
    if not d:
        return ""
    n = (d - hoje).days
    return "vence hoje" if n == 0 else (f"vencida há {-n} dia(s)" if n < 0 else f"vence em {n} dia(s)")


def html(ctx, r: ResumoPeriodo) -> str:
    hoje = date.today()
    cor = lambda tid: ctx.config.obter("sinalizacao").get(tid, {}).get("cor", "#555")
    partes = [f"<h2 style='margin-bottom:0'>{r.titulo} — {escape(r.periodo)}</h2>",
              f"<p style='color:#5B6573;margin-top:2px'>Gerado em {r.gerado_em:%d/%m/%Y %H:%M}. "
              f"Pendências abertas no projeto: <b>{r.abertas_total}</b> "
              f"({r.impeditivas_abertas} impeditiva(s)).</p>"]

    def secao(titulo, itens, linha, vazio, cor_tit="#0D47A1"):
        partes.append(f"<h3 style='color:{cor_tit};margin-bottom:2px'>{titulo} ({len(itens)})</h3>")
        if not itens:
            partes.append(f"<p style='color:#5B6573'><i>{vazio}</i></p>")
            return
        partes.append("<ul style='margin-top:2px'>" + "".join(f"<li>{linha(i)}</li>" for i in itens)
                      + "</ul>")

    pend = lambda p: (f"<b>{escape(p.torre_identificacao)} · {p.codigo}</b> — {escape(p.titulo)} "
                      f"<span style='color:{cor(p.classificacao)}'>[{escape(tp.rotulo(p.classificacao))}]</span>"
                      f" — prazo {formatar_data(p.data_prevista_resolucao)} "
                      f"<i>({_quando(p, hoje)})</i>"
                      + (f" — resp.: {escape(p.responsavel)}" if p.responsavel else ""))
    secao("Pendências que vencem " + ("hoje" if r.tipo == "DIA" else "no período"), r.vencem,
          pend, "Nenhuma pendência vence neste período.", "#EF6C00")
    secao("Pendências já vencidas (ainda abertas)", r.vencidas, pend,
          "Nenhuma pendência vencida.", "#C62828")

    def prog(g):
        st = g.status_exibicao.label.lower()
        return (f"<b>{formatar_data(g.data_referencia)}"
                + (f" {g.hora}" if g.hora else "") + f"</b> — "
                f"<span style='color:{ctx.fases.cor(g.fase)}'>{escape(ctx.fases.nome(g.fase))}</span>"
                f" — torre <b>{escape(g.torre_identificacao)}</b> ({st})"
                + (f" — {escape(g.responsavel)}" if g.responsavel else ""))
    secao("Programação " + ("do dia" if r.tipo == "DIA" else "do período"), r.programacao, prog,
          "Nada programado para este período.")
    if r.atrasadas:
        secao("Programações atrasadas (sem execução)", r.atrasadas, prog, "", "#C62828")
    ev = lambda e: (f"<b>{formatar_data(e.data)}{(' ' + e.hora) if e.hora else ''}</b> — "
                    f"{escape(e.titulo)}" + (f" <i>({escape(e.tipo)})</i>" if e.tipo else "")
                    + (" ✔" if e.concluido else ""))
    secao("Agenda — marcos e eventos", r.agenda, ev, "Nenhum marco ou evento no período.")
    if r.agenda_atrasada:
        secao("Eventos passados não concluídos", r.agenda_atrasada, ev, "", "#C62828")
    if r.calibracoes:
        secao("Calibração de equipamentos (vencida ou vencendo)", r.calibracoes,
              lambda e: f"<b>{escape(e.nome)}</b>{(' (' + escape(e.codigo) + ')') if e.codigo else ''}"
                        f" — validade {formatar_data(e.validade_calibracao)}", "", "#AD1457")
    secao("Notificações importantes não lidas", r.notificacoes,
          lambda n: f"<b>{escape(n.titulo)}</b> — {escape(n.mensagem)}",
          "Nenhuma notificação não lida neste computador.")
    if r.tipo != "DIA":
        partes.append(f"<h3 style='color:#2E7D32;margin-bottom:2px'>Balanço do período</h3>"
                      f"<p>Pendências identificadas: <b>{len(r.novas)}</b> · sanadas: "
                      f"<b>{len(r.sanadas)}</b> · atividades executadas: "
                      f"<b>{sum(1 for g in r.programacao if g.status == 'EXECUTADA')}</b> de "
                      f"{len(r.programacao)} programadas.</p>")
    return "".join(partes)


def texto_whatsapp(ctx, r: ResumoPeriodo) -> str:
    hoje = date.today()
    from .compartilhar import _cabecalho
    L = [_cabecalho(ctx), f"📋 *{r.titulo} — {r.periodo}*"]
    L.append(f"Pendências abertas: *{r.abertas_total}* ({r.impeditivas_abertas} impeditiva(s))")

    def bloco(titulo, itens, fmt, limite=25):
        if not itens:
            return
        L.extend(["", f"*{titulo} ({len(itens)})*"])
        L.extend(fmt(i) for i in itens[:limite])
        if len(itens) > limite:
            L.append(f"… e mais {len(itens) - limite}")
    pend = lambda p: (f"{'🔴' if tp.impeditiva(p.classificacao) else '🟡'} {p.torre_identificacao} "
                      f"{p.codigo} — {p.titulo} ({_quando(p, hoje)})"
                      + (f" — {p.responsavel}" if p.responsavel else ""))
    bloco("⏰ Vencem " + ("hoje" if r.tipo == "DIA" else "no período"), r.vencem, pend)
    bloco("❗ Já vencidas", r.vencidas, pend, 15)
    bloco("🗓️ Programação", r.programacao,
          lambda g: f"▪️ {g.data_referencia[8:10]}/{g.data_referencia[5:7]}"
                    + (f" {g.hora}" if g.hora else "")
                    + f" — {ctx.fases.nome(g.fase)} — {g.torre_identificacao}"
                    + (" ✅" if g.status == "EXECUTADA" else "")
                    + (f" ({g.responsavel})" if g.responsavel else ""), 40)
    bloco("⚠️ Programações atrasadas", r.atrasadas,
          lambda g: f"▪️ {g.torre_identificacao} — {ctx.fases.nome(g.fase)} "
                    f"(era {formatar_data(g.data_prevista)})", 15)
    bloco("📌 Agenda", r.agenda,
          lambda e: f"▪️ {formatar_data(e.data)}" + (f" {e.hora}" if e.hora else "") + f" — {e.titulo}")
    bloco("🔧 Calibração", r.calibracoes,
          lambda e: f"▪️ {e.nome} — validade {formatar_data(e.validade_calibracao)}")
    if not any((r.vencem, r.vencidas, r.programacao, r.agenda)):
        L.extend(["", "Nada a destacar neste período. ✅"])
    L.extend(["", f"_Gerado em {r.gerado_em:%d/%m/%Y %H:%M}_"])
    return "\n".join(L)
