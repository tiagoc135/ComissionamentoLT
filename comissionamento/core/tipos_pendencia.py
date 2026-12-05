"""Tipos de pendência configuráveis e status da torre derivado deles.

Cada tipo tem um **efeito** sobre o comissionamento: impeditivo ou não impeditivo. A ordem da
lista é a prioridade: a torre é sinalizada pelo primeiro tipo (na ordem) que tiver pendência
aberta. Os dois tipos originais mantêm os ids "IMPEDITIVA" e "NAO_IMPEDITIVA".

O registro é global (um projeto aberto por vez) e é atualizado pelo serviço sempre que a
configuração é carregada ou alterada.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

EFEITOS = {"IMPEDITIVA": "Impede o comissionamento", "NAO_IMPEDITIVA": "Não impede o comissionamento"}
STATUS_FIXOS = {"LIBERADA": "Liberada", "NAO_INSPECIONADA": "Não inspecionada"}
MAX_TIPOS = 12


@dataclass
class TipoPendencia:
    id: str
    nome: str
    efeito: str = "NAO_IMPEDITIVA"
    descricao: str = ""

    @property
    def impeditiva(self) -> bool:
        return self.efeito == "IMPEDITIVA"

    @property
    def rotulo_status(self) -> str:
        n = self.nome
        if len(n) > 1 and n[1:2].islower():
            n = n[0].lower() + n[1:]
        return f"Pendência {n}"

    def dict(self) -> dict:
        return asdict(self)


PADRAO = [TipoPendencia("IMPEDITIVA", "Impeditiva", "IMPEDITIVA",
                        "Impede o comissionamento da torre até ser sanada."),
          TipoPendencia("NAO_IMPEDITIVA", "Não impeditiva", "NAO_IMPEDITIVA",
                        "Deve ser resolvida, mas não impede o comissionamento.")]
FIXOS = {"IMPEDITIVA", "NAO_IMPEDITIVA"}     # não podem ser excluídos (podem ser renomeados)

_atual: list[TipoPendencia] = list(PADRAO)


def de_config(lista) -> list[TipoPendencia]:
    tipos, vistos = [], set()
    for d in lista or []:
        try:
            t = TipoPendencia(str(d["id"]), str(d.get("nome") or d["id"]),
                              d.get("efeito") if d.get("efeito") in EFEITOS else "NAO_IMPEDITIVA",
                              d.get("descricao") or "")
        except (KeyError, TypeError):
            continue
        if t.id not in vistos:
            tipos.append(t)
            vistos.add(t.id)
    for p in PADRAO:                       # os dois originais existem sempre
        if p.id not in vistos:
            tipos.append(TipoPendencia(**p.dict()))
    return tipos


def definir(lista) -> None:
    global _atual
    _atual = de_config([t.dict() if isinstance(t, TipoPendencia) else t for t in lista])


def listar() -> list[TipoPendencia]:
    return list(_atual)


def ids() -> list[str]:
    return [t.id for t in _atual]


def obter(tid: str | None) -> TipoPendencia:
    for t in _atual:
        if t.id == tid:
            return t
    # tipo excluído/desconhecido: trata como não impeditivo, mostra o próprio id
    return TipoPendencia(tid or "?", tid or "?", "NAO_IMPEDITIVA")


def rotulo(tid: str | None) -> str:
    return obter(tid).nome


def impeditiva(tid: str | None) -> bool:
    return obter(tid).impeditiva


def ids_impeditivos() -> set[str]:
    return {t.id for t in _atual if t.impeditiva}


class StatusT(str):
    """Status da torre: id de um tipo de pendência, "LIBERADA" ou "NAO_INSPECIONADA".

    É uma str (compara com "IMPEDITIVA" etc.) com `.value` e `.label`, como os antigos enums."""

    @property
    def value(self) -> str:
        return str(self)

    @property
    def label(self) -> str:
        return rotulo_status(self)

    @property
    def impeditiva(self) -> bool:
        return str(self) in ids_impeditivos()


def rotulo_status(chave: str) -> str:
    if chave in STATUS_FIXOS:
        return STATUS_FIXOS[chave]
    return obter(chave).rotulo_status


def status_todos() -> list[StatusT]:
    """Todos os status possíveis, na ordem de prioridade (para legendas e filtros)."""
    return [StatusT(t.id) for t in _atual] + [StatusT(k) for k in STATUS_FIXOS]


def status_torre(status_inspecao: str, classificacoes_abertas) -> StatusT:
    """Primeiro tipo (na ordem configurada) com pendência aberta; senão liberada/não inspecionada."""
    abertas = set(classificacoes_abertas or ())
    if abertas:
        for t in _atual:
            if t.id in abertas:
                return StatusT(t.id)
        return StatusT(sorted(abertas)[0])          # tipo que não existe mais
    return StatusT("LIBERADA" if status_inspecao == "INSPECIONADA" else "NAO_INSPECIONADA")
