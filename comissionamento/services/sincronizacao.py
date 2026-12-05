"""Cópia local ⇄ banco publicado na pasta compartilhada.

Ninguém mantém o banco aberto dentro da pasta do OneDrive (isso gera "cópias de conflito"):
  - quem EDITA trabalha numa cópia local e PUBLICA (troca atômica) após cada alteração;
  - quem LÊ usa uma cópia local (snapshot), atualizada quando pede "Atualizar dados".
"""
from __future__ import annotations

import os
import sqlite3
import time
import uuid
from pathlib import Path


class ErroSincronizacao(RuntimeError):
    pass


def _conectar_ro(caminho: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"{caminho.resolve().as_uri()}?mode=ro", uri=True, timeout=10)


def copiar_banco(origem: Path, destino: Path, tentativas: int = 4) -> bool:
    """Copia origem → destino de forma consistente (API de backup do SQLite).
    Retorna False se a origem não existe."""
    origem, destino = Path(origem), Path(destino)
    if not origem.exists():
        return False
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(f".{destino.name}.{uuid.uuid4().hex}.tmp")
    ultimo_erro = None
    for i in range(tentativas):
        try:
            src = _conectar_ro(origem)
            dst = sqlite3.connect(str(tmp))
            try:
                src.backup(dst)
                ok = dst.execute("PRAGMA quick_check").fetchone()[0] == "ok"
            finally:
                dst.close()
                src.close()
            if not ok:
                raise ErroSincronizacao("O banco da pasta compartilhada está corrompido "
                                        "ou incompleto (sincronização em andamento?).")
            os.replace(tmp, destino)
            return True
        except (sqlite3.Error, OSError, ErroSincronizacao) as e:
            ultimo_erro = e
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            time.sleep(0.5 * (i + 1))
    raise ErroSincronizacao(f"Não foi possível ler o banco da pasta compartilhada: {ultimo_erro}")


def publicar(conexao_local: sqlite3.Connection, destino: Path, tentativas: int = 8) -> None:
    """Grava o banco local na pasta compartilhada: arquivo temporário + troca atômica."""
    destino = Path(destino)
    tmp = destino.with_name(f".{destino.stem}_{uuid.uuid4().hex}.tmp")
    dst = sqlite3.connect(str(tmp))
    try:
        conexao_local.backup(dst)
    finally:
        dst.close()
    ultimo = None
    for i in range(tentativas):
        try:
            os.replace(tmp, destino)
            return
        except PermissionError as e:      # arquivo momentaneamente preso pelo OneDrive
            ultimo = e
            time.sleep(0.3 * (i + 1))
    try:
        tmp.unlink(missing_ok=True)
    except OSError:
        pass
    raise ErroSincronizacao(f"Não foi possível publicar o banco na pasta compartilhada: {ultimo}")


def copias_de_conflito(pasta: Path, nome_banco: str = "comissionamento.db") -> list[Path]:
    """Arquivos que o OneDrive cria em conflito, ex.: 'comissionamento-NOTEBOOK.db'."""
    base = Path(nome_banco).stem
    return sorted(p for p in Path(pasta).glob(f"{base}*.db") if p.name != nome_banco)


def hash_arquivo(caminho: Path) -> str:
    """SHA-256 do arquivo (vazio se não existe/ilegível) — confirma que a sincronização terminou."""
    import hashlib
    h = hashlib.sha256()
    try:
        with open(caminho, "rb") as f:
            for bloco in iter(lambda: f.read(1 << 20), b""):
                h.update(bloco)
    except OSError:
        return ""
    return h.hexdigest()
