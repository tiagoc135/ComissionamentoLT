"""Agenda: marcos e eventos importantes."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .erros import ErroValidacao


@dataclass
class Evento:
    id: int | None
    titulo: str
    data: str
    hora: str | None = None
    data_fim: str | None = None
    tipo: str | None = None
    descricao: str | None = None
    responsavel: str | None = None
    local: str | None = None
    torre_id: int | None = None
    concluido: bool = False
    torre_identificacao: str = ""

    @property
    def atrasado(self) -> bool:
        return not self.concluido and (self.data_fim or self.data) < date.today().isoformat()


_SQL = """SELECT e.*, t.identificacao FROM eventos e LEFT JOIN torres t ON t.id = e.torre_id"""


def _row(r) -> Evento:
    return Evento(r["id"], r["titulo"], r["data"], r["hora"], r["data_fim"], r["tipo"],
                  r["descricao"], r["responsavel"], r["local"], r["torre_id"],
                  bool(r["concluido"]), r["identificacao"] or "")


class AgendaService:
    def __init__(self, db, historico):
        self.db, self.hist = db, historico

    def listar(self, de: str | None = None, ate: str | None = None) -> list[Evento]:
        sql, p = _SQL, []
        if de and ate:          # eventos que tocam o período
            sql += " WHERE e.data <= ? AND COALESCE(e.data_fim, e.data) >= ?"
            p = [ate, de]
        return [_row(r) for r in self.db.query(sql + " ORDER BY e.data, COALESCE(e.hora,''), e.id", p)]

    def proximos(self, dias: int = 30, hoje: date | None = None, limite: int = 20) -> list[Evento]:
        from datetime import timedelta
        hoje = hoje or date.today()
        fim = (hoje + timedelta(days=dias)).isoformat()
        itens = [e for e in self.listar(hoje.isoformat(), fim) if not e.concluido]
        atrasados = [e for e in self.listar() if e.atrasado]
        return (atrasados + [e for e in itens if e not in atrasados])[:limite]

    def obter(self, eid: int) -> Evento | None:
        r = self.db.query_one(_SQL + " WHERE e.id=?", (eid,))
        return _row(r) if r else None

    def salvar(self, e: Evento) -> int:
        e.titulo = " ".join((e.titulo or "").split())
        if not e.titulo:
            raise ErroValidacao("Informe o título do evento.")
        if not e.data:
            raise ErroValidacao("Informe a data.")
        if e.data_fim and e.data_fim < e.data:
            raise ErroValidacao("A data final não pode ser anterior à inicial.")
        vals = (e.titulo, e.data, e.hora, e.data_fim, e.tipo, e.descricao, e.responsavel,
                e.local, e.torre_id, int(e.concluido))
        with self.db.transacao():
            if e.id:
                self.db.execute("""UPDATE eventos SET titulo=?, data=?, hora=?, data_fim=?, tipo=?,
                                   descricao=?, responsavel=?, local=?, torre_id=?, concluido=?,
                                   atualizado_em=datetime('now','localtime') WHERE id=?""",
                                vals + (e.id,))
                self.hist.registrar("EVENTO", e.id, "ATUALIZAR", depois=e.__dict__)
            else:
                e.id = self.db.execute("""INSERT INTO eventos (titulo, data, hora, data_fim, tipo,
                                          descricao, responsavel, local, torre_id, concluido)
                                          VALUES (?,?,?,?,?,?,?,?,?,?)""", vals).lastrowid
                self.hist.registrar("EVENTO", e.id, "CRIAR", depois=e.__dict__)
        return e.id

    def excluir(self, eid: int) -> None:
        with self.db.transacao():
            self.db.execute("DELETE FROM eventos WHERE id=?", (eid,))
            self.hist.registrar("EVENTO", eid, "EXCLUIR")

    def marcar_concluido(self, eid: int, concluido: bool = True) -> None:
        e = self.obter(eid)
        if e:
            e.concluido = concluido
            self.salvar(e)
