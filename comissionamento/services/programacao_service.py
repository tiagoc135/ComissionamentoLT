"""Programação das fases de completação mecânica e comissionamento por torre."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ..core.enums import StatusProgramacao
from ..core.regras import status_programacao_exibicao
from .erros import ErroValidacao


@dataclass
class Programacao:
    id: int | None
    torre_id: int
    fase: str
    data_prevista: str | None = None
    data_execucao: str | None = None
    status: str = StatusProgramacao.PROGRAMADA.value
    responsavel: str | None = None
    observacoes: str | None = None
    hora: str | None = None              # "HH:MM" (opcional) — horário programado
    torre_identificacao: str = ""
    torre_ordem: int = 0

    @property
    def status_exibicao(self) -> StatusProgramacao:
        return status_programacao_exibicao(self.status, self.data_prevista)

    @property
    def data_referencia(self) -> str | None:
        """Dia em que a fase foi executada (ou está programada)."""
        return self.data_execucao or self.data_prevista


def _row(r) -> Programacao:
    return Programacao(id=r["id"], torre_id=r["torre_id"], fase=r["fase"],
                       data_prevista=r["data_prevista"], data_execucao=r["data_execucao"],
                       status=r["status"], responsavel=r["responsavel"],
                       observacoes=r["observacoes"], hora=r["hora"],
                       torre_identificacao=r["identificacao"],
                       torre_ordem=r["ordem"])


_SQL = """SELECT g.*, t.identificacao, t.ordem FROM programacao g
          JOIN torres t ON t.id = g.torre_id"""


MANTER = object()


def normalizar_hora(h: str | None) -> str | None:
    """Aceita "8", "8:5", "08h30", "0830" → "08:30"; vazio → None; inválido → erro."""
    import re
    h = (h or "").strip().lower().replace("h", ":").replace(".", ":")
    if not h or h in ("--:--", ":"):
        return None
    if re.fullmatch(r"\d{3,4}", h):
        h = h[:-2] + ":" + h[-2:]
    m = re.fullmatch(r"(\d{1,2})(?::(\d{0,2}))?", h)
    if not m or int(m.group(1)) > 23 or int(m.group(2) or 0) > 59:
        raise ErroValidacao(f"Horário inválido: “{h}” (use HH:MM).")
    return f"{int(m.group(1)):02d}:{int(m.group(2) or 0):02d}"     # “não alterar este campo” na edição em lote


class ProgramacaoService:
    def __init__(self, db, historico, fases):
        self.db, self.hist, self.fases = db, historico, fases

    def listar(self) -> list[Programacao]:
        return [_row(r) for r in self.db.query(_SQL + " ORDER BY COALESCE(g.data_execucao, "
                                                      "g.data_prevista), COALESCE(g.hora, '99'), "
                                                      "t.ordem, g.fase")]

    def por_torre(self, torre_id: int) -> dict[str, Programacao]:
        return {r["fase"]: _row(r) for r in self.db.query(_SQL + " WHERE g.torre_id=?",
                                                         (torre_id,))}

    def obter(self, pid: int) -> Programacao | None:
        r = self.db.query_one(_SQL + " WHERE g.id=?", (pid,))
        return _row(r) if r else None

    def existe(self, torre_id: int, fase: str) -> int | None:
        return self.db.scalar("SELECT id FROM programacao WHERE torre_id=? AND fase=?",
                              (torre_id, fase))

    def _validar(self, p: Programacao) -> None:
        if p.fase not in self.fases.ids():
            raise ErroValidacao("Escolha a fase.")
        if p.status not in {StatusProgramacao.PROGRAMADA.value, StatusProgramacao.EXECUTADA.value,
                            StatusProgramacao.CANCELADA.value}:
            raise ErroValidacao("Status inválido.")
        if p.status == StatusProgramacao.EXECUTADA.value and not p.data_execucao:
            raise ErroValidacao("Informe a data em que a fase foi executada.")
        if p.status == StatusProgramacao.PROGRAMADA.value and not p.data_prevista:
            raise ErroValidacao("Informe a data programada.")
        p.hora = normalizar_hora(p.hora)
        if p.data_execucao and p.status == StatusProgramacao.PROGRAMADA.value:
            p.status = StatusProgramacao.EXECUTADA.value

    def salvar(self, p: Programacao) -> int:
        self._validar(p)
        outro = self.existe(p.torre_id, p.fase)
        if outro and outro != p.id:
            raise ErroValidacao(f"Esta torre já tem {self.fases.nome(p.fase).lower()} programada. "
                                "Edite a programação existente.")
        with self.db.transacao():
            if p.id:
                antes = self.obter(p.id)
                self.db.execute(
                    """UPDATE programacao SET torre_id=?, fase=?, data_prevista=?, data_execucao=?,
                       status=?, responsavel=?, observacoes=?, hora=?,
                       atualizado_em=datetime('now','localtime') WHERE id=?""",
                    (p.torre_id, p.fase, p.data_prevista, p.data_execucao, p.status,
                     p.responsavel, p.observacoes, p.hora, p.id))
                self.hist.registrar("PROGRAMACAO", p.id, "ATUALIZAR",
                                    antes=antes.__dict__ if antes else None, depois=p.__dict__)
            else:
                p.id = self.db.execute(
                    """INSERT INTO programacao (torre_id, fase, data_prevista, data_execucao,
                       status, responsavel, observacoes, hora) VALUES (?,?,?,?,?,?,?,?)""",
                    (p.torre_id, p.fase, p.data_prevista, p.data_execucao, p.status,
                     p.responsavel, p.observacoes, p.hora)).lastrowid
                self.hist.registrar("PROGRAMACAO", p.id, "CRIAR", depois=p.__dict__)
        return p.id

    def excluir(self, pid: int) -> None:
        with self.db.transacao():
            self.db.execute("DELETE FROM programacao WHERE id=?", (pid,))
            self.hist.registrar("PROGRAMACAO", pid, "EXCLUIR")

    def marcar_executada(self, pid: int, data_execucao: str) -> None:
        p = self.obter(pid)
        if p:
            p.data_execucao = data_execucao
            p.status = StatusProgramacao.EXECUTADA.value
            self.salvar(p)

    def programar_lote(self, torre_ids: list[int], fase: str, data_prevista: str,
                       responsavel: str | None, atualizar_existentes: bool = False,
                       hora: str | None = None) -> tuple[int, int, int]:
        """Retorna (criadas, atualizadas, ignoradas)."""
        if not data_prevista:
            raise ErroValidacao("Informe a data programada.")
        criadas = atualizadas = ignoradas = 0
        with self.db.transacao():
            for tid in torre_ids:
                existente = self.existe(tid, fase)
                if existente:
                    atual = self.obter(existente)
                    if atualizar_existentes and atual.status != StatusProgramacao.EXECUTADA.value:
                        atual.data_prevista = data_prevista
                        atual.responsavel = responsavel or atual.responsavel
                        atual.hora = hora or atual.hora
                        self.salvar(atual)
                        atualizadas += 1
                    else:
                        ignoradas += 1
                    continue
                self.salvar(Programacao(None, tid, fase, data_prevista=data_prevista,
                                        responsavel=responsavel, hora=hora))
                criadas += 1
        return criadas, atualizadas, ignoradas

    # ------------------------------------------------------------------ lote
    def editar_lote(self, ids: list[int], data_prevista=MANTER, data_execucao=MANTER,
                    status=MANTER, responsavel=MANTER, observacoes=MANTER, hora=MANTER) -> int:
        """Altera vários itens de uma vez; só os campos informados (≠ MANTER) mudam."""
        alterados = 0
        with self.db.transacao():
            for pid in ids:
                p = self.obter(pid)
                if not p:
                    continue
                if data_prevista is not MANTER:
                    p.data_prevista = data_prevista or None
                if data_execucao is not MANTER:
                    p.data_execucao = data_execucao or None
                    if p.data_execucao and status is MANTER:
                        p.status = StatusProgramacao.EXECUTADA.value
                    elif not p.data_execucao and p.status == StatusProgramacao.EXECUTADA.value \
                            and status is MANTER:
                        p.status = StatusProgramacao.PROGRAMADA.value
                if status is not MANTER:
                    p.status = status
                    if status != StatusProgramacao.EXECUTADA.value and data_execucao is MANTER:
                        p.data_execucao = None
                if responsavel is not MANTER:
                    p.responsavel = responsavel or None
                if observacoes is not MANTER:
                    p.observacoes = observacoes or None
                if hora is not MANTER:
                    p.hora = hora or None
                try:
                    self._validar(p)
                except ErroValidacao as e:
                    raise ErroValidacao(f"Torre {p.torre_identificacao} "
                                        f"({self.fases.nome(p.fase)}): {e}")
                self.salvar(p)
                alterados += 1
        return alterados

    def excluir_lote(self, ids: list[int]) -> int:
        with self.db.transacao():
            for pid in ids:
                self.db.execute("DELETE FROM programacao WHERE id=?", (pid,))
            self.hist.registrar("PROGRAMACAO", None, "EXCLUIR_LOTE", antes={"ids": ids})
        return len(ids)

    def fases_anteriores_pendentes(self, torre_id: int, fase: str) -> list[str]:
        """Fases anteriores (na ordem definida) ainda não executadas nesta torre."""
        ordem = self.fases.ids()
        if fase not in ordem:
            return []
        feitas = {f for f, p in self.por_torre(torre_id).items()
                  if p.status == StatusProgramacao.EXECUTADA.value}
        return [self.fases.nome(f) for f in ordem[:ordem.index(fase)] if f not in feitas]

    def no_periodo(self, de: str, ate: str, fases: list[str] | None = None) -> list[Programacao]:
        return [p for p in self.listar() if p.data_referencia and de <= p.data_referencia[:10] <= ate
                and p.status != StatusProgramacao.CANCELADA.value
                and (not fases or p.fase in fases)]

    def resumo(self, total_torres: int, hoje: date | None = None) -> dict:
        """{fase_id: {total, sem_programacao, PROGRAMADA, EXECUTADA, ...}}"""
        res = {}
        itens = self.listar()
        for f in self.fases.listar():
            da_fase = [p for p in itens if p.fase == f.id]
            cont = {s: 0 for s in StatusProgramacao}
            for p in da_fase:
                cont[status_programacao_exibicao(p.status, p.data_prevista, hoje)] += 1
            res[f.id] = {"total": len(da_fase), "sem_programacao": max(0, total_torres - len(da_fase)),
                      **{s.value: n for s, n in cont.items()}}
        return res
