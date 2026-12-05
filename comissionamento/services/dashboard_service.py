"""Indicadores do dashboard (calculados a partir dos serviços; sem Qt)."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from statistics import mean, median

from ..core import tipos_pendencia as tp
from ..core.enums import (SituacaoPrazo, StatusInspecao, StatusProgramacao,
                          STATUS_PENDENCIA_FECHADOS, StatusPendencia, StatusTorre)
from ..core.regras import _data, dias_resolucao, situacao_prazo, status_programacao_exibicao


@dataclass
class Indicadores:
    # torres
    torres_total: int = 0
    torres_inspecionadas: int = 0
    torres_por_status: dict = field(default_factory=dict)        # status (tipo/fixo) -> n
    torres_impeditivas: int = 0
    por_tipo_pendencia: list = field(default_factory=list)       # [(id, nome, abertas)]
    torres_nao_impeditivas: int = 0
    # pendências
    pend_total: int = 0
    pend_abertas: int = 0
    pend_sanadas: int = 0
    pend_canceladas: int = 0
    pend_abertas_imp: int = 0
    pend_abertas_nimp: int = 0
    pend_total_imp: int = 0
    pend_total_nimp: int = 0
    pend_por_status: dict = field(default_factory=dict)          # label -> n
    pend_vencidas: int = 0
    pend_a_vencer: int = 0
    pend_sem_prazo: int = 0
    # tempos (dias)
    tempo_medio: float | None = None
    tempo_mediano: float | None = None
    tempo_medio_imp: float | None = None
    tempo_medio_nimp: float | None = None
    idade_media_abertas: float | None = None
    no_prazo_pct: float | None = None       # % das sanadas resolvidas até a data proposta
    # agrupamentos
    abertas_por_trecho: list = field(default_factory=list)       # [(trecho, imp, nimp)]
    por_categoria: list = field(default_factory=list)            # [(categoria, abertas, total)]
    por_responsavel: list = field(default_factory=list)          # [(resp, abertas, vencidas)]
    evolucao_semanal: list = field(default_factory=list)         # [(semana_ini, ident, sanadas, saldo)]
    # programação: fase_id -> {nome, cor, executadas, programadas, atrasadas, canceladas, sem}
    fases: dict = field(default_factory=dict)
    trechos: list = field(default_factory=list)
    # extras (catálogo do dashboard)
    por_gravidade: list = field(default_factory=list)      # [(gravidade, abertas, total)]
    por_local: list = field(default_factory=list)          # [(local, abertas)]
    por_tipo_torre: list = field(default_factory=list)     # [(tipo, n torres)]
    tempo_por_categoria: list = field(default_factory=list)  # [(categoria, média dias, n)]
    programacao_proxima: list = field(default_factory=list)  # [(data, fase_nome, torre, resp)]
    agenda_proxima: list = field(default_factory=list)     # [Evento]
    calibracao: dict = field(default_factory=dict)         # {VENCIDA, A_VENCER, OK, ...}
    equipamentos_total: int = 0
    torres_por_trecho: list = field(default_factory=list)  # [(trecho, n torres, inspecionadas)]

    @property
    def pct_inspecionadas(self) -> float:
        return 100 * self.torres_inspecionadas / self.torres_total if self.torres_total else 0.0


class DashboardService:
    def __init__(self, ctx):
        self.ctx = ctx

    def _trecho_id(self):
        c = next((c for c in self.ctx.campos.listar(False) if c.chave == "trecho"), None)
        return c.id if c else None

    def trechos(self) -> list[str]:
        cid = self._trecho_id()
        return self.ctx.campos.sugestoes(cid) if cid else []

    def calcular(self, trecho: str | None = None, hoje: date | None = None,
                 semanas: int = 12) -> Indicadores:
        hoje = hoje or date.today()
        ind = Indicadores()
        cid = self._trecho_id()
        ind.trechos = self.trechos()
        dias_ant = self.ctx.pendencias.dias_antecedencia()

        torres = self.ctx.torres.listar_resumo()
        trecho_de = {t.id: (t.valores.get(cid, "") if cid else "") or "(sem trecho)" for t in torres}
        if trecho:
            torres = [t for t in torres if trecho_de[t.id] == trecho]
        ids = {t.id for t in torres}

        ind.torres_total = len(torres)
        ind.torres_inspecionadas = sum(1 for t in torres
                                       if t.status_inspecao == StatusInspecao.INSPECIONADA.value)
        st = Counter(self.ctx.torres.status(t).value for t in torres)
        ind.torres_por_status = {s.value: st.get(s.value, 0) for s in tp.status_todos()}
        ind.torres_impeditivas = sum(1 for t in torres if t.impeditivas_abertas)
        ind.torres_nao_impeditivas = sum(1 for t in torres if t.abertas and not t.impeditivas_abertas)

        pend = [p for p in self.ctx.pendencias.listar_todas() if p.torre_id in ids]
        ind.pend_total = len(pend)
        abertas = [p for p in pend if StatusPendencia(p.status) not in STATUS_PENDENCIA_FECHADOS]
        ids_abertas = {p.id for p in abertas}
        ind.pend_abertas = len(abertas)
        ind.pend_sanadas = sum(1 for p in pend if p.status == StatusPendencia.SANADA.value)
        ind.pend_canceladas = sum(1 for p in pend if p.status == StatusPendencia.CANCELADA.value)
        ind.pend_abertas_imp = sum(1 for p in abertas if tp.impeditiva(p.classificacao))
        ind.pend_abertas_nimp = ind.pend_abertas - ind.pend_abertas_imp
        ind.pend_total_imp = sum(1 for p in pend if tp.impeditiva(p.classificacao))
        ind.pend_total_nimp = ind.pend_total - ind.pend_total_imp
        cont_status = Counter(p.status for p in pend)
        ind.pend_por_status = {s.label: cont_status.get(s.value, 0) for s in StatusPendencia}

        for p in abertas:
            sit = situacao_prazo(p.data_prevista_resolucao, p.status, dias_ant, hoje)
            ind.pend_vencidas += sit == SituacaoPrazo.VENCIDA
            ind.pend_a_vencer += sit == SituacaoPrazo.A_VENCER
            ind.pend_sem_prazo += sit == SituacaoPrazo.SEM_PRAZO

        # tempos de resolução (somente sanadas)
        sanadas = [p for p in pend if p.status == StatusPendencia.SANADA.value]
        tempos = [(p, dias_resolucao(p.data_identificacao, p.data_resolucao)) for p in sanadas]
        tempos = [(p, d) for p, d in tempos if d is not None and d >= 0]
        if tempos:
            ind.tempo_medio = mean(d for _, d in tempos)
            ind.tempo_mediano = median(d for _, d in tempos)
            imp = [d for p, d in tempos if tp.impeditiva(p.classificacao)]
            nimp = [d for p, d in tempos if not tp.impeditiva(p.classificacao)]
            ind.tempo_medio_imp = mean(imp) if imp else None
            ind.tempo_medio_nimp = mean(nimp) if nimp else None
            com_prazo = [p for p, _ in tempos if p.data_prevista_resolucao]
            if com_prazo:
                ok = sum(1 for p in com_prazo if p.data_resolucao[:10] <= p.data_prevista_resolucao[:10])
                ind.no_prazo_pct = 100 * ok / len(com_prazo)
        idades = [(hoje - _data(p.data_identificacao)).days for p in abertas
                  if _data(p.data_identificacao)]
        ind.idade_media_abertas = mean(idades) if idades else None

        # por tipo de pendência (abertas)
        cont_tipo = Counter(p.classificacao for p in abertas)
        ind.por_tipo_pendencia = [(t.id, t.nome, cont_tipo.get(t.id, 0)) for t in tp.listar()] + [
            (k, tp.rotulo(k), n) for k, n in cont_tipo.items() if k not in tp.ids()]

        # por trecho (abertas)
        por_trecho = defaultdict(lambda: [0, 0])
        for p in abertas:
            por_trecho[trecho_de.get(p.torre_id, "(sem trecho)")][
                0 if tp.impeditiva(p.classificacao) else 1] += 1
        ind.abertas_por_trecho = sorted(((k, v[0], v[1]) for k, v in por_trecho.items()),
                                        key=lambda x: x[0])
        # por categoria
        cat_total, cat_ab = Counter(), Counter()
        for p in pend:
            k = p.categoria or "(sem categoria)"
            cat_total[k] += 1
            if p.id in ids_abertas:
                cat_ab[k] += 1
        ind.por_categoria = sorted(((k, cat_ab[k], n) for k, n in cat_total.items()),
                                   key=lambda x: (-x[1], -x[2]))[:10]
        # por responsável
        resp_ab, resp_venc = Counter(), Counter()
        for p in abertas:
            k = p.responsavel or "(sem responsável)"
            resp_ab[k] += 1
            if situacao_prazo(p.data_prevista_resolucao, p.status, dias_ant, hoje) == \
                    SituacaoPrazo.VENCIDA:
                resp_venc[k] += 1
        ind.por_responsavel = sorted(((k, n, resp_venc[k]) for k, n in resp_ab.items()),
                                     key=lambda x: (-x[2], -x[1]))[:10]

        # evolução semanal (segunda-feira como início)
        inicio_semana = hoje - timedelta(days=hoje.weekday())
        semanas_ini = [inicio_semana - timedelta(weeks=i) for i in range(semanas - 1, -1, -1)]
        ident, san = Counter(), Counter()
        for p in pend:
            d = _data(p.data_identificacao)
            if d:
                ident[d - timedelta(days=d.weekday())] += 1
            if p.status == StatusPendencia.SANADA.value and _data(p.data_resolucao):
                r = _data(p.data_resolucao)
                san[r - timedelta(days=r.weekday())] += 1
        saldo = sum(1 for p in pend if _data(p.data_identificacao)
                    and _data(p.data_identificacao) < semanas_ini[0]) - sum(
            1 for p in pend if p.status == "SANADA" and _data(p.data_resolucao)
            and _data(p.data_resolucao) < semanas_ini[0])
        for s in semanas_ini:
            saldo += ident[s] - san[s]
            ind.evolucao_semanal.append((s, ident[s], san[s], saldo))

        # programação (fases configuráveis, na ordem definida)
        prog = [g for g in self.ctx.programacao.listar() if g.torre_id in ids]
        for f in self.ctx.fases.listar():
            itens = [g for g in prog if g.fase == f.id]
            cont = Counter(status_programacao_exibicao(g.status, g.data_prevista, hoje).value
                           for g in itens)
            ind.fases[f.id] = {
                "nome": f.nome, "cor": f.cor,
                "executadas": cont.get(StatusProgramacao.EXECUTADA.value, 0),
                "programadas": cont.get(StatusProgramacao.PROGRAMADA.value, 0),
                "atrasadas": cont.get(StatusProgramacao.ATRASADA.value, 0),
                "canceladas": cont.get(StatusProgramacao.CANCELADA.value, 0),
                "sem": max(0, ind.torres_total - len(itens)),
            }
        fim14 = (hoje + timedelta(days=14)).isoformat()
        ind.programacao_proxima = sorted(
            [(g.data_prevista, self.ctx.fases.nome(g.fase), g.torre_identificacao,
              g.responsavel or "") for g in prog
             if g.status == "PROGRAMADA" and g.data_prevista
             and hoje.isoformat() <= g.data_prevista[:10] <= fim14])[:40]

        # extras
        grav_total, grav_ab = Counter(), Counter()
        for p in pend:
            k = p.gravidade or "(sem gravidade)"
            grav_total[k] += 1
            if p.id in ids_abertas:
                grav_ab[k] += 1
        ordem_grav = {g.lower(): i for i, g in enumerate(self.ctx.listas.valores("gravidades"))}
        ind.por_gravidade = sorted(((k, grav_ab[k], n) for k, n in grav_total.items()),
                                   key=lambda x: (ordem_grav.get(x[0].lower(), 99), x[0]))
        ind.por_local = Counter(p.local or "(sem local)" for p in abertas).most_common(10)
        tipo_cid = next((c.id for c in self.ctx.campos.listar(False) if c.chave == "tipo_torre"), None)
        ind.por_tipo_torre = Counter((t.valores.get(tipo_cid, "") if tipo_cid else "")
                                     or "(sem tipo)" for t in torres).most_common()
        por_cat = defaultdict(list)
        for p, dd in tempos:
            por_cat[p.categoria or "(sem categoria)"].append(dd)
        ind.tempo_por_categoria = sorted(((k, mean(v), len(v)) for k, v in por_cat.items()),
                                         key=lambda x: -x[1])[:10]
        ind.agenda_proxima = self.ctx.agenda.proximos(30, hoje, 12)
        ind.calibracao = self.ctx.equipamentos.alertas_calibracao(hoje)
        ind.equipamentos_total = sum(ind.calibracao.values())
        por_tr = defaultdict(lambda: [0, 0])
        for t in torres:
            k = trecho_de[t.id]
            por_tr[k][0] += 1
            por_tr[k][1] += t.status_inspecao == StatusInspecao.INSPECIONADA.value
        ind.torres_por_trecho = sorted((k, v[0], v[1]) for k, v in por_tr.items())
        return ind
