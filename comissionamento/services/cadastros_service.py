"""Pré-definições: listas suspensas, fases configuráveis e tipos de torre (com componentes)."""
from __future__ import annotations

import copy
import string
from dataclasses import dataclass, field

from ..core.regras import slugify
from ..data.defaults import FASES_PADRAO, LISTAS_INFO, LISTAS_PADRAO, MAX_FASES
from .erros import ErroValidacao


# ============================================================================ listas
class ListasService:
    def __init__(self, db, config, historico):
        self.db, self.config, self.hist = db, config, historico

    @staticmethod
    def categorias() -> dict[str, tuple[str, str]]:
        return dict(LISTAS_INFO)

    def todas(self) -> dict[str, list[str]]:
        base = copy.deepcopy(LISTAS_PADRAO)
        base.update(self.config.obter("listas") or {})
        return base

    def valores(self, categoria: str) -> list[str]:
        return list(self.todas().get(categoria, []))

    def definir(self, categoria: str, valores: list[str]) -> None:
        if categoria not in LISTAS_INFO:
            raise ErroValidacao("Lista desconhecida.")
        limpos, vistos = [], set()
        for v in valores:
            v = " ".join((v or "").split())
            if v and v.lower() not in vistos:
                vistos.add(v.lower())
                limpos.append(v)
        todas = self.todas()
        todas[categoria] = limpos
        with self.db.transacao():
            self.config.definir("listas", todas)
            self.hist.registrar("LISTA", None, "ALTERAR", depois={categoria: limpos})

    def sugestoes(self, categoria: str, usados: list[str] | None = None) -> list[str]:
        """Lista pré-definida primeiro, depois valores já usados que não estão nela."""
        base = self.valores(categoria)
        vistos = {v.lower() for v in base}
        return base + [u for u in (usados or []) if u and u.lower() not in vistos]


# ============================================================================ fases
@dataclass
class FaseInfo:
    id: str
    nome: str
    cor: str
    ordem: int


class FasesService:
    def __init__(self, db, config, historico):
        self.db, self.config, self.hist = db, config, historico

    def listar(self) -> list[FaseInfo]:
        dados = self.config.obter("fases") or FASES_PADRAO
        return [FaseInfo(d["id"], d["nome"], d.get("cor", "#546E7A"), i + 1)
                for i, d in enumerate(dados)]

    def ids(self) -> list[str]:
        return [f.id for f in self.listar()]

    def obter(self, fid: str) -> FaseInfo | None:
        return next((f for f in self.listar() if f.id == fid), None)

    def nome(self, fid: str) -> str:
        f = self.obter(fid)
        return f.nome if f else fid.replace("_", " ").capitalize()

    def cor(self, fid: str) -> str:
        f = self.obter(fid)
        return f.cor if f else "#546E7A"

    def _gravar(self, fases: list[FaseInfo], acao: str):
        with self.db.transacao():
            self.config.definir("fases", [{"id": f.id, "nome": f.nome, "cor": f.cor}
                                          for f in fases])
            self.hist.registrar("FASES", None, acao,
                                depois=[f.nome for f in fases])

    def adicionar(self, nome: str, cor: str = "#546E7A") -> FaseInfo:
        nome = " ".join((nome or "").split())
        fases = self.listar()
        if not nome:
            raise ErroValidacao("Informe o nome da fase.")
        if len(fases) >= MAX_FASES:
            raise ErroValidacao(f"O limite é de {MAX_FASES} fases.")
        if any(f.nome.lower() == nome.lower() for f in fases):
            raise ErroValidacao(f"Já existe a fase “{nome}”.")
        base = slugify(nome).upper()
        fid, n = base, 2
        while any(f.id == fid for f in fases):
            fid, n = f"{base}_{n}", n + 1
        nova = FaseInfo(fid, nome, cor, len(fases) + 1)
        self._gravar(fases + [nova], "ADICIONAR")
        return nova

    def editar(self, fid: str, nome: str, cor: str) -> None:
        nome = " ".join((nome or "").split())
        fases = self.listar()
        if not nome:
            raise ErroValidacao("Informe o nome da fase.")
        if any(f.nome.lower() == nome.lower() and f.id != fid for f in fases):
            raise ErroValidacao(f"Já existe a fase “{nome}”.")
        for f in fases:
            if f.id == fid:
                f.nome, f.cor = nome, cor
        self._gravar(fases, "EDITAR")

    def mover(self, fid: str, delta: int) -> None:
        fases = self.listar()
        i = next(i for i, f in enumerate(fases) if f.id == fid)
        j = max(0, min(len(fases) - 1, i + delta))
        fases.insert(j, fases.pop(i))
        self._gravar(fases, "REORDENAR")

    def uso(self, fid: str) -> int:
        return self.db.scalar("SELECT COUNT(*) FROM programacao WHERE fase=?", (fid,)) or 0

    def excluir(self, fid: str) -> None:
        fases = self.listar()
        if len(fases) <= 1:
            raise ErroValidacao("É preciso manter pelo menos uma fase.")
        with self.db.transacao():
            self.db.execute("DELETE FROM programacao WHERE fase=?", (fid,))
            self._gravar([f for f in fases if f.id != fid], "EXCLUIR")
            for e in self.db.query("SELECT id, fases_json FROM equipamentos"):
                import json
                lista = [x for x in json.loads(e["fases_json"] or "[]") if x != fid]
                self.db.execute("UPDATE equipamentos SET fases_json=? WHERE id=?",
                                (json.dumps(lista), e["id"]))


