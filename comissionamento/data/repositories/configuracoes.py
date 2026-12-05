"""Configurações chave/valor (JSON) guardadas no próprio banco."""
import copy
import json

from ..database import Database
from ..defaults import CONFIG_PADRAO


class ConfiguracoesRepository:
    def __init__(self, db: Database):
        self.db = db

    def obter(self, chave: str, padrao=None):
        r = self.db.query_one("SELECT valor_json FROM configuracoes WHERE chave = ?", (chave,))
        if r is None:
            if padrao is not None:
                return padrao
            return copy.deepcopy(CONFIG_PADRAO.get(chave))
        valor = json.loads(r["valor_json"])
        base = CONFIG_PADRAO.get(chave)
        if isinstance(base, dict) and isinstance(valor, dict):   # novas chaves ganham o padrão
            mesclado = copy.deepcopy(base)
            mesclado.update(valor)
            return mesclado
        return valor

    def definir(self, chave: str, valor) -> None:
        self.db.execute(
            """INSERT INTO configuracoes (chave, valor_json) VALUES (?, ?)
               ON CONFLICT(chave) DO UPDATE SET valor_json = excluded.valor_json""",
            (chave, json.dumps(valor, ensure_ascii=False)))
