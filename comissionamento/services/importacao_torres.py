"""Importação de torres a partir de uma planilha Excel (.xlsx).

Fluxo: gerar_modelo() → usuário preenche → analisar() (prévia com erros/avisos) → importar().
Cabeçalhos são reconhecidos sem diferenciar maiúsculas/acentos (ex.: "Identificação", "TORRE",
"Tipo de torre", "Fundação Pé A", "Estai B", "Mastro central", campos personalizados pelo rótulo).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from ..core.regras import slugify
from ..data.repositories.torres import Torre
from .erros import ErroValidacao

FIXAS = {   # destino -> (cabeçalho do modelo, apelidos aceitos)
    "identificacao": ("Identificação *", ["identificacao", "torre", "id", "numero", "n_torre",
                                         "numero_da_torre", "nome", "estrutura"]),
    "sigla": ("Sigla", ["sigla"]),
    "ordem": ("Ordem", ["ordem", "ordem_de_exibicao", "sequencia", "seq"]),
    "status_inspecao": ("Status de inspeção", ["status_de_inspecao", "inspecionada",
                                               "status_inspecao", "inspecao"]),
    "data_inspecao": ("Data da inspeção", ["data_da_inspecao", "data_inspecao"]),
    "inspecionado_por": ("Inspecionado por", ["inspecionado_por", "inspetor"]),
    "observacoes": ("Observações", ["observacoes", "observacao", "obs"]),
}
_COMP = [(re.compile(r"^(fundacao_(do_|da_)?)?pe_([a-z]{1,2})$"), "PE:{}", str.upper),
         (re.compile(r"^(fundacao_(do_|da_)?)?estai_([a-z]{1,2})$"), "ESTAI:{}", str.upper),
         (re.compile(r"^(fundacao_(do_|da_)?)?mastro_(\d+)$"), "MASTRO:{}", str),
         (re.compile(r"^(fundacao_(do_|da_)?)?mastro_(1_)?central$"), "MASTRO:1", None),
         (re.compile(r"^(especificacao_(da_)?)?fase_([a-z]{1,2})$"), "FASE:{}", str.upper),
         (re.compile(r"^(especificacao_(do_)?)?cabo_(\d+)$"), "CABO:{}", str)]
SIM = {"sim", "s", "x", "inspecionada", "ok", "1", "true", "verdadeiro", "yes"}


@dataclass
class LinhaImportacao:
    linha: int                       # nº da linha na planilha
    identificacao: str
    torre: Torre
    componentes: dict[str, str]
    existente_id: int | None = None
    avisos: list[str] = field(default_factory=list)


@dataclass
class Analise:
    arquivo: str
    aba: str
    colunas: dict[int, str]          # coluna -> destino (descrição legível)
    ignoradas: list[str]
    linhas: list[LinhaImportacao]
    erros: list[tuple[int, str]]     # (linha, mensagem)
    avisos: list[str]

    @property
    def novas(self) -> list[LinhaImportacao]:
        return [l for l in self.linhas if not l.existente_id]

    @property
    def existentes(self) -> list[LinhaImportacao]:
        return [l for l in self.linhas if l.existente_id]


def _txt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def _data(v) -> str | None:
    if isinstance(v, (datetime, date)):
        return (v.date() if isinstance(v, datetime) else v).isoformat()
    s = _txt(v)
    if not s:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"data inválida “{s}” (use DD/MM/AAAA)")


class ImportadorTorres:
    def __init__(self, ctx):
        self.ctx = ctx

    # ------------------------------------------------------------------ modelo
    def _comp_modelo(self) -> list[tuple[str, str]]:
        """Colunas de componentes do modelo (união dos tipos de torre cadastrados)."""
        chaves = {}
        for t in self.ctx.tipos_torre.listar():
            for c in t.componentes():
                if c.fundacao and c.chave not in chaves:
                    rot = c.rotulo if c.chave != "MASTRO:1" else "Mastro 1"
                    chaves[c.chave] = f"Fundação {rot}"
        ordem = {"PE": 0, "ESTAI": 1, "MASTRO": 2}
        return sorted(chaves.items(), key=lambda kv: (ordem.get(kv[0].split(":")[0], 9), kv[0]))

    def gerar_modelo(self, destino: str | Path) -> Path:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.worksheet.datavalidation import DataValidation
        destino = Path(destino)
        campos = [c for c in self.ctx.campos.listar(True)]
        comp = self._comp_modelo()
        cab = ["Identificação *", "Sigla", "Ordem"] + [c.rotulo for c in campos] + \
              ["Status de inspeção", "Data da inspeção", "Inspecionado por", "Observações"] + \
              [rot for _, rot in comp]
        wb = Workbook()
        ws = wb.active
        ws.title = "Torres"
        ws.append(cab)
        cor = self.ctx.config.obter("tema.pdf")["cores"].get("primaria", "#0D47A1").lstrip("#")
        for i, c in enumerate(ws[1], 1):
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor=cor)
            c.alignment = Alignment(wrap_text=True, vertical="center")
            ws.column_dimensions[c.column_letter].width = max(12, min(28, len(str(c.value)) + 4))
        ws.row_dimensions[1].height = 32
        ws.freeze_panes = "B2"
        exemplo = {"Identificação *": "T-001", "Sigla": "AP", "Ordem": 1,
                   "Status de inspeção": "Não inspecionada"}
        por_chave = {c.chave: c.rotulo for c in campos}
        if "tipo_torre" in por_chave:
            nomes = self.ctx.tipos_torre.nomes()
            exemplo[por_chave["tipo_torre"]] = nomes[0] if nomes else ""
        if "trecho" in por_chave:
            tr = self.ctx.listas.valores("trechos")
            exemplo[por_chave["trecho"]] = tr[0] if tr else "Trecho 1"

        # listas para validação
        li = wb.create_sheet("Listas")
        listas = [("Tipos de torre", self.ctx.tipos_torre.nomes()),
                  ("Trechos", self.ctx.listas.valores("trechos")),
                  ("Fundações", self.ctx.listas.valores("tipos_fundacao")),
                  ("Status de inspeção", ["Não inspecionada", "Inspecionada"])]
        for j, (titulo, valores) in enumerate(listas, 1):
            li.cell(1, j, titulo).font = Font(bold=True)
            li.column_dimensions[li.cell(1, j).column_letter].width = 28
            for i, v in enumerate(valores, 2):
                li.cell(i, j, v)

        def validar(col_titulo, j_lista, n):
            if col_titulo not in cab or not n:
                return
            col = ws.cell(1, cab.index(col_titulo) + 1).column_letter
            letra = li.cell(1, j_lista).column_letter
            dv = DataValidation(type="list", formula1=f"=Listas!${letra}$2:${letra}${n + 1}",
                                allow_blank=True, showErrorMessage=False)
            dv.add(f"{col}2:{col}5000")
            ws.add_data_validation(dv)
        if "tipo_torre" in por_chave:
            validar(por_chave["tipo_torre"], 1, len(listas[0][1]))
        if "trecho" in por_chave:
            validar(por_chave["trecho"], 2, len(listas[1][1]))
        for _, rot in comp:
            validar(rot, 3, len(listas[2][1]))
        validar("Status de inspeção", 4, 2)

        ins = wb.create_sheet("Instruções", 0)
        linhas = [
            "COMO PREENCHER A PLANILHA DE TORRES",
            "",
            "1. Preencha uma torre por linha na aba “Torres”, a partir da linha 2. Exemplo: "
            + " | ".join(f"{k.replace(' *', '')}: {v}" for k, v in exemplo.items() if v) + ".",
            "2. Só a coluna “Identificação *” é obrigatória. Colunas vazias são ignoradas.",
            "3. “Tipo de torre”, “Trecho” e as fundações têm listas de opções (aba “Listas”), mas "
            "aceitam outros valores.",
            "4. Datas: DD/MM/AAAA. Status de inspeção: “Inspecionada” ou “Não inspecionada”.",
            "5. Torres que já existem (mesma identificação) podem ser atualizadas ou ignoradas — "
            "você escolhe na importação. Na atualização, células vazias não apagam o que já existe.",
            "6. Você pode usar uma planilha própria: o programa reconhece os cabeçalhos pelo nome "
            "(ex.: Torre, Identificação, Sigla, Trecho, Tipo de torre, Pé A, Estai B, Mastro "
            "central) e também campos personalizados pelo rótulo.",
            "7. No programa: Cadastros → Importar torres de planilha Excel… → escolha o arquivo, "
            "confira a prévia e confirme.",
        ]
        for i, l in enumerate(linhas, 1):
            ins.cell(i, 1, l)
        ins["A1"].font = Font(bold=True, size=14)
        ins.column_dimensions["A"].width = 120
        destino.parent.mkdir(parents=True, exist_ok=True)
        wb.save(destino)
        return destino

    # ------------------------------------------------------------------ leitura
    def _mapear(self, cabecalho: list) -> tuple[dict[int, tuple], list[str]]:
        campos = self.ctx.campos.listar(False)
        por_slug = {}
        for c in campos:
            if c.ativo:
                por_slug.setdefault(slugify(c.rotulo), ("CAMPO", c.id, c.rotulo))
                por_slug.setdefault(slugify(c.chave), ("CAMPO", c.id, c.rotulo))
        mapa, ignoradas = {}, []
        for j, h in enumerate(cabecalho):
            nome = _txt(h)
            if not nome:
                continue
            s = slugify(nome.replace("*", ""))
            alvo = None
            for dest, (rot, apelidos) in FIXAS.items():
                if s in apelidos:
                    alvo = ("FIXO", dest, rot.replace(" *", ""))
                    break
            if alvo is None and s in por_slug:
                alvo = por_slug[s]
            if alvo is None:
                for rx, modelo, conv in _COMP:
                    m = rx.match(s)
                    if m:
                        chave = modelo if conv is None else modelo.format(conv(m.groups()[-1]))
                        alvo = ("COMP", chave, nome)
                        break
            if alvo is None:
                ignoradas.append(nome)
            elif alvo not in mapa.values():
                mapa[j] = alvo
        return mapa, ignoradas

    def analisar(self, arquivo: str | Path) -> Analise:
        from openpyxl import load_workbook
        try:
            wb = load_workbook(arquivo, data_only=True, read_only=True)
        except Exception as e:  # noqa: BLE001
            raise ErroValidacao(f"Não foi possível abrir a planilha: {e}")
        # aba: "Torres" ou a primeira que tenha uma coluna de identificação
        escolhida, linhas_brutas, mapa, ignoradas = None, [], {}, []
        nomes = ["Torres"] + [n for n in wb.sheetnames if n != "Torres"]
        for nome in nomes:
            if nome not in wb.sheetnames:
                continue
            ws = wb[nome]
            todas = list(ws.iter_rows(values_only=True))
            for k, cab in enumerate(todas[:10]):        # cabeçalho pode não estar na 1ª linha
                m, ig = self._mapear(list(cab or []))
                if any(a == ("FIXO", "identificacao", "Identificação") for a in m.values()):
                    escolhida, linhas_brutas, mapa, ignoradas = nome, todas[k + 1:], m, ig
                    inicio = k + 2
                    break
            if escolhida:
                break
        wb.close()
        if not escolhida:
            raise ErroValidacao("Nenhuma aba da planilha tem a coluna de identificação da torre "
                                "(ex.: “Identificação” ou “Torre”). Use o modelo do programa.")
        col_ident = next(j for j, a in mapa.items() if a[:2] == ("FIXO", "identificacao"))
        existentes = {t.identificacao.lower(): t.id for t in self.ctx.torres.listar_resumo()}
        campos = {c.id: c for c in self.ctx.campos.listar(False)}
        cid_tipo = next((c.id for c in campos.values() if c.chave == "tipo_torre"), None)
        tipos = {n.lower(): n for n in self.ctx.tipos_torre.nomes()}
        res, erros, avisos, vistos = [], [], [], {}
        for n, row in enumerate(linhas_brutas, inicio):
            row = list(row or [])
            if not any(_txt(v) for v in row):
                continue
            ident = _txt(row[col_ident]) if col_ident < len(row) else ""
            if not ident:
                erros.append((n, "sem identificação da torre"))
                continue
            if ident.lower() in vistos:
                erros.append((n, f"“{ident}” repetida (já aparece na linha {vistos[ident.lower()]})"))
                continue
            vistos[ident.lower()] = n
            t = Torre(None, ident)
            comp, av = {}, []
            try:
                for j, alvo in mapa.items():
                    v = row[j] if j < len(row) else None
                    if _txt(v) == "":
                        continue
                    tipo, dest = alvo[0], alvo[1]
                    if tipo == "FIXO":
                        if dest == "identificacao":
                            continue
                        if dest == "ordem":
                            try:
                                t.ordem = int(float(_txt(v).replace(",", ".")))
                            except ValueError:
                                av.append(f"ordem “{_txt(v)}” ignorada")
                        elif dest == "status_inspecao":
                            t.status_inspecao = ("NAO_INSPECIONADA" if "nao" in slugify(_txt(v))
                                                 or slugify(_txt(v)) not in SIM else "INSPECIONADA")
                        elif dest == "data_inspecao":
                            t.data_inspecao = _data(v)
                        else:
                            setattr(t, dest, _txt(v))
                    elif tipo == "CAMPO":
                        campo = campos[dest]
                        valor = _data(v) if campo.tipo == "DATA" else _txt(v)
                        if dest == cid_tipo:
                            if valor.lower() in tipos:
                                valor = tipos[valor.lower()]
                            else:
                                av.append(f"tipo de torre “{valor}” não cadastrado")
                        t.valores[dest] = valor
                    else:
                        comp[dest] = _txt(v)
            except ValueError as e:
                erros.append((n, f"{ident}: {e}"))
                continue
            if t.data_inspecao and t.status_inspecao == "NAO_INSPECIONADA":
                t.status_inspecao = "INSPECIONADA"
            res.append(LinhaImportacao(n, ident, t, comp, existentes.get(ident.lower()), av))
        if ignoradas:
            avisos.append("Colunas não reconhecidas (ignoradas): " + ", ".join(ignoradas))
        tipos_novos = sorted({a.split("“")[1].split("”")[0] for l in res for a in l.avisos
                              if a.startswith("tipo de torre")})
        if tipos_novos:
            avisos.append("Tipos de torre não cadastrados (serão gravados como texto; cadastre-os "
                          "em Pré-definições para ter os componentes): " + ", ".join(tipos_novos))
        return Analise(str(arquivo), escolhida, {j: a[2] for j, a in mapa.items()}, ignoradas,
                       res, erros, avisos)

    # ------------------------------------------------------------------ gravação
    def importar(self, analise: Analise, atualizar_existentes: bool = False) -> tuple[int, int, int]:
        """Retorna (criadas, atualizadas, ignoradas). Tudo ou nada (uma transação)."""
        ctx = self.ctx
        criadas = atualizadas = ignoradas = 0
        ordem = ctx.torres.repo.proxima_ordem()
        with ctx.db.transacao():
            for l in analise.linhas:
                if l.existente_id:
                    if not atualizar_existentes:
                        ignoradas += 1
                        continue
                    t = ctx.torres.obter(l.existente_id)
                    n = l.torre
                    for attr in ("sigla", "inspecionado_por", "observacoes", "data_inspecao"):
                        if getattr(n, attr):
                            setattr(t, attr, getattr(n, attr))
                    if n.ordem:
                        t.ordem = n.ordem
                    if n.status_inspecao == "INSPECIONADA":
                        t.status_inspecao = "INSPECIONADA"
                    t.valores.update({k: v for k, v in n.valores.items() if v})
                    atuais = dict(t.componentes or {})
                    for k, v in l.componentes.items():
                        atuais[k] = (v, atuais.get(k, ("", ""))[1])
                    t.componentes = atuais
                    try:
                        ctx.torres.atualizar(t)
                    except ErroValidacao as e:
                        raise ErroValidacao(f"Linha {l.linha} ({l.identificacao}): {e}")
                    atualizadas += 1
                else:
                    t = l.torre
                    if not t.ordem:
                        t.ordem = ordem
                        ordem += 1
                    t.componentes = {k: (v, "") for k, v in l.componentes.items()}
                    try:
                        ctx.torres.criar(t)
                    except ErroValidacao as e:
                        raise ErroValidacao(f"Linha {l.linha} ({l.identificacao}): {e}")
                    criadas += 1
            ctx.torres.hist.registrar("TORRE", None, "IMPORTAR_PLANILHA",
                                      depois={"arquivo": Path(analise.arquivo).name,
                                              "criadas": criadas, "atualizadas": atualizadas})
        return criadas, atualizadas, ignoradas
