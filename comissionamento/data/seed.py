"""Carga inicial de um banco novo."""
import json

from .database import Database
from .defaults import CAMPOS_PADRAO, CONFIG_PADRAO, TIPOS_TORRE_PADRAO


def aplicar_seed(db: Database) -> None:
    with db.transacao():
        if db.scalar("SELECT COUNT(*) FROM campos_definicao") == 0:
            for ordem, (chave, rotulo, tipo, grupo, no_card) in enumerate(CAMPOS_PADRAO):
                db.execute(
                    """INSERT INTO campos_definicao
                       (chave, rotulo, tipo, grupo, ordem, padrao_sistema, exibir_no_card)
                       VALUES (?, ?, ?, ?, ?, 1, ?)""",
                    (chave, rotulo, tipo, grupo, ordem * 10, no_card))
        if db.scalar("SELECT COUNT(*) FROM tipos_torre") == 0:
            for nome, pes, estais, mastros, fases, cabos, nomes_cabos, desc in TIPOS_TORRE_PADRAO:
                db.execute("""INSERT INTO tipos_torre (nome, pes, estais, mastros, fases, cabos,
                              nomes_cabos, descricao, padrao) VALUES (?,?,?,?,?,?,?,?,1)""",
                           (nome, pes, estais, mastros, fases, cabos, nomes_cabos, desc))
        for chave, valor in CONFIG_PADRAO.items():
            db.execute("INSERT OR IGNORE INTO configuracoes (chave, valor_json) VALUES (?, ?)",
                       (chave, json.dumps(valor, ensure_ascii=False)))
