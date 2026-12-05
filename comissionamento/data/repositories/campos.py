"""Definições de campos (dinâmicos) das torres."""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from ..database import Database


@dataclass
class Campo:
    id: int | None
    chave: str
    rotulo: str
    tipo: str = "TEXTO"
    opcoes: list[str] = field(default_factory=list)
    grupo: str = "Geral"
    ordem: int = 0
    obrigatorio: bool = False
    ativo: bool = True
    padrao_sistema: bool = False
    exibir_no_card: bool = False
    exibir_no_pdf: bool = True

    @classmethod
    def from_row(cls, r) -> "Campo":
        return cls(id=r["id"], chave=r["chave"], rotulo=r["rotulo"], tipo=r["tipo"],
                   opcoes=json.loads(r["opcoes_json"] or "[]"), grupo=r["grupo"],
                   ordem=r["ordem"], obrigatorio=bool(r["obrigatorio"]),
                   ativo=bool(r["ativo"]), padrao_sistema=bool(r["padrao_sistema"]),
                   exibir_no_card=bool(r["exibir_no_card"]),
                   exibir_no_pdf=bool(r["exibir_no_pdf"]))


class CamposRepository:
    def __init__(self, db: Database):
        self.db = db

    def listar(self, somente_ativos: bool = True) -> list[Campo]:
        sql = "SELECT * FROM campos_definicao"
        if somente_ativos:
            sql += " WHERE ativo = 1"
        sql += " ORDER BY ordem, id"
        return [Campo.from_row(r) for r in self.db.query(sql)]

    def obter(self, campo_id: int) -> Campo | None:
        r = self.db.query_one("SELECT * FROM campos_definicao WHERE id = ?", (campo_id,))
        return Campo.from_row(r) if r else None

    def chave_existe(self, chave: str) -> bool:
        return bool(self.db.scalar("SELECT 1 FROM campos_definicao WHERE chave = ?", (chave,)))

    def proxima_ordem(self) -> int:
        return (self.db.scalar("SELECT MAX(ordem) FROM campos_definicao") or 0) + 10

    def grupos(self) -> list[str]:
        return [r[0] for r in self.db.query(
            "SELECT grupo FROM campos_definicao GROUP BY grupo ORDER BY MIN(ordem)")]

    def inserir(self, c: Campo) -> int:
        cur = self.db.execute(
            """INSERT INTO campos_definicao (chave, rotulo, tipo, opcoes_json, grupo, ordem,
                   obrigatorio, ativo, padrao_sistema, exibir_no_card, exibir_no_pdf)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (c.chave, c.rotulo, c.tipo, json.dumps(c.opcoes, ensure_ascii=False), c.grupo,
             c.ordem, int(c.obrigatorio), int(c.ativo), int(c.padrao_sistema),
             int(c.exibir_no_card), int(c.exibir_no_pdf)))
        return cur.lastrowid

    def atualizar(self, c: Campo) -> None:
        self.db.execute(
            """UPDATE campos_definicao SET rotulo=?, tipo=?, opcoes_json=?, grupo=?, ordem=?,
                   obrigatorio=?, ativo=?, exibir_no_card=?, exibir_no_pdf=? WHERE id=?""",
            (c.rotulo, c.tipo, json.dumps(c.opcoes, ensure_ascii=False), c.grupo, c.ordem,
             int(c.obrigatorio), int(c.ativo), int(c.exibir_no_card), int(c.exibir_no_pdf),
             c.id))

    def definir_ordem(self, ids_em_ordem: list[int]) -> None:
        for i, cid in enumerate(ids_em_ordem):
            self.db.execute("UPDATE campos_definicao SET ordem=? WHERE id=?", ((i + 1) * 10, cid))

    def excluir(self, campo_id: int) -> None:
        self.db.execute("DELETE FROM campos_definicao WHERE id = ?", (campo_id,))

    def contar_valores(self, campo_id: int) -> int:
        return self.db.scalar(
            "SELECT COUNT(*) FROM torre_valores WHERE campo_id=? AND COALESCE(valor,'')<>''",
            (campo_id,))

    def valores_distintos(self, campo_id: int) -> list[str]:
        return [r[0] for r in self.db.query(
            """SELECT DISTINCT valor FROM torre_valores
               WHERE campo_id=? AND COALESCE(valor,'')<>'' ORDER BY valor COLLATE NOCASE""",
            (campo_id,))]
