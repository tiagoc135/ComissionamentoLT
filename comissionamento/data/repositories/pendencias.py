"""Pendências, soluções e anexos."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..database import Database


@dataclass
class Pendencia:
    id: int | None
    torre_id: int
    titulo: str = ""
    classificacao: str = "NAO_IMPEDITIVA"
    descricao: str | None = None
    categoria: str | None = None
    local: str | None = None
    data_identificacao: str = ""
    identificado_por: str | None = None
    responsavel: str | None = None
    data_prevista_resolucao: str | None = None
    status: str = "ABERTA"
    data_resolucao: str | None = None
    gravidade: str | None = None
    numero: int = 0
    criado_em: str | None = None
    atualizado_em: str | None = None
    # somente leitura (joins)
    torre_identificacao: str = ""
    qtd_anexos: int = 0
    qtd_solucoes: int = 0

    @property
    def codigo(self) -> str:
        return f"P-{self.numero:03d}"


@dataclass
class Solucao:
    id: int | None
    pendencia_id: int
    descricao: str = ""
    data_solucao: str = ""
    executado_por: str | None = None
    verificado_por: str | None = None
    data_verificacao: str | None = None
    aprovada: bool = True
    criado_em: str | None = None


@dataclass
class Anexo:
    id: int | None
    entidade: str
    entidade_id: int
    nome_original: str
    caminho_relativo: str
    mime: str | None = None
    tamanho_bytes: int = 0
    sha256: str | None = None
    legenda: str | None = None
    incluir_no_pdf: bool = True
    criado_em: str | None = None


_COLS_P = ("torre_id, numero, titulo, classificacao, descricao, categoria, local, "
           "data_identificacao, identificado_por, responsavel, data_prevista_resolucao, "
           "status, data_resolucao, gravidade")

_SQL_LISTA = """
SELECT p.*, t.identificacao AS torre_identificacao,
       (SELECT COUNT(*) FROM anexos a WHERE a.entidade='PENDENCIA' AND a.entidade_id=p.id) AS qa,
       (SELECT COUNT(*) FROM solucoes s WHERE s.pendencia_id=p.id) AS qs
