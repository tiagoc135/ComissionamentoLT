"""Backups rotativos do banco de dados."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

MANTER = 10


def fazer_backup(db, pasta: Path, motivo: str = "auto", manter: int = MANTER) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")
    destino = pasta / f"comissionamento_{carimbo}_{motivo}.db"
    db.backup_para(destino)
    if motivo == "auto":
        autos = sorted(pasta.glob("comissionamento_*_auto.db"))
        for antigo in autos[:-manter]:
            try:
                antigo.unlink()
            except OSError:
                pass
    return destino
