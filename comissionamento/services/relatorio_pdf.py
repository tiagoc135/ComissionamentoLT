"""Relatório PDF padronizado por torre (ReportLab).

Cabeçalho em todas as páginas: até 3 logomarcas + título + bloco no canto superior direito com
Código / Revisão / Data (cada um pode ser ocultado; data vazia = data de geração).
Conteúdo: dados cadastrais, programação, resumo, lista de pendências e detalhamento de cada
pendência (abertas e encerradas) com evidências e soluções.
"""
from __future__ import annotations

import re
import tempfile
from datetime import date, datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

from ..core import tipos_pendencia as tp
from ..core.enums import (Classificacao, STATUS_PENDENCIA_FECHADOS, StatusInspecao,
                          StatusPendencia, TipoCampo)
from ..core.regras import calcular_status_torre, formatar_data
from ..data.repositories import historico as historico_mod
from .anexo_service import tamanho_legivel, tipo_arquivo

MARGEM = 14 * mm
ALTURA_CABECALHO = 30 * mm
LARGURA_UTIL = A4[0] - 2 * MARGEM


def _c(hexa: str, padrao: str = "#000000"):
    try:
        return colors.HexColor(hexa or padrao)
    except Exception:
        return colors.HexColor(padrao)


def _clarear(hexa: str, fator: float) -> colors.Color:
    c = _c(hexa)
    return colors.Color(c.red + (1 - c.red) * fator, c.green + (1 - c.green) * fator,
                        c.blue + (1 - c.blue) * fator)


def _t(texto) -> str:
    """Texto seguro para Paragraph (escapa e mantém quebras de linha)."""
    return escape(str(texto or "")).replace("\n", "<br/>")


