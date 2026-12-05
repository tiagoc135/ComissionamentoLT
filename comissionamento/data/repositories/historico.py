"""Registro simples de auditoria."""
import getpass
import json

from ..database import Database


USUARIO_ATUAL = ""      # definido na inicialização (nome escolhido no programa)


def _usuario() -> str:
    if USUARIO_ATUAL:
        return USUARIO_ATUAL
    try:
        return getpass.getuser()
    except Exception:
        return ""


class HistoricoRepository:
    def __init__(self, db: Database):
        self.db = db

    def registrar(self, entidade: str, entidade_id, acao: str, antes=None, depois=None) -> None:
        self.db.execute(
            """INSERT INTO historico (entidade, entidade_id, acao, antes_json, depois_json, usuario)
               VALUES (?,?,?,?,?,?)""",
            (entidade, entidade_id, acao,
             json.dumps(antes, ensure_ascii=False, default=str) if antes is not None else None,
             json.dumps(depois, ensure_ascii=False, default=str) if depois is not None else None,
             _usuario()))