# ============================================================================ tipos de torre
GRUPOS_COMPONENTES = {   # grupo -> (rótulo singular, tem fundação?)
    "PE": ("Pé", True), "ESTAI": ("Estai", True), "MASTRO": ("Mastro", True),
    "FASE": ("Fase", False), "CABO": ("Cabo", False),
}
TITULOS_GRUPO = {"PE": "Pés", "ESTAI": "Estais", "MASTRO": "Mastros", "FASE": "Fases elétricas",
                 "CABO": "Cabos"}


@dataclass
class Componente:
    chave: str          # PE:A
    grupo: str          # PE
    rotulo: str         # Pé A
    fundacao: bool      # pés/estais/mastros recebem tipo de fundação


@dataclass
class TipoTorre:
    id: int | None
    nome: str
    pes: int = 4
    estais: int = 0
    mastros: int = 0
    fases: int = 3
    cabos: int = 2
    nomes_fases: str = ""
    nomes_cabos: str = ""
    descricao: str = ""
    em_uso: int = field(default=0, compare=False)
    padrao: bool = field(default=False, compare=False)     # pré-definido: não pode ser excluído

    def resumo(self) -> str:
        partes = []
        for n, s, p in ((self.pes, "pé", "pés"), (self.estais, "estai", "estais"),
                        (self.mastros, "mastro", "mastros"),
                        (self.fases, "fase", "fases"), (self.cabos, "cabo", "cabos")):
            if n:
                partes.append(f"{n} {s if n == 1 else p}")
        return ", ".join(partes) or "sem componentes"

    def componentes(self) -> list[Componente]:
        return montar_componentes(self.pes, self.estais, self.mastros, self.fases, self.cabos,
                                  self.nomes_fases, self.nomes_cabos)


