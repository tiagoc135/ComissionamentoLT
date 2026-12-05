"""Caminhos: pasta compartilhada (OneDrive) + pasta local de trabalho (não sincronizada)."""
from __future__ import annotations

from pathlib import Path

DB_NOME = "comissionamento.db"


class DataPaths:
    def __init__(self, raiz: str | Path, local: str | Path | None = None):
        self.raiz = Path(raiz)
        if local is None:
            from .app_config import local_dir_para
            local = local_dir_para(self.raiz)
        self.local = Path(local)

    # ---------------------------------------------------------------- compartilhado
    @property
    def db(self) -> Path:                 # banco PUBLICADO (pasta compartilhada)
        return self.raiz / DB_NOME

    @property
    def anexos(self) -> Path:
        return self.raiz / "anexos"

    @property
    def logos(self) -> Path:
        return self.raiz / "logos"

    @property
    def relatorios(self) -> Path:
        return self.raiz / "relatorios"

    @property
    def exportacoes(self) -> Path:
        return self.raiz / "exportacoes"

    @property
    def backups(self) -> Path:
        return self.raiz / "backups"

    # ---------------------------------------------------------------- local
    @property
    def db_trabalho(self) -> Path:        # cópia de quem está editando
        return self.local / "trabalho.db"

    @property
    def db_leitura(self) -> Path:         # cópia de quem está em somente leitura
        return self.local / "leitura.db"

    @property
    def db_agente(self) -> Path:          # cópia usada pelo agente de notificações
        return self.local / "agente.db"

    @property
    def db_local(self) -> Path:           # dados só deste usuário (notificações)
        return self.local / "local.db"

    @property
    def cache(self) -> Path:
        return self.local / "miniaturas"

    def garantir(self) -> None:
        for p in (self.raiz, self.anexos, self.logos, self.relatorios, self.exportacoes,
                  self.backups, self.local, self.cache):
            p.mkdir(parents=True, exist_ok=True)

    def relativo(self, caminho: str | Path) -> str:
        return Path(caminho).resolve().relative_to(self.raiz.resolve()).as_posix()

    def absoluto(self, relativo: str) -> Path:
        return self.raiz / Path(relativo)

    @staticmethod
    def parece_diretorio_de_dados(caminho: str | Path) -> bool:
        return (Path(caminho) / DB_NOME).exists()