def nome_arquivo_seguro(texto: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", texto).strip("_") or "torre"


class _CanvasNumerado(rl_canvas.Canvas):
    """Permite escrever 'Página X de Y' no rodapé."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._paginas = []

    def showPage(self):
        self._paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._paginas)
        for estado in self._paginas:
            self.__dict__.update(estado)
            self.setFont("Helvetica", 7.5)
            self.setFillColor(colors.HexColor("#5B6573"))
            self.drawRightString(A4[0] - MARGEM, 8 * mm, f"Página {self._pageNumber} de {total}")
            super().showPage()
        super().save()


class GeradorRelatorio:
    def __init__(self, ctx):
        self.ctx = ctx
        cfg = ctx.config
        tema_pdf = cfg.obter("tema.pdf") or {}
        self.cores = (cfg.obter("tema.interface")["cores"] if tema_pdf.get("usar_tema_interface", True)
                      else tema_pdf.get("cores")) or cfg.obter("tema.interface")["cores"]
        self.cab = cfg.obter("pdf.cabecalho") or {}
        self.projeto = cfg.obter("projeto") or {}
        self.sinal = cfg.obter("sinalizacao") or {}
        self.logos = [ctx.paths.absoluto(l["arquivo"]) for l in (cfg.obter("logos") or [])
                      if l.get("arquivo") and l.get("no_pdf")
                      and ctx.paths.absoluto(l["arquivo"]).exists()][:3]
        self.gerado_em = datetime.now()
        self._tmp = Path(tempfile.mkdtemp(prefix="relpdf_"))
        self._estilos()

    # ------------------------------------------------------------------ estilos
    def _estilos(self):
        c = self.cores
        tx, tx2, p = _c(c.get("texto"), "#1E2329"), _c(c.get("texto_secundario"), "#5B6573"), \
            _c(c.get("primaria"), "#1F4E79")
        self.cor_p, self.cor_tx, self.cor_tx2 = p, tx, tx2
        self.cor_borda = _c(c.get("borda"), "#D5DBE3")
        self.cor_fundo_claro = _clarear(c.get("primaria", "#1F4E79"), 0.90)
        base = dict(fontName="Helvetica", fontSize=8.5, leading=11, textColor=tx)
        self.s_normal = ParagraphStyle("n", **base)
        self.s_peq = ParagraphStyle("p", **{**base, "fontSize": 7.5, "leading": 9.5,
                                            "textColor": tx2})
        self.s_rot = ParagraphStyle("r", **{**base, "fontSize": 7, "leading": 9, "textColor": tx2})
        self.s_cel = ParagraphStyle("c", **{**base, "fontSize": 7.8, "leading": 9.6})
        self.s_cel_b = ParagraphStyle("cb", **{**base, "fontSize": 7.8, "leading": 9.6,
                                               "fontName": "Helvetica-Bold"})
        self.s_cel_h = ParagraphStyle("ch", **{**base, "fontSize": 7.6, "leading": 9.4,
                                               "fontName": "Helvetica-Bold",
                                               "textColor": colors.white})
        self.s_h1 = ParagraphStyle("h1", **{**base, "fontName": "Helvetica-Bold", "fontSize": 16,
                                            "leading": 20, "textColor": p})
        self.s_h2 = ParagraphStyle("h2", **{**base, "fontName": "Helvetica-Bold", "fontSize": 11,
                                            "leading": 14, "textColor": p, "spaceBefore": 10,
                                            "spaceAfter": 5})
        self.s_h3 = ParagraphStyle("h3", **{**base, "fontName": "Helvetica-Bold", "fontSize": 9,
                                            "leading": 12, "textColor": tx, "spaceBefore": 6,
                                            "spaceAfter": 3})
        self.s_leg = ParagraphStyle("lg", **{**base, "fontSize": 6.5, "leading": 8,
                                             "textColor": tx2, "alignment": TA_CENTER})

    def _tabela(self, dados, larguras, cabecalho=True, zebra=True, estilo_extra=None):
        t = Table(dados, colWidths=larguras, repeatRows=1 if cabecalho else 0)
        st = [("VALIGN", (0, 0), (-1, -1), "TOP"),
              ("LINEBELOW", (0, 0), (-1, -1), 0.3, self.cor_borda),
              ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
              ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
        if cabecalho:
            st += [("BACKGROUND", (0, 0), (-1, 0), self.cor_p)]
        if zebra:
            ini = 1 if cabecalho else 0
            for i in range(ini, len(dados)):
                if (i - ini) % 2 == 1:
                    st.append(("BACKGROUND", (0, i), (-1, i), self.cor_fundo_claro))
        t.setStyle(TableStyle(st + (estilo_extra or [])))
        return t

    # ------------------------------------------------------------------ página
    def _desenhar_pagina(self, canv, doc):
        canv.saveState()
        topo = A4[1] - MARGEM
        x = MARGEM
        # logos
        for logo in self.logos:
            try:
                img = ImageReader(str(logo))
                iw, ih = img.getSize()
                h = 15 * mm
                w = min(34 * mm, h * iw / ih)
                h = w * ih / iw
                canv.drawImage(img, x, topo - 17 * mm + (15 * mm - h) / 2, w, h, mask="auto")
                x += w + 4 * mm
            except Exception:
                continue
        # bloco do canto superior direito
        linhas = []
        if self.cab.get("mostrar_codigo", True):
            linhas.append(("Código", self.cab.get("codigo") or "—"))
        if self.cab.get("mostrar_revisao", True):
            linhas.append(("Revisão", self.cab.get("revisao") or "—"))
        if self.cab.get("mostrar_data", True):
            linhas.append(("Data", formatar_data(self.cab.get("data")) if self.cab.get("data")
                           else self.gerado_em.strftime("%d/%m/%Y")))
        larg_bloco = 58 * mm
        if linhas:
            alt_l = 5.2 * mm
            bx, by = A4[0] - MARGEM - larg_bloco, topo - len(linhas) * alt_l
            canv.setStrokeColor(self.cor_p)
            canv.setLineWidth(0.8)
            canv.rect(bx, by, larg_bloco, len(linhas) * alt_l)
            for i, (rot, val) in enumerate(linhas):
                y = topo - (i + 1) * alt_l
                canv.setFillColor(self.cor_fundo_claro)
                canv.rect(bx, y, 18 * mm, alt_l, stroke=0, fill=1)
                canv.setFillColor(self.cor_tx2)
                canv.setFont("Helvetica-Bold", 7)
                canv.drawString(bx + 2 * mm, y + 1.7 * mm, rot)
                canv.setFillColor(self.cor_tx)
                canv.setFont("Helvetica", 8)
                canv.drawString(bx + 20 * mm, y + 1.7 * mm, str(val)[:34])
                if i:
                    canv.setStrokeColor(self.cor_borda)
                    canv.line(bx, y + alt_l, bx + larg_bloco, y + alt_l)
            canv.setStrokeColor(self.cor_p)
            canv.line(bx + 18 * mm, by, bx + 18 * mm, topo)
        # título (quebra em até 2 linhas) + subtítulo + torre
        larg_titulo = A4[0] - MARGEM - (larg_bloco + 4 * mm if linhas else 0) - x
        titulo = self.cab.get("titulo") or "Relatório de Comissionamento"
        sub = " · ".join(v for v in (self.projeto.get("nome_lt"), self.projeto.get("empresa")) if v)
        torre = getattr(doc, "torre_atual", "")
        st_t = ParagraphStyle("ct", fontName="Helvetica-Bold", fontSize=10, leading=12,
                              textColor=self.cor_p)
        st_s = ParagraphStyle("cs", fontName="Helvetica", fontSize=7.5, leading=9,
                              textColor=self.cor_tx2)
        st_r = ParagraphStyle("cr", fontName="Helvetica-Bold", fontSize=9, leading=11,
                              textColor=self.cor_tx)
        y = topo
        for texto, estilo, max_linhas in ((titulo, st_t, 3), (sub, st_s, 1), (torre, st_r, 1)):
            if not texto:
                continue
            par = Paragraph(_t(texto), estilo)
            _, h = par.wrap(larg_titulo, 100)
            if h > estilo.leading * max_linhas:          # corta se passar do limite de linhas
                while texto and h > estilo.leading * max_linhas:
                    texto = texto[:-4]
                    par = Paragraph(_t(texto) + "…", estilo)
                    _, h = par.wrap(larg_titulo, 100)
            par.drawOn(canv, x, y - h)
            y -= h + 1.2 * mm
        # linha
        canv.setStrokeColor(self.cor_p)
        canv.setLineWidth(1.4)
        canv.line(MARGEM, topo - ALTURA_CABECALHO + 8 * mm, A4[0] - MARGEM,
                  topo - ALTURA_CABECALHO + 8 * mm)
        # rodapé
        canv.setLineWidth(0.4)
        canv.setStrokeColor(self.cor_borda)
        canv.line(MARGEM, 12 * mm, A4[0] - MARGEM, 12 * mm)
        canv.setFont("Helvetica", 7.5)
        canv.setFillColor(self.cor_tx2)
        quem = historico_mod.USUARIO_ATUAL
        canv.drawString(MARGEM, 8 * mm, f"Comissionamento LT Simplificado — gerado em "
                                        f"{self.gerado_em:%d/%m/%Y %H:%M}"
                                        + (f" por {quem}" if quem else ""))
        canv.restoreState()

    # ------------------------------------------------------------------ conteúdo
    def _conteudo_torre(self, torre_id: int) -> list:
        ctx = self.ctx
        t = ctx.torres.obter(torre_id)
        pend = ctx.pendencias.listar_por_torre(torre_id)
        abertas = [p for p in pend if StatusPendencia(p.status) not in STATUS_PENDENCIA_FECHADOS]
        imp = sum(1 for p in abertas if tp.impeditiva(p.classificacao))
        status = calcular_status_torre(t.status_inspecao, [p.classificacao for p in abertas])
        cor_st = self.sinal.get(status.value, {}).get("cor", "#555555")
        e = []
        e.append(Paragraph(f"Torre {_t(t.identificacao)}"
                           + (f" <font size=11 color='#5B6573'>({_t(t.sigla)})</font>" if t.sigla else ""),
                           self.s_h1))
        e.append(Paragraph(f"<font color='{cor_st}'><b>{_t(status.label)}</b></font>"
                           f" &nbsp;·&nbsp; {len(pend)} pendência(s): {len(abertas)} aberta(s), "
                           f"{len(pend) - len(abertas)} encerrada(s)", self.s_normal))
        e.append(Spacer(1, 4))

        # dados cadastrais
        e.append(Paragraph("1. Dados da torre", self.s_h2))
        pares = [("Sigla", t.sigla or "—"), ("Status de inspeção", StatusInspecao(t.status_inspecao).label),
                 ("Data da inspeção", formatar_data(t.data_inspecao)),
                 ("Inspecionado por", t.inspecionado_por or "—"),
                 ("Ordem", str(t.ordem))]
        grupos: dict[str, list] = {"Identificação e inspeção": pares}
        for campo in ctx.campos.listar(True):
            if not campo.exibir_no_pdf:
                continue
            v = t.valores.get(campo.id, "") or "—"
            if campo.tipo == TipoCampo.DATA.value and v != "—":
                v = formatar_data(v)
            grupos.setdefault(campo.grupo, []).append((campo.rotulo, v))
        linhas, estilo = [], []
        for grupo, itens in grupos.items():
            estilo.append(("SPAN", (0, len(linhas)), (-1, len(linhas))))
            estilo.append(("BACKGROUND", (0, len(linhas)), (-1, len(linhas)), self.cor_fundo_claro))
            linhas.append([Paragraph(f"<b>{_t(grupo)}</b>", self.s_cel), "", "", ""])
            for i in range(0, len(itens), 2):
                par = itens[i:i + 2] + [("", "")] * (2 - len(itens[i:i + 2]))
                linhas.append([Paragraph(_t(par[0][0]), self.s_rot), Paragraph(_t(par[0][1]), self.s_cel),
                               Paragraph(_t(par[1][0]), self.s_rot), Paragraph(_t(par[1][1]), self.s_cel)])
        if t.observacoes:
            estilo.append(("SPAN", (1, len(linhas)), (-1, len(linhas))))
            linhas.append([Paragraph("Observações", self.s_rot), Paragraph(_t(t.observacoes), self.s_cel),
                           "", ""])
        lw = LARGURA_UTIL
        e.append(self._tabela(linhas, [lw * .17, lw * .33, lw * .17, lw * .33], cabecalho=False,
                              zebra=False, estilo_extra=estilo))

        # componentes (tipo de torre)
        tipo_cid = next((c.id for c in ctx.campos.listar(False) if c.chave == "tipo_torre"), None)
        tipo_nome = t.valores.get(tipo_cid, "") if tipo_cid else ""
        comps = ctx.tipos_torre.componentes_da_torre(torre_id, tipo_nome)
        if comps:
            tipo = ctx.tipos_torre.por_nome(tipo_nome)
            e.append(Paragraph("Estrutura, fundações e componentes"
                               + (f" — {_t(tipo.nome)} ({_t(tipo.resumo())})" if tipo else ""),
                               self.s_h3))
            vals = t.componentes or {}
            dados = [[Paragraph(x, self.s_cel_h) for x in ("Componente", "Fundação / especificação",
                                                           "Observação")]]
            for c in comps:
                v, obs = vals.get(c.chave, ("", ""))
                dados.append([Paragraph(_t(c.rotulo), self.s_cel), Paragraph(_t(v) or "—", self.s_cel),
                              Paragraph(_t(obs) or "—", self.s_cel)])
            e.append(self._tabela(dados, [lw * .25, lw * .35, lw * .40]))

        # programação
        prog = ctx.programacao.por_torre(torre_id)
        e.append(Paragraph("2. Programação das fases", self.s_h2))
        dados = [[Paragraph(x, self.s_cel_h) for x in ("Fase", "Situação", "Data programada",
                                                         "Data de execução", "Responsável / equipe")]]
        for f in self.ctx.fases.listar():
            g = prog.get(f.id)
            dados.append([Paragraph(f"{f.ordem}. {_t(f.nome)}", self.s_cel),
                          Paragraph(g.status_exibicao.label if g else "Não programada", self.s_cel),
                          Paragraph(formatar_data(g.data_prevista) if g else "—", self.s_cel),
                          Paragraph(formatar_data(g.data_execucao) if g else "—", self.s_cel),
                          Paragraph(_t(g.responsavel) if g and g.responsavel else "—", self.s_cel)])
        e.append(self._tabela(dados, [lw * .25, lw * .15, lw * .16, lw * .16, lw * .28]))

        # lista de pendências
        e.append(Paragraph("3. Pendências", self.s_h2))
        if not pend:
            e.append(Paragraph("Nenhuma pendência registrada para esta torre.", self.s_normal))
        else:
            cab = ["Nº", "Pendência", "Classificação", "Status", "Identificada", "Prazo",
                   "Resolvida"]
            dados = [[Paragraph(x, self.s_cel_h) for x in cab]]
            ordenadas = sorted(pend, key=lambda p: (p not in abertas, p.numero))
            for p in ordenadas:
                cor = self.sinal.get(p.classificacao, {}).get("cor", "#333333")
                dados.append([
                    Paragraph(p.codigo, self.s_cel_b), Paragraph(_t(p.titulo), self.s_cel),
                    Paragraph(f"<font color='{cor}'><b>{tp.rotulo(p.classificacao)}</b></font>"
                              + (f"<br/><font size=6.5>Gravidade: {_t(p.gravidade)}</font>"
                                 if p.gravidade else ""), self.s_cel),
                    Paragraph(StatusPendencia(p.status).label, self.s_cel),
                    Paragraph(f"{formatar_data(p.data_identificacao)}<br/>"
                              f"<font size=6.5>{_t(p.identificado_por)}</font>", self.s_cel),
                    Paragraph(formatar_data(p.data_prevista_resolucao), self.s_cel),
                    Paragraph(formatar_data(p.data_resolucao), self.s_cel)])
            e.append(self._tabela(dados, [lw * .07, lw * .33, lw * .13, lw * .12, lw * .13,
                                          lw * .11, lw * .11]))
            e.append(Paragraph("4. Detalhamento das pendências", self.s_h2))
            for p in ordenadas:
                e += self._detalhe_pendencia(p)
        return e

    def _detalhe_pendencia(self, p) -> list:
        lw = LARGURA_UTIL
        cor = self.sinal.get(p.classificacao, {}).get("cor", "#333333")
        titulo = Table([[Paragraph(f"<b>{p.codigo} · {_t(p.titulo)}</b>",
                                   ParagraphStyle("t", parent=self.s_normal, fontSize=9.5,
                                                  leading=12))]], colWidths=[lw])
        titulo.setStyle(TableStyle([("LINEBEFORE", (0, 0), (0, 0), 4, _c(cor)),
                                    ("BACKGROUND", (0, 0), (-1, -1), self.cor_fundo_claro),
                                    ("LEFTPADDING", (0, 0), (-1, -1), 7)]))
        info = [("Classificação", tp.rotulo(p.classificacao)),
                ("Status", StatusPendencia(p.status).label),
                ("Identificada em", formatar_data(p.data_identificacao)),
                ("Identificada por", p.identificado_por or "—"),
                ("Responsável", p.responsavel or "—"),
                ("Prazo proposto", formatar_data(p.data_prevista_resolucao)),
                ("Categoria", p.categoria or "—"), ("Local", p.local or "—"),
                ("Gravidade", p.gravidade or "—"),
                ("Resolvida em", formatar_data(p.data_resolucao))]
        linhas = []
        for i in range(0, len(info), 2):
            a, b = info[i], info[i + 1]
            linhas.append([Paragraph(a[0], self.s_rot), Paragraph(_t(a[1]), self.s_cel),
                           Paragraph(b[0], self.s_rot), Paragraph(_t(b[1]), self.s_cel)])
        tab = self._tabela(linhas, [lw * .16, lw * .34, lw * .16, lw * .34], cabecalho=False,
                           zebra=False)
        bloco = [titulo, Spacer(1, 2), tab]
        if p.descricao:
            bloco += [Spacer(1, 3), Paragraph(f"<b>Descrição:</b> {_t(p.descricao)}", self.s_normal)]
        e = [KeepTogether(bloco)]
        e += self._evidencias("PENDENCIA", p.id, "Evidências da pendência")
        for s in self.ctx.pendencias.solucoes(p.id):
            quem = " · ".join(x for x in (
                f"executada por {s.executado_por}" if s.executado_por else "",
                f"verificada por {s.verificado_por}" if s.verificado_por else "",
                f"em {formatar_data(s.data_verificacao)}" if s.data_verificacao else "") if x)
            caixa = Table([[Paragraph(f"<b>Solução registrada em {formatar_data(s.data_solucao)}</b>"
                                      + (f" — {_t(quem)}" if quem else "") + "<br/>"
                                      + _t(s.descricao), self.s_normal)]], colWidths=[lw])
            caixa.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EEF7EE")),
                                       ("LINEBEFORE", (0, 0), (0, 0), 3, colors.HexColor("#2E7D32")),
                                       ("LEFTPADDING", (0, 0), (-1, -1), 7)]))
            e += [Spacer(1, 4), caixa]
            e += self._evidencias("SOLUCAO", s.id, "Evidências da solução")
        e.append(Spacer(1, 10))
        return e

    def _imagem_otimizada(self, caminho: Path) -> Path | None:
        try:
            from PIL import Image as PILImage, ImageOps
            destino = self._tmp / f"{abs(hash(str(caminho)))}.jpg"
            with PILImage.open(caminho) as im:
                im = ImageOps.exif_transpose(im)
                im.thumbnail((1400, 1400))
                im.convert("RGB").save(destino, "JPEG", quality=80)
            return destino
        except Exception:
            return None

    def _evidencias(self, entidade: str, entidade_id: int, titulo: str) -> list:
        anexos = [a for a in self.ctx.anexos.listar(entidade, entidade_id) if a.incluir_no_pdf]
        if not anexos:
            return []
        e = [Paragraph(f"{titulo} ({len(anexos)})", self.s_h3)]
        imagens = [a for a in anexos if tipo_arquivo(a.nome_original) == "imagem"]
        outros = [a for a in anexos if a not in imagens]
        larg_cel = LARGURA_UTIL / 3
        larg = larg_cel - 6 * mm
        celulas = []
        for a in imagens:
            caminho = self.ctx.anexos.caminho(a)
            otim = self._imagem_otimizada(caminho) if caminho.exists() else None
            if otim:
                ir = ImageReader(str(otim))
                iw, ih = ir.getSize()
                w, h = larg, larg * ih / iw
                if h > 52 * mm:
                    h, w = 52 * mm, 52 * mm * iw / ih
                img = Image(str(otim), width=w, height=h)
            else:
                img = Paragraph("(imagem indisponível)", self.s_peq)
            celulas.append([img, Paragraph(_t(a.nome_original), self.s_leg)])
        if celulas:
            linhas = []
            for i in range(0, len(celulas), 3):
                grupo = celulas[i:i + 3]
                grupo += [["", ""]] * (3 - len(grupo))
                linhas.append([_celula_imagem(c, larg) if c[0] != "" else "" for c in grupo])
            t = Table(linhas, colWidths=[larg_cel] * 3)
            t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
            if len(linhas) == 1:                  # título não fica sozinho no fim da página
                e = [KeepTogether([e[0], t])]
            else:
                e.append(t)
        if outros:
            dados = [[Paragraph(x, self.s_cel_h) for x in ("Arquivo", "Tipo", "Tamanho",
                                                           "Anexado em")]]
            for a in outros:
                caminho = self.ctx.anexos.caminho(a)
                link = f"<link href='{caminho.resolve().as_uri()}' color='blue'>" \
                       f"{_t(a.nome_original)}</link>"
                dados.append([Paragraph(link, self.s_cel),
                              Paragraph(tipo_arquivo(a.nome_original).capitalize(), self.s_cel),
                              Paragraph(tamanho_legivel(a.tamanho_bytes), self.s_cel),
                              Paragraph(formatar_data(a.criado_em), self.s_cel)])
            lw = LARGURA_UTIL
            e.append(Spacer(1, 3))
            e.append(self._tabela(dados, [lw * .55, lw * .15, lw * .13, lw * .17]))
            e.append(Paragraph("Vídeos e documentos ficam na pasta de dados (anexos/torres/…); "
                               "o nome é um link para o arquivo.", self.s_peq))
        return e

    # ------------------------------------------------------------------ geração
    def _montar(self, historia: list, destino: Path, rotulo: str) -> Path:
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        doc = BaseDocTemplate(str(destino), pagesize=A4, leftMargin=MARGEM, rightMargin=MARGEM,
                              topMargin=MARGEM + ALTURA_CABECALHO - 6 * mm, bottomMargin=16 * mm,
                              title=rotulo, author=historico_mod.USUARIO_ATUAL or "",
                              creator="Comissionamento LT Simplificado")
        frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
        doc.addPageTemplates([PageTemplate(id="p", frames=[frame],
                                           onPageEnd=self._desenhar_pagina)])
        doc.torre_atual = rotulo
        doc.build(historia, canvasmaker=_CanvasNumerado)
        return destino

    def gerar(self, torre_ids: list[int], destino: Path) -> Path:
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        doc = BaseDocTemplate(str(destino), pagesize=A4, leftMargin=MARGEM, rightMargin=MARGEM,
                              topMargin=MARGEM + ALTURA_CABECALHO - 6 * mm,
                              bottomMargin=16 * mm,
                              title=self.cab.get("titulo") or "Relatório de Comissionamento",
                              author=historico_mod.USUARIO_ATUAL or "",
                              creator="Comissionamento LT Simplificado")
        frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
        # desenha o cabeçalho ao FINAL da página: assim já sabe qual torre está nela
        doc.addPageTemplates([PageTemplate(id="p", frames=[frame],
                                           onPageEnd=self._desenhar_pagina)])
        doc.torre_atual = ""
        historia = []
        for i, tid in enumerate(torre_ids):
            t = self.ctx.torres.obter(tid)
            if not t:
                continue
            if historia:
                historia.append(PageBreak())
            historia.append(_MarcaTorre(f"Torre {t.identificacao}"))
            historia += self._conteudo_torre(tid)
        if not historia:
            raise ValueError("Nenhuma torre para gerar.")
        doc.build(historia, canvasmaker=_CanvasNumerado)
        return destino

    def gerar_torre(self, torre_id: int) -> Path:
        t = self.ctx.torres.obter(torre_id)
        nome = f"Relatorio_{nome_arquivo_seguro(t.identificacao)}_{self.gerado_em:%Y%m%d-%H%M%S}.pdf"
        return self.gerar([torre_id], self.ctx.paths.relatorios / nome)

    def gerar_varias(self, torre_ids: list[int], consolidado: bool, progresso=None) -> list[Path]:
        if consolidado:
            nome = f"Relatorio_{len(torre_ids)}_torres_{self.gerado_em:%Y%m%d-%H%M%S}.pdf"
            return [self.gerar(torre_ids, self.ctx.paths.relatorios / nome)]
        pasta = self.ctx.paths.relatorios / f"Lote_{self.gerado_em:%Y%m%d-%H%M%S}"
        saida = []
        for i, tid in enumerate(torre_ids):
            t = self.ctx.torres.obter(tid)
            saida.append(self.gerar([tid], pasta / f"Relatorio_{nome_arquivo_seguro(t.identificacao)}.pdf"))
            if progresso and progresso(i + 1, len(torre_ids)) is False:
                break
        return saida


class RelatorioProgramacao(GeradorRelatorio):
    """PDF da programação de um período, agrupada por dia (mesmo cabeçalho dos relatórios)."""

    def gerar_periodo(self, de: str, ate: str, fases: list[str] | None = None,
                      destino: Path | None = None) -> Path:
        ctx = self.ctx
        destino = Path(destino or ctx.paths.relatorios /
                       f"Programacao_{de}_a_{ate}_{self.gerado_em:%H%M%S}.pdf")
        ordem = ctx.fases.ids()
        itens = sorted(ctx.programacao.no_periodo(de, ate, fases),
                       key=lambda p: (p.data_referencia, ordem.index(p.fase) if p.fase in ordem
                                      else 9, p.torre_ordem))
        trecho_cid = next((c.id for c in ctx.campos.listar(False) if c.chave == "trecho"), None)
        trechos = {t.id: t.valores.get(trecho_cid, "") for t in ctx.torres.listar_resumo()} \
            if trecho_cid else {}
        lw = LARGURA_UTIL
        h = [Paragraph(f"Programação de {formatar_data(de)} a {formatar_data(ate)}", self.s_h1),
             Paragraph(("Fases: " + ", ".join(_t(ctx.fases.nome(f)) for f in fases)) if fases
                       else "Todas as fases", self.s_normal), Spacer(1, 6)]
        # resumo
        cont = {}
        for p in itens:
            cont.setdefault(p.fase, [0, 0])
            cont[p.fase][0 if p.status == "EXECUTADA" else 1] += 1
        if cont:
            dados = [[Paragraph(x, self.s_cel_h) for x in ("Fase", "Executadas", "Programadas",
                                                           "Total")]]
            for f in ordem:
                if f in cont:
                    ex, pr = cont[f]
                    dados.append([Paragraph(_t(ctx.fases.nome(f)), self.s_cel), str(ex), str(pr),
                                  str(ex + pr)])
            h.append(self._tabela(dados, [lw * .4, lw * .2, lw * .2, lw * .2]))
        dias = {}
        for p in itens:
            dias.setdefault(p.data_referencia[:10], []).append(p)
        if not dias:
            h.append(Paragraph("Nenhuma atividade programada neste período.", self.s_normal))
        nomes_dia = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
        from datetime import date as _date
        for dia, lista in dias.items():
            d = _date.fromisoformat(dia)
            h.append(Paragraph(f"{d:%d/%m/%Y} — {nomes_dia[d.weekday()]} ({len(lista)} atividade(s))",
                               self.s_h2))
            dados = [[Paragraph(x, self.s_cel_h) for x in ("Hora", "Fase", "Torre", "Trecho",
                                                           "Situação", "Responsável / equipe",
                                                           "Observações")]]
            for p in sorted(lista, key=lambda p: p.hora or "99"):
                cor = ctx.fases.cor(p.fase)
                dados.append([Paragraph(p.hora or "—", self.s_cel),
                              Paragraph(f"<font color='{cor}'><b>{_t(ctx.fases.nome(p.fase))}</b></font>",
                                        self.s_cel),
                              Paragraph(_t(p.torre_identificacao), self.s_cel_b),
                              Paragraph(_t(trechos.get(p.torre_id, "")), self.s_cel),
                              Paragraph(p.status_exibicao.label, self.s_cel),
                              Paragraph(_t(p.responsavel or "—"), self.s_cel),
                              Paragraph(_t(p.observacoes or ""), self.s_cel)])
            h.append(self._tabela(dados, [lw * .07, lw * .18, lw * .1, lw * .13, lw * .12, lw * .18,
                                          lw * .22]))
        return self._montar(h, destino, f"Programação {formatar_data(de)} a {formatar_data(ate)}")


class _MarcaTorre(Spacer):
    """Elemento invisível que informa ao cabeçalho qual torre está na página."""

    def __init__(self, texto):
        super().__init__(0, 0)
        self.texto = texto

    def draw(self):
        self.canv._doctemplate.torre_atual = self.texto if hasattr(self.canv, "_doctemplate") \
            else ""


def _cortar(canv, texto: str, fonte: str, tamanho: float, largura: float) -> str:
    if canv.stringWidth(texto, fonte, tamanho) <= largura:
        return texto
    while texto and canv.stringWidth(texto + "…", fonte, tamanho) > largura:
        texto = texto[:-1]
    return texto + "…"


def _celula_imagem(c, largura):
    t = Table([[c[0]], [c[1]]], colWidths=[largura])
    t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                           ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
    return t


class RelatorioResumoPeriodo(GeradorRelatorio):
    """PDF do Diário / Semanário / Mês."""

    def gerar_resumo(self, r, destino: Path | None = None) -> Path:
        from .resumo_periodico import _quando
        ctx = self.ctx
        hoje = date.today()
        destino = Path(destino or ctx.paths.relatorios /
                       f"{r.titulo}_{r.de:%Y-%m-%d}_{self.gerado_em:%H%M%S}.pdf")
        lw = LARGURA_UTIL
        h = [Paragraph(_t(f"{r.titulo} — {r.periodo}"), self.s_h1),
             Paragraph(f"Pendências abertas no projeto: <b>{r.abertas_total}</b> "
                       f"({r.impeditivas_abertas} impeditiva(s))", self.s_normal), Spacer(1, 6)]

        def secao(titulo, cab, linhas, larg, vazio):
            h.append(Paragraph(_t(f"{titulo} ({len(linhas)})"), self.s_h2))
            if not linhas:
                h.append(Paragraph(f"<i>{_t(vazio)}</i>", self.s_normal))
                return
            dados = [[Paragraph(_t(c), self.s_cel_h) for c in cab]]
            for l in linhas:
                dados.append([x if not isinstance(x, str) else Paragraph(_t(x), self.s_cel)
                              for x in l])
            h.append(self._tabela(dados, [lw * f for f in larg]))

        def lp(p):
            cor = self.sinal.get(p.classificacao, {}).get("cor", "#333333")
            return [Paragraph(f"<b>{_t(p.torre_identificacao)}</b> {p.codigo}", self.s_cel),
                    p.titulo,
                    Paragraph(f"<font color='{cor}'><b>{_t(tp.rotulo(p.classificacao))}</b></font>",
                              self.s_cel),
                    f"{formatar_data(p.data_prevista_resolucao)} ({_quando(p, hoje)})",
                    p.responsavel or "—"]
        cab_p = ["Torre", "Pendência", "Tipo", "Prazo", "Responsável"]
        larg_p = [.14, .36, .14, .2, .16]
        secao("Pendências que vencem " + ("hoje" if r.tipo == "DIA" else "no período"), cab_p,
              [lp(p) for p in r.vencem], larg_p, "Nenhuma pendência vence neste período.")
        secao("Pendências já vencidas (ainda abertas)", cab_p, [lp(p) for p in r.vencidas],
              larg_p, "Nenhuma pendência vencida.")

        def lg(g):
            cor = ctx.fases.cor(g.fase)
            return [formatar_data(g.data_referencia), g.hora or "—",
                    Paragraph(f"<font color='{cor}'><b>{_t(ctx.fases.nome(g.fase))}</b></font>",
                              self.s_cel),
                    Paragraph(f"<b>{_t(g.torre_identificacao)}</b>", self.s_cel),
                    g.status_exibicao.label, g.responsavel or "—"]
        cab_g = ["Data", "Hora", "Fase", "Torre", "Situação", "Responsável / equipe"]
        larg_g = [.12, .07, .22, .12, .13, .34]
        secao("Programação " + ("do dia" if r.tipo == "DIA" else "do período"), cab_g,
              [lg(g) for g in r.programacao], larg_g, "Nada programado para este período.")
        if r.atrasadas:
            secao("Programações atrasadas (sem execução)", cab_g, [lg(g) for g in r.atrasadas],
                  larg_g, "")
        secao("Agenda — marcos e eventos", ["Data", "Hora", "Evento", "Tipo", "Situação"],
              [[formatar_data(e.data), e.hora or "—", e.titulo, e.tipo or "—",
                "Concluído" if e.concluido else ("Atrasado" if e.atrasado else "Previsto")]
               for e in r.agenda + r.agenda_atrasada], [.12, .08, .5, .15, .15],
              "Nenhum marco ou evento no período.")
        if r.calibracoes:
            secao("Calibração de equipamentos", ["Equipamento", "Código", "Validade"],
                  [[e.nome, e.codigo or "—", formatar_data(e.validade_calibracao)]
                   for e in r.calibracoes], [.5, .2, .3], "")
        if r.tipo != "DIA":
            h.append(Paragraph("Balanço do período", self.s_h2))
            h.append(Paragraph(
                f"Pendências identificadas: <b>{len(r.novas)}</b> · sanadas: <b>{len(r.sanadas)}"
                f"</b> · atividades executadas: <b>"
                f"{sum(1 for g in r.programacao if g.status == 'EXECUTADA')}</b> de "
                f"{len(r.programacao)}.", self.s_normal))
        return self._montar(h, destino, f"{r.titulo} — {r.periodo}")
