"""Torres e seus valores de campos."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from ...core import tipos_pendencia as tp
from ..database import Database


@dataclass
class Torre:
    id: int | None
    identificacao: str
    ordem: int = 0
    status_inspecao: str = "NAO_INSPECIONADA"
    sigla: str | None = None
    data_inspecao: str | None = None
    inspecionado_por: str | None = None
    observacoes: str | None = None
    valores: dict[int, str] = field(default_factory=dict)   # campo_id -> valor
    # componentes (pés, estais, mastros, fases, cabos): chave -> (valor, observação)
    componentes: dict[str, tuple[str, str]] | None = None
    criado_em: str | None = None
    atualizado_em: str | None = None


@dataclass
class TorreResumo:
    """Linha usada pela grade da tela principal."""
    id: int
    identificacao: str
    ordem: int
    status_inspecao: str
    abertas_por_tipo: dict[str, int]
    total_pendencias: int
    valores: dict[int, str]
    sigla: str | None = None

    @property
    def impeditivas_abertas(self) -> int:
        return sum(n for t, n in self.abertas_por_tipo.items() if tp.impeditiva(t))

    @property
    def nao_impeditivas_abertas(self) -> int:
        return sum(n for t, n in self.abertas_por_tipo.items() if not tp.impeditiva(t))

    @property
    def abertas(self) -> int:
        return sum(self.abertas_por_tipo.values())


_SQL_RESUMO = """
SELECT t.id, t.identificacao, t.ordem, t.status_inspecao, t.sigla,
       GROUP_CONCAT(CASE WHEN p.status NOT IN ('SANADA','CANCELADA')
                         THEN p.classificacao END, char(31)) AS abertas,
       COUNT(p.id) AS total
FROM torres t
LEFT JOIN pendencias p ON p.torre_id = t.id
GROUP BY t.id
"""


class TorresRepository:
    def __init__(self, db: Database):
        self.db = db

    # ------------------------------------------------------------------ leitura
    def listar_resumo(self) -> list[TorreResumo]:
        valores: dict[int, dict[int, str]] = {}
        for r in self.db.query("SELECT torre_id, campo_id, valor FROM torre_valores"):
            valores.setdefault(r["torre_id"], {})[r["campo_id"]] = r["valor"] or ""
        return [TorreResumo(id=r["id"], identificacao=r["identificacao"], ordem=r["ordem"],
                            status_inspecao=r["status_inspecao"],
                            abertas_por_tipo=dict(Counter((r["abertas"] or "").split(chr(31))
                                                          if r["abertas"] else [])),
                            total_pendencias=r["total"], valores=valores.get(r["id"], {}),
                            sigla=r["sigla"])
                for r in self.db.query(_SQL_RESUMO)]

    def obter(self, torre_id: int) -> Torre | None:
        r = self.db.query_one("SELECT * FROM torres WHERE id = ?", (torre_id,))
        if not r:
            return None
        valores = {v["campo_id"]: v["valor"] or "" for v in self.db.query(
            "SELECT campo_id, valor FROM torre_valores WHERE torre_id = ?", (torre_id,))}
        comp = {c["chave"]: (c["valor"] or "", c["observacao"] or "") for c in self.db.query(
            "SELECT chave, valor, observacao FROM torre_componentes WHERE torre_id = ?",
            (torre_id,))}
        return Torre(id=r["id"], identificacao=r["identificacao"], ordem=r["ordem"],
                     sigla=r["sigla"], status_inspecao=r["status_inspecao"], data_inspecao=r["data_inspecao"],
                     inspecionado_por=r["inspecionado_por"], observacoes=r["observacoes"],
                     valores=valores, componentes=comp, criado_em=r["criado_em"],
                     atualizado_em=r["atualizado_em"])

    def id_por_identificacao(self, identificacao: str) -> int | None:
        return self.db.scalar("SELECT id FROM torres WHERE identificacao = ? COLLATE NOCASE",
                              (identificacao.strip(),))

    def identificacoes(self) -> set[str]:
        return {r[0].lower() for r in self.db.query("SELECT identificacao FROM torres")}

    def proxima_ordem(self) -> int:
        return (self.db.scalar("SELECT MAX(ordem) FROM torres") or 0) + 1

    def contar(self) -> int:
        return self.db.scalar("SELECT COUNT(*) FROM torres")

    # ------------------------------------------------------------------ escrita
    def inserir(self, t: Torre) -> int:
        cur = self.db.execute(
            """INSERT INTO torres (identificacao, ordem, status_inspecao, data_inspecao,
                                   inspecionado_por, observacoes, sigla) VALUES (?,?,?,?,?,?,?)""",
            (t.identificacao, t.ordem, t.status_inspecao, t.data_inspecao,
             t.inspecionado_por, t.observacoes, (t.sigla or "").strip() or None))
        t.id = cur.lastrowid
        self._gravar_valores(t)
        return t.id

    def atualizar(self, t: Torre) -> None:
        self.db.execute(
            """UPDATE torres SET identificacao=?, ordem=?, status_inspecao=?, data_inspecao=?,
                   inspecionado_por=?, observacoes=?, sigla=?,
                   atualizado_em=datetime('now','localtime') WHERE id=?""",
            (t.identificacao, t.ordem, t.status_inspecao, t.data_inspecao,
             t.inspecionado_por, t.observacoes, (t.sigla or "").strip() or None, t.id))
        self._gravar_valores(t)

    def _gravar_valores(self, t: Torre) -> None:
        if t.componentes is not None:
            for chave, (valor, obs) in t.componentes.items():
                valor, obs = (valor or "").strip(), (obs or "").strip()
                if valor or obs:
                    self.db.execute(
                        """INSERT INTO torre_componentes (torre_id, chave, valor, observacao)
                           VALUES (?,?,?,?) ON CONFLICT(torre_id, chave) DO UPDATE SET
                           valor=excluded.valor, observacao=excluded.observacao""",
                        (t.id, chave, valor, obs))
                else:
                    self.db.execute("DELETE FROM torre_componentes WHERE torre_id=? AND chave=?",
                                    (t.id, chave))
        for campo_id, valor in t.valores.items():
            valor = (valor or "").strip()
            if valor:
                self.db.execute(
                    """INSERT INTO torre_valores (torre_id, campo_id, valor) VALUES (?,?,?)
                       ON CONFLICT(torre_id, campo_id) DO UPDATE SET valor=excluded.valor""",
                    (t.id, campo_id, valor))
            else:
                self.db.execute("DELETE FROM torre_valores WHERE torre_id=? AND campo_id=?",
                                (t.id, campo_id))

    def excluir(self, torre_id: int) -> None:
        self.db.execute("DELETE FROM torres WHERE id = ?", (torre_id,))
