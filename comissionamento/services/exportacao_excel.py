"""Exportação completa para Excel (.xlsx) com openpyxl."""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from ..core import tipos_pendencia as tp
from ..core.enums import (Classificacao, StatusInspecao, StatusPendencia, TipoCampo)
from ..core.regras import _data, dias_para_prazo, dias_resolucao
from ..data.repositories import historico as historico_mod
from .anexo_service import tipo_arquivo
from .dashboard_service import DashboardService


def _d(iso):
    """Data ISO → date (célula de data de verdade no Excel)."""
    return _data(iso) if iso else None


def _dt(texto):
    try:
        return datetime.fromisoformat(texto) if texto else None
    except ValueError:
        return None


class ExportadorExcel:
    def __init__(self, ctx):
        self.ctx = ctx
        cores = ctx.config.obter("tema.interface")["cores"]
        self.cor = cores.get("primaria", "#1F4E79").lstrip("#").upper()
        self.cab_fill = PatternFill("solid", fgColor=self.cor)
        self.cab_font = Font(bold=True, color="FFFFFF")
        self.titulo_font = Font(bold=True, size=14, color=self.cor)

    # ------------------------------------------------------------------ util
    def _aba(self, wb, nome: str, cabecalho: list[str], linhas: list[list], larguras=None,
             formatos: dict[int, str] | None = None, nome_tabela: str | None = None):
        ws = wb.create_sheet(nome)
        ws.append(cabecalho)
        for linha in linhas:
            ws.append(linha)
        for c in ws[1]:
            c.fill, c.font = self.cab_fill, self.cab_font
            c.alignment = Alignment(vertical="center", wrap_text=True)
        ws.row_dimensions[1].height = 30
        ws.freeze_panes = "A2"
        n_col = len(cabecalho)
        for i in range(1, n_col + 1):
            letra = get_column_letter(i)
            if larguras and i - 1 < len(larguras) and larguras[i - 1]:
                ws.column_dimensions[letra].width = larguras[i - 1]
            else:
                maior = max([len(str(cabecalho[i - 1]))] +
                            [len(str(l[i - 1])) for l in linhas[:300] if i - 1 < len(l)
                             and l[i - 1] is not None])
                ws.column_dimensions[letra].width = min(60, max(10, maior + 2))
        for col, fmt in (formatos or {}).items():
            for row in ws.iter_rows(min_row=2, min_col=col, max_col=col):
                for c in row:
                    c.number_format = fmt
        if linhas:
            ref = f"A1:{get_column_letter(n_col)}{len(linhas) + 1}"
            from ..core.regras import slugify
            tab = Table(displayName="T_" + (nome_tabela or slugify(nome)), ref=ref)
            tab.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=True)
            ws.add_table(tab)
            for c in ws[1]:                       # mantém o cabeçalho com a cor do tema
                c.fill, c.font = self.cab_fill, self.cab_font
        else:
            ws.auto_filter.ref = f"A1:{get_column_letter(n_col)}1"
        return ws

    # ------------------------------------------------------------------ abas
    def exportar(self, destino: Path | None = None, torre_ids: list[int] | None = None) -> Path:
        """Exporta tudo; com torre_ids, só as torres escolhidas (e o que é delas)."""
        ctx = self.ctx
        agora = datetime.now()
        sufixo = f"_{len(torre_ids)}_torres" if torre_ids is not None else ""
        destino = Path(destino or ctx.paths.exportacoes /
                       f"Comissionamento_LT{sufixo}_{agora:%Y%m%d-%H%M%S}.xlsx")
        filtro = set(torre_ids) if torre_ids is not None else None
        destino.parent.mkdir(parents=True, exist_ok=True)
        wb = Workbook()
        wb.remove(wb.active)
        DATA = "DD/MM/YYYY"

        campos = ctx.campos.listar(True)
        torres = [t for t in ctx.torres.listar_resumo() if filtro is None or t.id in filtro]
        ident = {t.id: t.identificacao for t in torres}
        pend = [p for p in ctx.pendencias.listar_todas() if p.torre_id in ident]

        # ---- Resumo
        ind = DashboardService(ctx).calcular()
        ws = wb.create_sheet("Resumo")
        projeto = ctx.config.obter("projeto") or {}
        ws["A1"] = "Comissionamento LT Simplificado — exportação de dados"
        ws["A1"].font = self.titulo_font
        ws["A2"] = (f"{projeto.get('nome_lt') or ''}  Gerado em {agora:%d/%m/%Y %H:%M}"
                    + (f" por {historico_mod.USUARIO_ATUAL}" if historico_mod.USUARIO_ATUAL else ""))
        itens = [
            ("Torres cadastradas", ind.torres_total),
            ("Torres inspecionadas", ind.torres_inspecionadas),
            ("% inspecionadas", ind.pct_inspecionadas / 100),
            ("Torres com pendência impeditiva aberta", ind.torres_impeditivas),
            ("Torres só com pendência não impeditiva aberta", ind.torres_nao_impeditivas),
            ("Torres liberadas", ind.torres_por_status.get("LIBERADA", 0)),
            ("Pendências — total", ind.pend_total),
            ("Pendências abertas", ind.pend_abertas),
            *[(f"Abertas — {nome}", n) for _, nome, n in ind.por_tipo_pendencia],
            ("  impeditivas abertas", ind.pend_abertas_imp),
            ("  não impeditivas abertas", ind.pend_abertas_nimp),
            ("Pendências sanadas", ind.pend_sanadas),
            ("Pendências canceladas", ind.pend_canceladas),
            ("Abertas com prazo vencido", ind.pend_vencidas),
            ("Abertas perto do prazo", ind.pend_a_vencer),
            ("Tempo médio de resolução (dias)", round(ind.tempo_medio, 1) if ind.tempo_medio is not None else "—"),
            ("  impeditivas (dias)", round(ind.tempo_medio_imp, 1) if ind.tempo_medio_imp is not None else "—"),
            ("  não impeditivas (dias)", round(ind.tempo_medio_nimp, 1) if ind.tempo_medio_nimp is not None else "—"),
            ("Resolvidas dentro do prazo", (ind.no_prazo_pct / 100) if ind.no_prazo_pct is not None else "—"),
        ]
        if filtro is not None:
            itens.insert(0, ("Torres incluídas nesta exportação", len(torres)))
        for fid, d in ind.fases.items():
            itens.append((f"{d['nome']} — executadas", d.get("executadas", 0)))
            itens.append((f"{d['nome']} — atrasadas", d.get("atrasadas", 0)))
        for i, (rot, val) in enumerate(itens, start=4):
            ws.cell(i, 1, rot)
            c = ws.cell(i, 2, val)
            if rot.startswith("%") or rot.startswith("Resolvidas dentro"):
                c.number_format = "0.0%"
            ws.cell(i, 1).border = ws.cell(i, 2).border = Border(bottom=Side(style="thin",
                                                                              color="D5DBE3"))
        ws.column_dimensions["A"].width = 46
        ws.column_dimensions["B"].width = 16
        for c in ws["B"]:
            c.alignment = Alignment(horizontal="right")

        # ---- Torres (colunas dinâmicas)
        cab = (["Torre", "Sigla", "Ordem", "Status (sinalização)", "Status de inspeção", "Data da inspeção",
                "Inspecionado por"] + [c.rotulo for c in campos] +
               ["Pendências (total)", "Impeditivas abertas", "Não impeditivas abertas"])
        linhas = []
        for t in torres:
            completo = ctx.torres.obter(t.id)
            linha = [t.identificacao, t.sigla or "", t.ordem, ctx.torres.status(t).label,
                     StatusInspecao(t.status_inspecao).label, _d(completo.data_inspecao),
                     completo.inspecionado_por]
            for c in campos:
                v = t.valores.get(c.id, "")
                if c.tipo == TipoCampo.DATA.value:
                    v = _d(v)
                elif c.tipo == TipoCampo.NUMERO.value and v:
                    try:
                        v = float(str(v).replace(",", "."))
                    except ValueError:
                        pass
                linha.append(v)
            linha += [t.total_pendencias, t.impeditivas_abertas, t.nao_impeditivas_abertas]
            linhas.append(linha)
        fmts = {5: DATA}
        for i, c in enumerate(campos):
            if c.tipo == TipoCampo.DATA.value:
                fmts[7 + i] = DATA
        self._aba(wb, "Torres", cab, linhas, formatos=fmts)

        # ---- Pendências
        cab = ["Torre", "Nº", "Título", "Classificação", "Gravidade", "Status", "Categoria", "Local",
               "Descrição", "Data de identificação", "Identificada por", "Responsável",
               "Data proposta", "Data de resolução", "Dias para o prazo (negativo = atrasada)",
               "Dias para resolver", "Evidências", "Soluções"]
        linhas = []
        for p in pend:
            aberta = StatusPendencia(p.status) not in (StatusPendencia.SANADA,
                                                         StatusPendencia.CANCELADA)
            linhas.append([p.torre_identificacao, p.codigo, p.titulo,
                           tp.rotulo(p.classificacao), p.gravidade,
                           StatusPendencia(p.status).label,
                           p.categoria, p.local, p.descricao, _d(p.data_identificacao),
                           p.identificado_por, p.responsavel, _d(p.data_prevista_resolucao),
                           _d(p.data_resolucao),
                           dias_para_prazo(p.data_prevista_resolucao) if aberta else None,
                           dias_resolucao(p.data_identificacao, p.data_resolucao),
                           p.qtd_anexos, p.qtd_solucoes])
        self._aba(wb, "Pendências", cab, linhas,
                  larguras=[10, 7, 40, 15, 12, 16, 18, 14, 50, 13, 18, 18, 13, 13, 14, 12, 10, 10],
                  formatos={10: DATA, 13: DATA, 14: DATA})

        # ---- Componentes (pés, estais, mastros, fases, cabos)
        tipo_cid = next((c.id for c in campos if c.chave == "tipo_torre"), None)
        linhas = []
        for t in torres:
            comp_vals = ctx.tipos_torre.valores_componentes(t.id)
            tipo = t.valores.get(tipo_cid, "") if tipo_cid else ""
            for c in ctx.tipos_torre.componentes_da_torre(t.id, tipo):
                v, obs = comp_vals.get(c.chave, ("", ""))
                linhas.append([t.identificacao, tipo, c.rotulo,
                               "Fundação" if c.fundacao else "Especificação", v, obs])
        self._aba(wb, "Componentes", ["Torre", "Tipo de torre", "Componente", "Informação",
                                      "Valor", "Observação"], linhas,
                  larguras=[10, 26, 22, 14, 26, 40])

        # ---- Soluções
        cab = ["Torre", "Pendência", "Título da pendência", "Data da solução", "Descrição",
               "Executado por", "Verificado por", "Data da verificação", "Evidências"]
        linhas = []
        for p in pend:
            for s in ctx.pendencias.solucoes(p.id):
                linhas.append([p.torre_identificacao, p.codigo, p.titulo, _d(s.data_solucao),
                               s.descricao, s.executado_por, s.verificado_por,
                               _d(s.data_verificacao), len(ctx.anexos.listar("SOLUCAO", s.id))])
        self._aba(wb, "Soluções", cab, linhas, larguras=[10, 10, 36, 13, 60, 20, 20, 13, 10],
                  formatos={4: DATA, 8: DATA})

        # ---- Anexos (com link)
        cab = ["Torre", "Pendência", "Origem", "Arquivo", "Tipo", "Tamanho (KB)", "Anexado em",
               "Caminho na pasta de dados", "SHA-256"]
        linhas, links = [], []
        for p in pend:
            fontes = [("Evidência da pendência", a) for a in ctx.anexos.listar("PENDENCIA", p.id)]
            for s in ctx.pendencias.solucoes(p.id):
                fontes += [(f"Solução de {s.data_solucao[:10]}", a)
                           for a in ctx.anexos.listar("SOLUCAO", s.id)]
            for origem, a in fontes:
                linhas.append([p.torre_identificacao, p.codigo, origem, a.nome_original,
                               tipo_arquivo(a.nome_original).capitalize(),
                               round((a.tamanho_bytes or 0) / 1024, 1), _dt(a.criado_em),
                               a.caminho_relativo, a.sha256])
                links.append(ctx.anexos.caminho(a))
        ws = self._aba(wb, "Anexos", cab, linhas, larguras=[10, 10, 24, 36, 11, 12, 17, 70, 20],
                       formatos={7: "DD/MM/YYYY HH:MM"})
        for i, caminho in enumerate(links, start=2):
            c = ws.cell(i, 4)
            c.hyperlink = str(caminho.resolve())
            c.font = Font(color="0563C1", underline="single")

        # ---- Programação
        cab = ["Torre", "Fase", "Situação", "Data programada", "Hora", "Data de execução",
               "Responsável / equipe", "Observações"]
        linhas = [[g.torre_identificacao, ctx.fases.nome(g.fase), g.status_exibicao.label,
                   _d(g.data_prevista), g.hora, _d(g.data_execucao), g.responsavel, g.observacoes]
                  for g in ctx.programacao.listar() if g.torre_id in ident]
        self._aba(wb, "Programação", cab, linhas, larguras=[10, 24, 13, 15, 8, 15, 24, 50],
                  formatos={4: DATA, 6: DATA})

        # ---- Agenda e equipamentos (exportação completa)
        if filtro is None:
            linhas = [[_d(e.data), e.hora, _d(e.data_fim), e.tipo, e.titulo, e.descricao,
                       e.responsavel, e.local, e.torre_identificacao,
                       "Sim" if e.concluido else "Não"] for e in ctx.agenda.listar()]
            self._aba(wb, "Agenda", ["Data", "Hora", "Até", "Tipo", "Título", "Descrição",
                                     "Responsável", "Local", "Torre", "Concluído"], linhas,
                      larguras=[12, 7, 12, 14, 34, 44, 20, 18, 10, 10],
                      formatos={1: DATA, 3: DATA})
            from .equipamento_service import DIAS_ALERTA_CALIBRACAO  # noqa: F401
            rot_cal = {"OK": "Em dia", "A_VENCER": "Vence em até 30 dias", "VENCIDA": "Vencida",
                       "NA": "Não se aplica", "SEM_DATA": "Sem data de validade"}
            linhas = [[e.nome, e.codigo, ", ".join(ctx.fases.nome(f) for f in e.fases),
                       e.quantidade, e.situacao, e.estado_calibracao, _d(e.data_calibracao),
                       _d(e.validade_calibracao), rot_cal[e.situacao_calibracao()], e.certificado,
                       e.responsavel, e.local_guarda, _d(e.previsao_inicio), _d(e.previsao_fim),
                       e.fabricante_modelo, e.numero_serie, e.descricao, e.observacoes, e.qtd_fotos]
                      for e in ctx.equipamentos.listar()]
            self._aba(wb, "Equipamentos",
                      ["Equipamento", "Código", "Fases", "Qtd.", "Situação", "Calibração",
                       "Data da calibração", "Validade", "Situação da calibração", "Certificado",
                       "Responsável", "Local de guarda", "Uso previsto de", "até",
                       "Fabricante / modelo", "Nº de série", "Descrição", "Observações", "Fotos"],
                      linhas, formatos={7: DATA, 8: DATA, 13: DATA, 14: DATA})

        # ---- Campos
        cab = ["Campo", "Tipo", "Grupo", "Obrigatório", "No botão", "No PDF", "Situação", "Opções"]
        linhas = [[c.rotulo, TipoCampo(c.tipo).label, c.grupo, "Sim" if c.obrigatorio else "Não",
                   "Sim" if c.exibir_no_card else "Não", "Sim" if c.exibir_no_pdf else "Não",
                   "Ativo" if c.ativo else "Oculto", "; ".join(c.opcoes)]
                  for c in ctx.campos.listar(False)]
        self._aba(wb, "Campos", cab, linhas)

        wb.active = 0
        return self._salvar(wb, destino)

    def _salvar(self, wb, destino: Path) -> Path:
        wb.properties.creator = historico_mod.USUARIO_ATUAL or "Comissionamento LT"
        wb.properties.title = "Comissionamento LT Simplificado"
        wb.save(destino)
        return destino

    def exportar_programacao(self, de: str, ate: str, fases: list[str] | None = None,
                             destino: Path | None = None) -> Path:
        ctx = self.ctx
        agora = datetime.now()
        destino = Path(destino or ctx.paths.exportacoes /
                       f"Programacao_{de}_a_{ate}_{agora:%H%M%S}.xlsx")
        destino.parent.mkdir(parents=True, exist_ok=True)
        wb = Workbook()
        wb.remove(wb.active)
        trecho_cid = next((c.id for c in ctx.campos.listar(False) if c.chave == "trecho"), None)
        trechos = {t.id: t.valores.get(trecho_cid, "") for t in ctx.torres.listar_resumo()} \
            if trecho_cid else {}
        itens = sorted(ctx.programacao.no_periodo(de, ate, fases),
                       key=lambda p: (p.data_referencia, p.hora or "99", ctx.fases.ids().index(p.fase)
                                      if p.fase in ctx.fases.ids() else 9, p.torre_ordem))
        linhas = [[_d(p.data_referencia), _d(p.data_referencia).strftime("%a") if _d(p.data_referencia) else "",
                   p.hora, ctx.fases.nome(p.fase), p.torre_identificacao, trechos.get(p.torre_id, ""),
                   p.status_exibicao.label, _d(p.data_prevista), _d(p.data_execucao),
                   p.responsavel, p.observacoes] for p in itens]
        ws = self._aba(wb, "Programação", ["Data", "Dia", "Hora", "Fase", "Torre", "Trecho", "Situação",
                                           "Data programada", "Data de execução",
                                           "Responsável / equipe", "Observações"], linhas,
                       larguras=[12, 6, 7, 24, 10, 16, 13, 15, 15, 24, 40],
                       formatos={1: "DD/MM/YYYY", 8: "DD/MM/YYYY", 9: "DD/MM/YYYY"})
        capa = wb.create_sheet("Período", 0)
        capa["A1"] = f"Programação de {_d(de):%d/%m/%Y} a {_d(ate):%d/%m/%Y}"
        capa["A1"].font = self.titulo_font
        capa["A2"] = ("Fases: " + (", ".join(ctx.fases.nome(f) for f in fases) if fases
                                   else "todas") + f" · {len(itens)} atividade(s)")
        capa["A3"] = f"Gerado em {agora:%d/%m/%Y %H:%M}"
        capa.column_dimensions["A"].width = 80
        # resumo por dia e fase
        cont = {}
        for p in itens:
            k = (p.data_referencia[:10], ctx.fases.nome(p.fase))
            cont[k] = cont.get(k, 0) + 1
        self._aba(wb, "Resumo por dia", ["Data", "Fase", "Torres"],
                  [[_d(d), f, n] for (d, f), n in sorted(cont.items())],
                  larguras=[12, 26, 10], formatos={1: "DD/MM/YYYY"})
        return self._salvar(wb, destino)
