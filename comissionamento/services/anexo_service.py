"""Arquivos anexados (evidências): cópia para o diretório de dados, hash, miniaturas."""
from __future__ import annotations

import hashlib
import mimetypes
import shutil
import uuid
from pathlib import Path

from ..app.paths import DataPaths
from ..data.repositories.pendencias import Anexo, PendenciasRepository

EXT_IMAGEM = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tif", ".tiff"}
EXT_VIDEO = {".mp4", ".mov", ".avi", ".mkv", ".wmv", ".m4v", ".3gp", ".webm"}
EXT_DOC = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv",
           ".dwg", ".dxf", ".kmz", ".kml", ".zip"}


def tipo_arquivo(nome: str) -> str:
    ext = Path(nome).suffix.lower()
    if ext in EXT_IMAGEM:
        return "imagem"
    if ext in EXT_VIDEO:
        return "video"
    if ext in EXT_DOC:
        return "documento"
    return "arquivo"


def tamanho_legivel(n: int) -> str:
    for unidade in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidade == "GB":
            return f"{n:.0f} {unidade}" if unidade == "B" else f"{n:.1f} {unidade}"
        n /= 1024
    return f"{n} B"


class AnexoService:
    def __init__(self, paths: DataPaths, repo: PendenciasRepository):
        self.paths, self.repo = paths, repo

    @staticmethod
    def pasta_pendencia(torre_id: int, pendencia_id: int) -> str:
        return f"anexos/torres/{torre_id}/pendencias/{pendencia_id}/evidencias"

    @staticmethod
    def pasta_solucao(torre_id: int, pendencia_id: int, solucao_id: int) -> str:
        return f"anexos/torres/{torre_id}/pendencias/{pendencia_id}/solucoes/{solucao_id}"

    def adicionar(self, entidade: str, entidade_id: int, pasta_rel: str,
                  origem: str | Path) -> Anexo:
        origem = Path(origem)
        destino_dir = self.paths.raiz / pasta_rel
        destino_dir.mkdir(parents=True, exist_ok=True)
        from datetime import datetime
        destino = destino_dir / (f"{datetime.now():%Y%m%d-%H%M%S}_{uuid.uuid4().hex}"
                                 f"{origem.suffix.lower()}")
        h = hashlib.sha256()
        with origem.open("rb") as fi, destino.open("wb") as fo:
            for bloco in iter(lambda: fi.read(1024 * 1024), b""):
                h.update(bloco)
                fo.write(bloco)
        shutil.copystat(origem, destino, follow_symlinks=True)
        a = Anexo(id=None, entidade=entidade, entidade_id=entidade_id,
                  nome_original=origem.name, caminho_relativo=f"{pasta_rel}/{destino.name}",
                  mime=mimetypes.guess_type(origem.name)[0],
                  tamanho_bytes=destino.stat().st_size, sha256=h.hexdigest())
        a.id = self.repo.inserir_anexo(a)
        return a

    def listar(self, entidade: str, entidade_id: int) -> list[Anexo]:
        return self.repo.listar_anexos(entidade, entidade_id)

    def caminho(self, a: Anexo) -> Path:
        return self.paths.absoluto(a.caminho_relativo)

    def remover(self, a: Anexo) -> None:
        self.repo.excluir_anexo(a.id)
        self._apagar_arquivo(self.caminho(a))

    def remover_arquivos(self, anexos: list[Anexo]) -> None:
        for a in anexos:
            self._apagar_arquivo(self.caminho(a))

    @staticmethod
    def _apagar_arquivo(p: Path) -> None:
        try:
            p.unlink(missing_ok=True)
        except OSError:
            pass

    def apagar_pasta_torre(self, torre_id: int) -> None:
        shutil.rmtree(self.paths.anexos / "torres" / str(torre_id), ignore_errors=True)

    def miniatura(self, a: Anexo, tamanho: int = 160) -> Path | None:
        if tipo_arquivo(a.nome_original) != "imagem":
            return None
        destino = self.paths.cache / f"{a.sha256 or a.id}_{tamanho}.png"
        if destino.exists():
            return destino
        try:
            from PIL import Image, ImageOps
            with Image.open(self.caminho(a)) as im:
                im = ImageOps.exif_transpose(im)
                im.thumbnail((tamanho, tamanho))
                destino.parent.mkdir(parents=True, exist_ok=True)
                im.convert("RGBA").save(destino, "PNG")
            return destino
        except Exception:
            return None