FROM pendencias p JOIN torres t ON t.id = p.torre_id
"""


def _pend(r) -> Pendencia:
    return Pendencia(id=r["id"], torre_id=r["torre_id"], titulo=r["titulo"],
                     classificacao=r["classificacao"], descricao=r["descricao"],
                     categoria=r["categoria"], local=r["local"],
                     data_identificacao=r["data_identificacao"],
                     identificado_por=r["identificado_por"], responsavel=r["responsavel"],
                     data_prevista_resolucao=r["data_prevista_resolucao"], status=r["status"],
                     data_resolucao=r["data_resolucao"], numero=r["numero"],
                     gravidade=r["gravidade"] if "gravidade" in r.keys() else None,
                     criado_em=r["criado_em"], atualizado_em=r["atualizado_em"],
                     torre_identificacao=r["torre_identificacao"] if "torre_identificacao"
                     in r.keys() else "",
                     qtd_anexos=r["qa"] if "qa" in r.keys() else 0,
                     qtd_solucoes=r["qs"] if "qs" in r.keys() else 0)


class PendenciasRepository:
    def __init__(self, db: Database):
        self.db = db

    # ------------------------------------------------------------- pendências
    def listar_por_torre(self, torre_id: int) -> list[Pendencia]:
        return [_pend(r) for r in self.db.query(
            _SQL_LISTA + " WHERE p.torre_id=? ORDER BY p.numero", (torre_id,))]

    def listar_todas(self) -> list[Pendencia]:
        return [_pend(r) for r in self.db.query(_SQL_LISTA + " ORDER BY t.ordem, p.numero")]

    def obter(self, pid: int) -> Pendencia | None:
        r = self.db.query_one(_SQL_LISTA + " WHERE p.id=?", (pid,))
        return _pend(r) if r else None

    def proximo_numero(self, torre_id: int) -> int:
        return (self.db.scalar("SELECT MAX(numero) FROM pendencias WHERE torre_id=?",
                               (torre_id,)) or 0) + 1

    def _valores(self, p: Pendencia):
        return (p.torre_id, p.numero, p.titulo, p.classificacao, p.descricao, p.categoria,
                p.local, p.data_identificacao, p.identificado_por, p.responsavel,
                p.data_prevista_resolucao, p.status, p.data_resolucao, p.gravidade)

    def inserir(self, p: Pendencia) -> int:
        cur = self.db.execute(f"INSERT INTO pendencias ({_COLS_P}) VALUES "
                              f"({','.join('?' * 14)})", self._valores(p))
        return cur.lastrowid

    def atualizar(self, p: Pendencia) -> None:
        sets = ", ".join(f"{c.strip()}=?" for c in _COLS_P.split(","))
        self.db.execute(f"UPDATE pendencias SET {sets}, atualizado_em=datetime('now','localtime')"
                        f" WHERE id=?", self._valores(p) + (p.id,))

    def excluir(self, pid: int) -> None:
        self.db.execute("DELETE FROM pendencias WHERE id=?", (pid,))

    def valores_distintos(self, coluna: str) -> list[str]:
        assert coluna in {"categoria", "local", "identificado_por", "responsavel", "gravidade"}
        return [r[0] for r in self.db.query(
            f"SELECT DISTINCT {coluna} FROM pendencias WHERE COALESCE({coluna},'')<>'' "
            f"ORDER BY {coluna} COLLATE NOCASE")]

    # ------------------------------------------------------------- soluções
    def listar_solucoes(self, pendencia_id: int) -> list[Solucao]:
        return [Solucao(id=r["id"], pendencia_id=r["pendencia_id"], descricao=r["descricao"],
                        data_solucao=r["data_solucao"], executado_por=r["executado_por"],
                        verificado_por=r["verificado_por"],
                        data_verificacao=r["data_verificacao"], aprovada=bool(r["aprovada"]),
                        criado_em=r["criado_em"])
                for r in self.db.query("SELECT * FROM solucoes WHERE pendencia_id=? "
                                       "ORDER BY data_solucao, id", (pendencia_id,))]

    def inserir_solucao(self, s: Solucao) -> int:
        cur = self.db.execute(
            """INSERT INTO solucoes (pendencia_id, descricao, data_solucao, executado_por,
                   verificado_por, data_verificacao, aprovada) VALUES (?,?,?,?,?,?,?)""",
            (s.pendencia_id, s.descricao, s.data_solucao, s.executado_por, s.verificado_por,
             s.data_verificacao, int(s.aprovada)))
        return cur.lastrowid

    def atualizar_solucao(self, s: Solucao) -> None:
        self.db.execute(
            """UPDATE solucoes SET descricao=?, data_solucao=?, executado_por=?, verificado_por=?,
                   data_verificacao=?, aprovada=? WHERE id=?""",
            (s.descricao, s.data_solucao, s.executado_por, s.verificado_por, s.data_verificacao,
             int(s.aprovada), s.id))

    def excluir_solucao(self, sid: int) -> None:
        self.db.execute("DELETE FROM solucoes WHERE id=?", (sid,))

    # ------------------------------------------------------------- anexos
    def listar_anexos(self, entidade: str, entidade_id: int) -> list[Anexo]:
        return [Anexo(id=r["id"], entidade=r["entidade"], entidade_id=r["entidade_id"],
                      nome_original=r["nome_original"], caminho_relativo=r["caminho_relativo"],
                      mime=r["mime"], tamanho_bytes=r["tamanho_bytes"] or 0, sha256=r["sha256"],
                      legenda=r["legenda"], incluir_no_pdf=bool(r["incluir_no_pdf"]),
                      criado_em=r["criado_em"])
                for r in self.db.query("SELECT * FROM anexos WHERE entidade=? AND entidade_id=? "
                                       "ORDER BY id", (entidade, entidade_id))]

    def inserir_anexo(self, a: Anexo) -> int:
        cur = self.db.execute(
            """INSERT INTO anexos (entidade, entidade_id, nome_original, caminho_relativo, mime,
                   tamanho_bytes, sha256, legenda, incluir_no_pdf) VALUES (?,?,?,?,?,?,?,?,?)""",
            (a.entidade, a.entidade_id, a.nome_original, a.caminho_relativo, a.mime,
             a.tamanho_bytes, a.sha256, a.legenda, int(a.incluir_no_pdf)))
        return cur.lastrowid

    def obter_anexo(self, anexo_id: int) -> Anexo | None:
        r = self.db.query_one("SELECT entidade, entidade_id FROM anexos WHERE id=?", (anexo_id,))
        if not r:
            return None
        return next(a for a in self.listar_anexos(r["entidade"], r["entidade_id"])
                    if a.id == anexo_id)

    def excluir_anexo(self, anexo_id: int) -> None:
        self.db.execute("DELETE FROM anexos WHERE id=?", (anexo_id,))

    def anexos_de_pendencia_completa(self, pendencia_id: int) -> list[Anexo]:
        """Anexos da pendência + de todas as suas soluções (para excluir arquivos)."""
        itens = self.listar_anexos("PENDENCIA", pendencia_id)
        for s in self.listar_solucoes(pendencia_id):
            itens += self.listar_anexos("SOLUCAO", s.id)
        return itens