def _letra(i: int) -> str:
    letras = string.ascii_uppercase
    return letras[i] if i < 26 else letras[i // 26 - 1] + letras[i % 26]


def montar_componentes(pes, estais, mastros, fases, cabos, nomes_fases="", nomes_cabos=""):
    comp = []
    for i in range(pes):
        comp.append(Componente(f"PE:{_letra(i)}", "PE", f"Pé {_letra(i)}", True))
    for i in range(estais):
        comp.append(Componente(f"ESTAI:{_letra(i)}", "ESTAI", f"Estai {_letra(i)}", True))
    for i in range(mastros):
        rot = "Mastro central" if mastros == 1 else f"Mastro {i + 1}"
        comp.append(Componente(f"MASTRO:{i + 1}", "MASTRO", rot, True))
    nf = [n.strip() for n in (nomes_fases or "").splitlines() if n.strip()]
    for i in range(fases):
        comp.append(Componente(f"FASE:{_letra(i)}", "FASE",
                               nf[i] if i < len(nf) else f"Fase {_letra(i)}", False))
    nc = [n.strip() for n in (nomes_cabos or "").splitlines() if n.strip()]
    for i in range(cabos):
        comp.append(Componente(f"CABO:{i + 1}", "CABO",
                               nc[i] if i < len(nc) else f"Cabo {i + 1}", False))
    return comp


def _ordem_chave(chave: str):
    grupo, _, sufixo = chave.partition(":")
    ordem = list(GRUPOS_COMPONENTES).index(grupo) if grupo in GRUPOS_COMPONENTES else 9
    return (ordem, int(sufixo) if sufixo.isdigit() else len(sufixo), sufixo)


class TiposTorreService:
    def __init__(self, db, campos_repo, historico):
        self.db, self.campos, self.hist = db, campos_repo, historico

    def _campo_tipo_id(self):
        r = self.db.query_one("SELECT id FROM campos_definicao WHERE chave='tipo_torre'")
        return r["id"] if r else None

    def listar(self) -> list[TipoTorre]:
        cid = self._campo_tipo_id()
        uso = {}
        if cid:
            for r in self.db.query("SELECT valor, COUNT(*) n FROM torre_valores WHERE campo_id=? "
                                   "GROUP BY valor COLLATE NOCASE", (cid,)):
                uso[(r["valor"] or "").lower()] = r["n"]
        return [TipoTorre(r["id"], r["nome"], r["pes"], r["estais"], r["mastros"], r["fases"],
                          r["cabos"], r["nomes_fases"] or "", r["nomes_cabos"] or "",
                          r["descricao"] or "", uso.get(r["nome"].lower(), 0), bool(r["padrao"]))
                for r in self.db.query("SELECT * FROM tipos_torre "
                                       "ORDER BY padrao DESC, nome COLLATE NOCASE")]

    def nomes(self) -> list[str]:
        return [t.nome for t in self.listar()]

    def por_nome(self, nome: str | None) -> TipoTorre | None:
        if not nome:
            return None
        return next((t for t in self.listar() if t.nome.lower() == nome.strip().lower()), None)

    def salvar(self, t: TipoTorre) -> int:
        t.nome = " ".join((t.nome or "").split())
        if not t.nome:
            raise ErroValidacao("Informe o nome do tipo de torre.")
        for v, rot in ((t.pes, "pés"), (t.estais, "estais"), (t.mastros, "mastros"),
                       (t.fases, "fases"), (t.cabos, "cabos")):
            if not 0 <= int(v) <= 52:
                raise ErroValidacao(f"Quantidade de {rot} inválida (0 a 52).")
        if t.pes + t.estais + t.mastros + t.fases + t.cabos == 0:
            raise ErroValidacao("Informe pelo menos um componente.")
        dup = self.db.scalar("SELECT id FROM tipos_torre WHERE nome=? COLLATE NOCASE", (t.nome,))
        if dup and dup != t.id:
            raise ErroValidacao(f"Já existe o tipo “{t.nome}”.")
        valores = (t.nome, t.pes, t.estais, t.mastros, t.fases, t.cabos, t.nomes_fases,
                   t.nomes_cabos, t.descricao)
        cid = self._campo_tipo_id()
        with self.db.transacao():
            if t.id:
                antigo = self.db.query_one("SELECT nome FROM tipos_torre WHERE id=?", (t.id,))
                self.db.execute("""UPDATE tipos_torre SET nome=?, pes=?, estais=?, mastros=?,
                                   fases=?, cabos=?, nomes_fases=?, nomes_cabos=?, descricao=?
                                   WHERE id=?""", valores + (t.id,))
                if antigo and cid and antigo["nome"] != t.nome:      # renomeia nas torres
                    self.db.execute("UPDATE torre_valores SET valor=? WHERE campo_id=? AND "
                                    "valor=? COLLATE NOCASE", (t.nome, cid, antigo["nome"]))
                self.hist.registrar("TIPO_TORRE", t.id, "ATUALIZAR", depois=t.__dict__)
            else:
                t.id = self.db.execute("""INSERT INTO tipos_torre (nome, pes, estais, mastros,
                                          fases, cabos, nomes_fases, nomes_cabos, descricao)
                                          VALUES (?,?,?,?,?,?,?,?,?)""", valores).lastrowid
                self.hist.registrar("TIPO_TORRE", t.id, "CRIAR", depois=t.__dict__)
        return t.id

    def excluir(self, tid: int) -> None:
        t = next((x for x in self.listar() if x.id == tid), None)
        if t and t.padrao:
            raise ErroValidacao(f"“{t.nome}” é um tipo pré-definido do programa e não pode ser "
                                "excluído (pode ser ajustado).")
        if t and t.em_uso:
            raise ErroValidacao(f"O tipo “{t.nome}” está em uso por {t.em_uso} torre(s). "
                                "Altere o tipo dessas torres antes de excluir.")
        with self.db.transacao():
            self.db.execute("DELETE FROM tipos_torre WHERE id=?", (tid,))
            self.hist.registrar("TIPO_TORRE", tid, "EXCLUIR")

    # ------------------------------------------------------------------ componentes da torre
    def valores_componentes(self, torre_id: int) -> dict[str, tuple[str, str]]:
        return {r["chave"]: (r["valor"] or "", r["observacao"] or "") for r in self.db.query(
            "SELECT chave, valor, observacao FROM torre_componentes WHERE torre_id=?", (torre_id,))}

    def componentes_da_torre(self, torre_id: int | None, nome_tipo: str | None
                             ) -> list[Componente]:
        """Componentes conforme o tipo; sem tipo cadastrado, usa o que já foi gravado."""
        tipo = self.por_nome(nome_tipo)
        if tipo:
            return tipo.componentes()
        if not torre_id:
            return []
        chaves = sorted(self.valores_componentes(torre_id), key=_ordem_chave)
        comp = []
        for ch in chaves:
            g, _, suf = ch.partition(":")
            rot_g, fund = GRUPOS_COMPONENTES.get(g, (g.capitalize(), False))
            rot = "Mastro central" if ch == "MASTRO:1" and not any(
                c.startswith("MASTRO:2") for c in chaves) else f"{rot_g} {suf}"
            comp.append(Componente(ch, g, rot, fund))
        return comp

    def gravar_componentes(self, torre_id: int, valores: dict[str, tuple[str, str]]) -> None:
        for chave, (valor, obs) in valores.items():
            valor, obs = (valor or "").strip(), (obs or "").strip()
            if valor or obs:
                self.db.execute("""INSERT INTO torre_componentes (torre_id, chave, valor, observacao)
                                   VALUES (?,?,?,?) ON CONFLICT(torre_id, chave) DO UPDATE SET
                                   valor=excluded.valor, observacao=excluded.observacao""",
                                (torre_id, chave, valor, obs))
            else:
                self.db.execute("DELETE FROM torre_componentes WHERE torre_id=? AND chave=?",
                                (torre_id, chave))

    def locais_da_torre(self, torre_id: int) -> list[str]:
        """Opções de “local na torre” para pendências (componentes do tipo)."""
        from ..data.repositories.torres import TorresRepository
        t = TorresRepository(self.db).obter(torre_id)
        cid = self._campo_tipo_id()
        tipo = t.valores.get(cid) if t and cid else None
        return [c.rotulo for c in self.componentes_da_torre(torre_id, tipo)]


# --------------------------------------------------------------------------- tipos de pendência
class TiposPendenciaService:
    """Tipos de pendência (além de impeditiva / não impeditiva), com cor e ícone de sinalização."""

    def __init__(self, db, config, historico):
        self.db, self.config, self.hist = db, config, historico

    def sincronizar(self) -> None:
        from ..core import tipos_pendencia as tp
        tp.definir(self.config.obter("tipos_pendencia") or [])

    def listar(self):
        from ..core import tipos_pendencia as tp
        return tp.de_config(self.config.obter("tipos_pendencia") or [])

    def uso(self, tid: str) -> int:
        return self.db.scalar("SELECT COUNT(*) FROM pendencias WHERE classificacao = ?", (tid,)) or 0

    def _gravar(self, tipos, acao: str, sinal_extra: dict | None = None, remover: str | None = None):
        with self.db.transacao():
            self.config.definir("tipos_pendencia", [t.dict() for t in tipos])
            sinal = self.config.obter("sinalizacao")
            if sinal_extra:
                sinal.update(sinal_extra)
            if remover:
                sinal.pop(remover, None)
            self.config.definir("sinalizacao", sinal)
            self.hist.registrar("TIPOS_PENDENCIA", None, acao, depois=[t.nome for t in tipos])
        self.sincronizar()

    def _validar_nome(self, nome: str, tipos, tid: str | None) -> str:
        nome = " ".join((nome or "").split())
        if not nome:
            raise ErroValidacao("Informe o nome do tipo de pendência.")
        if any(t.nome.lower() == nome.lower() and t.id != tid for t in tipos):
            raise ErroValidacao(f"Já existe o tipo “{nome}”.")
        return nome

    def adicionar(self, nome: str, efeito: str, cor: str, icone: str, descricao: str = ""):
        from ..core import tipos_pendencia as tp
        tipos = self.listar()
        if len(tipos) >= tp.MAX_TIPOS:
            raise ErroValidacao(f"O limite é de {tp.MAX_TIPOS} tipos de pendência.")
        nome = self._validar_nome(nome, tipos, None)
        if efeito not in tp.EFEITOS:
            raise ErroValidacao("Escolha se o tipo impede ou não o comissionamento.")
        base = "TP_" + slugify(nome).upper()
        tid, n = base, 2
        while any(t.id == tid for t in tipos):
            tid, n = f"{base}_{n}", n + 1
        novo = tp.TipoPendencia(tid, nome, efeito, (descricao or "").strip())
        # impeditivos ficam antes dos não impeditivos na prioridade
        pos = len(tipos) if efeito == "NAO_IMPEDITIVA" else \
            max((i + 1 for i, t in enumerate(tipos) if t.impeditiva), default=0)
        tipos.insert(pos, novo)
        self._gravar(tipos, "ADICIONAR", {tid: {"cor": cor, "icone": icone}})
        return novo

    def editar(self, tid: str, nome: str, efeito: str, cor: str, icone: str, descricao: str = ""):
        from ..core import tipos_pendencia as tp
        tipos = self.listar()
        nome = self._validar_nome(nome, tipos, tid)
        for t in tipos:
            if t.id == tid:
                t.nome, t.descricao = nome, (descricao or "").strip()
                if tid not in tp.FIXOS and efeito in tp.EFEITOS:
                    t.efeito = efeito
        self._gravar(tipos, "EDITAR", {tid: {"cor": cor, "icone": icone}})

    def mover(self, tid: str, delta: int) -> None:
        tipos = self.listar()
        i = next(n for n, t in enumerate(tipos) if t.id == tid)
        j = max(0, min(len(tipos) - 1, i + delta))
        tipos.insert(j, tipos.pop(i))
        self._gravar(tipos, "REORDENAR")

    def excluir(self, tid: str, reclassificar_para: str | None = None) -> None:
        from ..core import tipos_pendencia as tp
        if tid in tp.FIXOS:
            raise ErroValidacao("Os tipos “Impeditiva” e “Não impeditiva” não podem ser excluídos "
                                "(podem ser renomeados).")
        tipos = self.listar()
        if self.uso(tid):
            if not reclassificar_para or reclassificar_para == tid or \
                    reclassificar_para not in {t.id for t in tipos}:
                raise ErroValidacao("Há pendências deste tipo: escolha para qual tipo elas vão.")
        with self.db.transacao():
            if reclassificar_para:
                self.db.execute("UPDATE pendencias SET classificacao = ? WHERE classificacao = ?",
                                (reclassificar_para, tid))
            self._gravar([t for t in tipos if t.id != tid], "EXCLUIR", remover=tid)
