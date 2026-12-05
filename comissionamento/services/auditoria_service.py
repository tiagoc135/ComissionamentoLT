"""Auditoria: procura erros de preenchimento, cadastros incompletos e inconsistências.

Cada achado diz o que está errado, onde, e como corrigir; `ref` permite abrir o item na tela.
Python puro (sem Qt), testável.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from ..core import tipos_pendencia as tp
from ..core.regras import _data, formatar_data, normalizar_busca

ERRO, ALERTA, INFO = "ERRO", "ALERTA", "INFO"
NIVEIS = {ERRO: "Erro", ALERTA: "Atenção", INFO: "Sugestão"}
FECHADOS = {"SANADA", "CANCELADA"}


@dataclass
class Achado:
    nivel: str
    area: str
    regra: str               # tipo do problema (para agrupar/filtrar)
    item: str                # onde (ex.: "T-001 · P-003")
    detalhe: str
    como_corrigir: str
    ref: tuple | None = None  # ("TORRE", id) | ("PENDENCIA", torre_id, pid) | ("PROGRAMACAO", id)
    #                           ("EQUIPAMENTO", id) | ("EVENTO", id) | ("PREDEF", aba)


class AuditoriaService:
    def __init__(self, ctx):
        self.ctx = ctx

    def executar(self, hoje: date | None = None) -> list[Achado]:
        hoje = hoje or date.today()
        self.hoje = hoje
        self.achados: list[Achado] = []
        self._torres()
        self._pendencias()
        self._programacao()
        self._equipamentos()
        self._agenda()
        self._anexos()
        ordem = {ERRO: 0, ALERTA: 1, INFO: 2}
        self.achados.sort(key=lambda a: (ordem[a.nivel], a.area, a.regra, a.item))
        return self.achados

    def _add(self, *args, **kw):
        self.achados.append(Achado(*args, **kw))

    # ------------------------------------------------------------------ torres
    def _torres(self):
        ctx, hoje = self.ctx, self.hoje
        campos = ctx.campos.listar(True)
        por_chave = {c.chave: c for c in campos}
        c_trecho, c_tipo = por_chave.get("trecho"), por_chave.get("tipo_torre")
        tipos = {n.lower(): n for n in ctx.tipos_torre.nomes()}
        trechos_lista = {t.lower() for t in ctx.listas.valores("trechos")}
        resumo = ctx.torres.listar_resumo()
        self._ident = {t.id: t.identificacao for t in resumo}
        normal = defaultdict(list)
        for t in resumo:
            normal[normalizar_busca(t.identificacao).replace(" ", "").replace("-", "")].append(t)
        for grupo in normal.values():
            if len(grupo) > 1:
                nomes = ", ".join(t.identificacao for t in grupo)
                self._add(ALERTA, "Torres", "Identificações parecidas", nomes,
                          f"As torres {nomes} diferem só por hífen, espaço, acento ou maiúsculas — "
                          "pode ser a mesma torre cadastrada duas vezes.",
                          "Confira e exclua a duplicada (ou renomeie para deixar claro).",
                          ("TORRE", grupo[1].id))
        for t in resumo:
            completo = ctx.torres.obter(t.id)
            nome = t.identificacao
            trecho = t.valores.get(c_trecho.id, "") if c_trecho else ""
            tipo = t.valores.get(c_tipo.id, "") if c_tipo else ""
            if c_trecho and not trecho:
                self._add(ALERTA, "Torres", "Torre sem trecho", nome,
                          "O trecho não foi informado; a torre fica fora dos filtros e do "
                          "agrupamento por trecho.", "Abra a torre → Editar → informe o trecho.",
                          ("TORRE", t.id))
            elif trecho and trechos_lista and trecho.lower() not in trechos_lista:
                self._add(INFO, "Torres", "Trecho fora da lista", nome,
                          f"O trecho “{trecho}” não está na lista de trechos pré-definidos "
                          "(possível erro de digitação).",
                          "Corrija na torre ou acrescente o trecho em Cadastros → Pré-definições.",
                          ("TORRE", t.id))
            if c_tipo and not tipo:
                self._add(ALERTA, "Torres", "Torre sem tipo", nome,
                          "Sem o tipo de torre, as fundações e os componentes não aparecem.",
                          "Abra a torre → Editar → escolha o tipo de torre.", ("TORRE", t.id))
            elif tipo and tipo.lower() not in tipos:
                self._add(ERRO, "Torres", "Tipo de torre não cadastrado", nome,
                          f"O tipo “{tipo}” não existe em Pré-definições → Tipos de torre.",
                          "Cadastre o tipo ou escolha um tipo existente na torre.",
                          ("TORRE", t.id))
            elif tipo:
                comp = ctx.tipos_torre.por_nome(tipo).componentes()
                vals = completo.componentes or {}
                faltam = [c.rotulo for c in comp if c.fundacao and not (vals.get(c.chave, ("",))[0])]
                if faltam:
                    self._add(INFO, "Torres", "Fundações não informadas", nome,
                              "Sem fundação informada: " + ", ".join(faltam) + ".",
                              "Abra a torre → Editar → preencha as fundações.", ("TORRE", t.id))
            if completo.status_inspecao == "INSPECIONADA":
                if not completo.data_inspecao:
                    self._add(ALERTA, "Torres", "Inspeção sem data", nome,
                              "A torre está marcada como inspecionada, mas sem data da inspeção.",
                              "Abra a torre → Editar → informe a data da inspeção.",
                              ("TORRE", t.id))
                if not completo.inspecionado_por:
                    self._add(INFO, "Torres", "Inspeção sem responsável", nome,
                              "Não consta quem inspecionou a torre.",
                              "Abra a torre → Editar → informe “Inspecionado por”.",
                              ("TORRE", t.id))
            d = _data(completo.data_inspecao)
            if d and d > hoje:
                self._add(ERRO, "Torres", "Data de inspeção no futuro", nome,
                          f"Data da inspeção {formatar_data(completo.data_inspecao)} é posterior "
                          "a hoje.", "Corrija a data da inspeção.", ("TORRE", t.id))
            if completo.status_inspecao != "INSPECIONADA" and t.total_pendencias:
                self._add(ALERTA, "Torres", "Pendências em torre não inspecionada", nome,
                          f"A torre tem {t.total_pendencias} pendência(s) registrada(s), mas está "
                          "como “Não inspecionada”.",
                          "Se a inspeção já foi feita, marque a torre como inspecionada.",
                          ("TORRE", t.id))
            for c in campos:
                if c.obrigatorio and not (t.valores.get(c.id) or "").strip():
                    self._add(ERRO, "Torres", "Campo obrigatório vazio", nome,
                              f"O campo obrigatório “{c.rotulo}” está vazio.",
                              "Abra a torre → Editar → preencha o campo.", ("TORRE", t.id))

    # ------------------------------------------------------------------ pendências
    def _pendencias(self):
        ctx, hoje = self.ctx, self.hoje
        tipos_validos = set(tp.ids())
        pend = ctx.pendencias.listar_todas()
        self._pend = pend
        titulos = defaultdict(list)
        for p in pend:
            onde = f"{p.torre_identificacao} · {p.codigo}"
            ref = ("PENDENCIA", p.torre_id, p.id)
            aberta = p.status not in FECHADOS
            di, dp, dr = _data(p.data_identificacao), _data(p.data_prevista_resolucao), \
                _data(p.data_resolucao)
            if p.classificacao not in tipos_validos:
                self._add(ERRO, "Pendências", "Tipo de pendência inexistente", onde,
                          f"O tipo “{p.classificacao}” não existe mais.",
                          "Edite a pendência e escolha um tipo válido.", ref)
            if not di:
                self._add(ERRO, "Pendências", "Sem data de identificação", onde,
                          "A data de identificação está vazia ou inválida.",
                          "Edite a pendência e informe a data.", ref)
            elif di > hoje:
                self._add(ERRO, "Pendências", "Identificação no futuro", onde,
                          f"Identificada em {formatar_data(p.data_identificacao)}, depois de hoje.",
                          "Corrija a data de identificação.", ref)
            if di and dp and dp < di:
                self._add(ERRO, "Pendências", "Prazo antes da identificação", onde,
                          f"Prazo {formatar_data(p.data_prevista_resolucao)} é anterior à "
                          f"identificação ({formatar_data(p.data_identificacao)}).",
                          "Corrija o prazo proposto ou a data de identificação.", ref)
            if di and dr and dr < di:
                self._add(ERRO, "Pendências", "Resolução antes da identificação", onde,
                          f"Resolvida em {formatar_data(p.data_resolucao)}, antes de ter sido "
                          "identificada.", "Corrija as datas.", ref)
            if dr and dr > hoje:
                self._add(ERRO, "Pendências", "Resolução no futuro", onde,
                          f"Data de resolução {formatar_data(p.data_resolucao)} é posterior a hoje.",
                          "Corrija a data de resolução.", ref)
            if aberta:
                if not dp:
                    self._add(ALERTA, "Pendências", "Pendência aberta sem prazo", onde,
                              "Sem prazo proposto, a pendência não gera alertas de vencimento.",
                              "Edite a pendência e informe a data proposta para resolução.", ref)
                elif dp < hoje - timedelta(days=30):
                    self._add(ALERTA, "Pendências", "Vencida há mais de 30 dias", onde,
                              f"Prazo venceu em {formatar_data(p.data_prevista_resolucao)} "
                              f"({(hoje - dp).days} dias).",
                              "Atualize o prazo, registre a solução ou cancele a pendência.", ref)
                if not p.responsavel:
                    self._add(ALERTA, "Pendências", "Pendência aberta sem responsável", onde,
                              "Ninguém está designado para resolver a pendência.",
                              "Edite a pendência e informe o responsável.", ref)
                if p.qtd_solucoes:
                    self._add(ALERTA, "Pendências", "Solução registrada, mas pendência aberta", onde,
                              f"Há {p.qtd_solucoes} solução(ões) registrada(s) e a pendência "
                              f"continua “{p.status.replace('_', ' ').lower()}”.",
                              "Se a solução foi verificada, marque a pendência como sanada.", ref)
            if p.status == "SANADA":
                if not p.qtd_solucoes:
                    self._add(ERRO, "Pendências", "Sanada sem solução registrada", onde,
                              "A pendência está como sanada, mas não há registro da solução nem "
                              "evidências.", "Use “Cadastrar solução para essa pendência”.", ref)
                if not dr:
                    self._add(ALERTA, "Pendências", "Sanada sem data de resolução", onde,
                              "Sem a data de resolução, o tempo médio de resolução fica errado.",
                              "Edite a pendência/solução e informe a data.", ref)
            if not p.qtd_anexos:
                self._add(INFO, "Pendências", "Pendência sem evidência", onde,
                          "Nenhuma foto, vídeo ou documento anexado.",
                          "Edite a pendência e anexe evidências.", ref)
            if not (p.categoria or "").strip():
                self._add(INFO, "Pendências", "Sem categoria", onde,
                          "A categoria não foi informada (usada nos filtros e no dashboard).",
                          "Edite a pendência e escolha a categoria.", ref)
            if not (p.gravidade or "").strip():
                self._add(INFO, "Pendências", "Sem gravidade", onde,
                          "A gravidade não foi informada.", "Edite a pendência e escolha a gravidade.",
                          ref)
            if not (p.descricao or "").strip():
                self._add(INFO, "Pendências", "Sem descrição", onde,
                          "Só há o título; a descrição ajuda quem vai resolver.",
                          "Edite a pendência e descreva o problema.", ref)
            if aberta:
                titulos[(p.torre_id, normalizar_busca(p.titulo))].append(p)
        for (tid, _), lista in titulos.items():
            if len(lista) > 1:
                cods = ", ".join(p.codigo for p in lista)
                self._add(ALERTA, "Pendências", "Pendências repetidas",
                          f"{lista[0].torre_identificacao} · {cods}",
                          f"{len(lista)} pendências abertas com o mesmo título "
                          f"(“{lista[0].titulo}”) na mesma torre.",
                          "Confira se não é a mesma pendência cadastrada duas vezes.",
                          ("PENDENCIA", tid, lista[1].id))

    # ------------------------------------------------------------------ programação
    def _programacao(self):
        ctx, hoje = self.ctx, self.hoje
        itens = ctx.programacao.listar()
        ordem = ctx.fases.ids()
        imp_abertas = Counter(p.torre_id for p in getattr(self, "_pend", [])
                              if p.status not in FECHADOS and tp.impeditiva(p.classificacao))
        por_torre = defaultdict(dict)
        for g in itens:
            por_torre[g.torre_id][g.fase] = g
        for g in itens:
            onde = f"{g.torre_identificacao} · {ctx.fases.nome(g.fase)}"
            ref = ("PROGRAMACAO", g.id)
            if g.fase not in ordem:
                self._add(ERRO, "Programação", "Fase inexistente", onde,
                          f"A fase “{g.fase}” não existe mais.",
                          "Exclua a programação ou recrie a fase.", ref)
                continue
            de = _data(g.data_execucao)
            if g.status == "EXECUTADA":
                if de and de > hoje:
                    self._add(ERRO, "Programação", "Execução no futuro", onde,
                              f"Executada em {formatar_data(g.data_execucao)}, depois de hoje.",
                              "Corrija a data de execução.", ref)
                antes = [f for f in ordem[:ordem.index(g.fase)]
                         if por_torre[g.torre_id].get(f) is None
                         or por_torre[g.torre_id][f].status != "EXECUTADA"]
                if antes:
                    self._add(ALERTA, "Programação", "Fase executada fora de ordem", onde,
                              "Executada antes de: " + ", ".join(ctx.fases.nome(f) for f in antes)
                              + ".", "Confira a sequência ou registre a execução das fases "
                                     "anteriores.", ref)
                for f in ordem[:ordem.index(g.fase)]:
                    ant = por_torre[g.torre_id].get(f)
                    if ant and ant.status == "EXECUTADA" and _data(ant.data_execucao) and de \
                            and _data(ant.data_execucao) > de:
                        self._add(ALERTA, "Programação", "Datas fora de sequência", onde,
                                  f"{ctx.fases.nome(f)} foi executada em "
                                  f"{formatar_data(ant.data_execucao)}, depois desta fase "
                                  f"({formatar_data(g.data_execucao)}).", "Confira as datas.", ref)
            elif g.status == "PROGRAMADA":
                if g.status_exibicao.value == "ATRASADA":
                    self._add(ALERTA, "Programação", "Programação atrasada", onde,
                              f"Programada para {formatar_data(g.data_prevista)} e ainda sem "
                              "execução registrada.",
                              "Registre a execução ou reprograme a data.", ref)
                if imp_abertas.get(g.torre_id) and g.fase == ordem[-1]:
                    self._add(ALERTA, "Programação", "Programada com pendência impeditiva", onde,
                              f"A torre tem {imp_abertas[g.torre_id]} pendência(s) impeditiva(s) "
                              "aberta(s).", "Resolva as pendências antes da data ou reprograme.",
                              ref)
            if not g.responsavel and g.status != "CANCELADA":
                self._add(INFO, "Programação", "Sem responsável / equipe", onde,
                          "A programação não tem responsável ou equipe.",
                          "Edite a programação e informe o responsável.", ref)

    # ------------------------------------------------------------------ equipamentos / agenda
    def _equipamentos(self):
        for e in self.ctx.equipamentos.listar():
            onde = e.nome + (f" ({e.codigo})" if e.codigo else "")
            ref = ("EQUIPAMENTO", e.id)
            sit = e.situacao_calibracao()
            if sit == "VENCIDA":
                self._add(ERRO if (e.situacao or "").lower().startswith("em uso") else ALERTA,
                          "Equipamentos", "Calibração vencida", onde,
                          f"Validade da calibração: {formatar_data(e.validade_calibracao)}"
                          + (f" — situação: {e.situacao}." if e.situacao else "."),
                          "Envie para calibração ou retire de uso; atualize a validade.", ref)
            elif sit == "SEM_DATA":
                self._add(INFO, "Equipamentos", "Calibração sem validade", onde,
                          "O equipamento exige calibração, mas a validade não foi informada.",
                          "Abra o equipamento e informe a validade da calibração.", ref)
            if not e.fases:
                self._add(INFO, "Equipamentos", "Sem fase", onde,
                          "O equipamento não está associado a nenhuma fase.",
                          "Abra o equipamento e marque as fases em que será usado.", ref)
            if not e.responsavel:
                self._add(INFO, "Equipamentos", "Sem responsável", onde,
                          "Nenhum responsável informado.", "Abra o equipamento e informe.", ref)

    def _agenda(self):
        for ev in self.ctx.agenda.listar():
            if ev.atrasado:
                self._add(INFO, "Agenda", "Evento passado não concluído",
                          f"{formatar_data(ev.data)} · {ev.titulo}",
                          "A data já passou e o evento não foi marcado como concluído.",
                          "Marque como concluído ou ajuste a data.", ("EVENTO", ev.id))

    # ------------------------------------------------------------------ anexos
    def _anexos(self):
        ctx = self.ctx
        rows = ctx.db.query("SELECT * FROM anexos")
        from ..data.repositories.pendencias import Anexo
        nomes = {p.id: f"{p.torre_identificacao} · {p.codigo}" for p in getattr(self, "_pend", [])}
        faltando = 0
        for r in rows:
            a = Anexo(r["id"], r["entidade"], r["entidade_id"], r["nome_original"],
                      r["caminho_relativo"])
            try:
                existe = ctx.anexos.caminho(a).exists()
            except Exception:  # noqa: BLE001
                existe = True
            if not existe:
                faltando += 1
                if faltando <= 50:
                    onde = nomes.get(a.entidade_id, f"{a.entidade.lower()} {a.entidade_id}")
                    self._add(ALERTA, "Anexos", "Arquivo de evidência não encontrado", onde,
                              f"“{a.nome_original}” está registrado, mas o arquivo não existe na "
                              "pasta de anexos (apagado, movido ou ainda sincronizando).",
                              "Verifique a sincronização do OneDrive ou anexe o arquivo de novo.",
                              None)
        if faltando > 50:
            self._add(ALERTA, "Anexos", "Arquivo de evidência não encontrado", "…",
                      f"E mais {faltando - 50} arquivo(s).", "Verifique a pasta de anexos.", None)


def resumo(achados: list[Achado]) -> dict:
    c = Counter(a.nivel for a in achados)
    return {ERRO: c.get(ERRO, 0), ALERTA: c.get(ALERTA, 0), INFO: c.get(INFO, 0)}
