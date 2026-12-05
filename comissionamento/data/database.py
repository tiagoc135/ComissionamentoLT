"""Conexão SQLite, transações e aplicação de migrações."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .migrations import MIGRACOES


class BancoMaisNovoError(RuntimeError):
    """O banco foi criado por uma versão mais nova do programa."""


class ErroSomenteLeitura(RuntimeError):
    """Tentativa de gravar no modo somente leitura."""

    def __init__(self, motivo: str = ""):
        super().__init__(motivo or "Modo somente leitura: outro usuário está editando ou a "
                                   "conexão caiu. Nenhuma alteração foi salva.")


_COMANDOS_ESCRITA = ("INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "DROP", "ALTER")


class Database:
    def __init__(self, caminho: str | Path, migracoes=None, on_escrita=None):
        self.caminho = Path(caminho)
        self._migracoes = migracoes if migracoes is not None else MIGRACOES
        self.on_escrita = on_escrita          # chamado após cada alteração confirmada
        self.somente_leitura = False
        self.motivo_leitura = ""
        self._escreveu = False
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.caminho), isolation_level=None,
                                    detect_types=0, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        # DELETE (e não WAL) para funcionar com segurança também em pastas de rede/OneDrive
        self.conn.execute("PRAGMA journal_mode = DELETE")
        self.conn.execute("PRAGMA busy_timeout = 5000")
        self._profundidade = 0
        self.migrar()

    # ---------------------------------------------------------------- consultas
    def execute(self, sql: str, params=()) -> sqlite3.Cursor:
        escrita = sql.lstrip().upper().startswith(_COMANDOS_ESCRITA)
        if escrita and self.somente_leitura:
            raise ErroSomenteLeitura(self.motivo_leitura)
        cur = self.conn.execute(sql, params)
        if escrita:
            if self._profundidade == 0:
                self._notificar()
            else:
                self._escreveu = True
        return cur

    def _notificar(self):
        if self.on_escrita:
            try:
                self.on_escrita()
            except Exception:
                pass

    def query(self, sql: str, params=()) -> list[sqlite3.Row]:
        return self.conn.execute(sql, params).fetchall()

    def query_one(self, sql: str, params=()) -> sqlite3.Row | None:
        return self.conn.execute(sql, params).fetchone()

    def scalar(self, sql: str, params=()):
        row = self.conn.execute(sql, params).fetchone()
        return row[0] if row else None

    @contextmanager
    def transacao(self):
        """Transação aninhável (só a mais externa faz COMMIT/ROLLBACK)."""
        externa = self._profundidade == 0
        if externa and self.somente_leitura:
            raise ErroSomenteLeitura(self.motivo_leitura)
        if externa:
            self._escreveu = False
            self.conn.execute("BEGIN IMMEDIATE")
        self._profundidade += 1
        try:
            yield self
        except Exception:
            self._profundidade -= 1
            if externa:
                self.conn.execute("ROLLBACK")
            raise
        else:
            self._profundidade -= 1
            if externa:
                self.conn.execute("COMMIT")
                if self._escreveu:
                    self._notificar()

    # ---------------------------------------------------------------- migrações
    @property
    def versao(self) -> int:
        return self.conn.execute("PRAGMA user_version").fetchone()[0]

    def migrar(self) -> None:
        atual = self.versao
        maxima = max(v for v, _ in self._migracoes)
        if atual > maxima:
            raise BancoMaisNovoError(
                f"Este banco de dados é da versão {atual}, mais nova que a suportada "
                f"por este programa ({maxima}). Atualize o programa (outro usuário já usa "
                f"uma versão mais nova).")
        for versao, sql in sorted(self._migracoes):
            if versao <= atual:
                continue
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                for comando in _separar_sql(sql):
                    self.conn.execute(comando)
                self.conn.execute(f"PRAGMA user_version = {int(versao)}")
                self.conn.execute("COMMIT")
            except Exception:
                self.conn.execute("ROLLBACK")
                raise

    def backup_para(self, destino: str | Path) -> None:
        alvo = sqlite3.connect(str(destino))
        try:
            self.conn.backup(alvo)
        finally:
            alvo.close()

    def fechar(self) -> None:
        self.conn.close()


def _separar_sql(script: str) -> list[str]:
    comandos, buffer = [], ""
    for linha in script.splitlines(keepends=True):
        buffer += linha
        if sqlite3.complete_statement(buffer):
            if buffer.strip():
                comandos.append(buffer.strip())
            buffer = ""
    if buffer.strip():
        comandos.append(buffer.strip())
    return comandos
