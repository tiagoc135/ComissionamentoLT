"""Regras de negócio puras (sem Qt, sem banco)."""
import re
import unicodedata

from datetime import date

from .enums import (STATUS_PENDENCIA_FECHADOS, SituacaoPrazo, StatusInspecao,
                    StatusProgramacao, StatusPendencia, StatusTorre)


def _data(iso: str | None) -> date | None:
    try:
        return date.fromisoformat((iso or "")[:10]) if iso else None
    except ValueError:
        return None


def situacao_prazo(data_prevista: str | None, status: str, dias_antecedencia: int,
                   hoje: date | None = None) -> SituacaoPrazo:
    if StatusPendencia(status) in STATUS_PENDENCIA_FECHADOS:
        return SituacaoPrazo.FECHADA
    prazo = _data(data_prevista)
    if prazo is None:
        return SituacaoPrazo.SEM_PRAZO
    hoje = hoje or date.today()
    if prazo < hoje:
        return SituacaoPrazo.VENCIDA
    if (prazo - hoje).days <= dias_antecedencia:
        return SituacaoPrazo.A_VENCER
    return SituacaoPrazo.NO_PRAZO


def dias_para_prazo(data_prevista: str | None, hoje: date | None = None) -> int | None:
    """Positivo = faltam N dias; negativo = atrasada há N dias."""
    prazo = _data(data_prevista)
    return None if prazo is None else (prazo - (hoje or date.today())).days


def status_programacao_exibicao(status: str, data_prevista: str | None,
                                hoje: date | None = None) -> StatusProgramacao:
    if status == StatusProgramacao.PROGRAMADA.value:
        prev = _data(data_prevista)
        if prev and prev < (hoje or date.today()):
            return StatusProgramacao.ATRASADA
    return StatusProgramacao(status)


def dias_resolucao(data_identificacao: str | None, data_resolucao: str | None) -> int | None:
    a, b = _data(data_identificacao), _data(data_resolucao)
    return (b - a).days if a and b else None


def formatar_data(iso: str | None) -> str:
    d = _data(iso)
    return d.strftime("%d/%m/%Y") if d else "—"


def calcular_status_torre(status_inspecao: str, classificacoes_abertas):
    """Status da torre a partir das classificações das pendências abertas (ver tipos_pendencia).

    Aceita uma lista de classificações ou um dict {classificação: quantidade}."""
    from . import tipos_pendencia
    if isinstance(classificacoes_abertas, dict):
        classificacoes_abertas = [k for k, n in classificacoes_abertas.items() if n]
    return tipos_pendencia.status_torre(status_inspecao, classificacoes_abertas)


_NUM_RE = re.compile(r"(\d+)")


def chave_ordenacao_natural(texto: str):
    """'T-2' < 'T-10' (ordenação natural)."""
    partes = _NUM_RE.split(texto or "")
    return [(0, int(p)) if p.isdigit() else (1, p.lower()) for p in partes]


def slugify(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    texto = re.sub(r"[^a-zA-Z0-9]+", "_", texto).strip("_").lower()
    return texto or "campo"


def normalizar_busca(texto: str) -> str:
    """Remove acentos e caixa para busca."""
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return texto.lower().strip()


def gerar_identificacoes(prefixo: str, inicio: int, fim: int, digitos: int = 0,
                         sufixo: str = "") -> list[str]:
    if fim < inicio:
        inicio, fim = fim, inicio
    return [f"{prefixo}{str(n).zfill(digitos)}{sufixo}" for n in range(inicio, fim + 1)]
