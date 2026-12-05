"""Enumerações do domínio."""
from enum import Enum


class _LabelEnum(str, Enum):
    @property
    def label(self) -> str:
        # chave inclui a classe: enums diferentes podem ter o mesmo valor ("IMPEDITIVA")
        return _ROTULOS.get((type(self).__name__, self.value), self.value)

    @classmethod
    def choices(cls):
        return [(m.value, m.label) for m in cls]


class Classificacao(_LabelEnum):
    IMPEDITIVA = "IMPEDITIVA"
    NAO_IMPEDITIVA = "NAO_IMPEDITIVA"


class StatusPendencia(_LabelEnum):
    ABERTA = "ABERTA"
    EM_ANDAMENTO = "EM_ANDAMENTO"
    AGUARDANDO_VERIFICACAO = "AGUARDANDO_VERIFICACAO"
    SANADA = "SANADA"
    CANCELADA = "CANCELADA"


STATUS_PENDENCIA_FECHADOS = {StatusPendencia.SANADA, StatusPendencia.CANCELADA}


class StatusInspecao(_LabelEnum):
    NAO_INSPECIONADA = "NAO_INSPECIONADA"
    INSPECIONADA = "INSPECIONADA"


class StatusTorre(_LabelEnum):
    """Status calculado, usado na sinalização da tela principal (ordem = prioridade)."""
    IMPEDITIVA = "IMPEDITIVA"
    NAO_IMPEDITIVA = "NAO_IMPEDITIVA"
    LIBERADA = "LIBERADA"
    NAO_INSPECIONADA = "NAO_INSPECIONADA"


class TipoCampo(_LabelEnum):
    TEXTO = "TEXTO"
    TEXTO_LONGO = "TEXTO_LONGO"
    NUMERO = "NUMERO"
    DATA = "DATA"
    LISTA = "LISTA"
    SIM_NAO = "SIM_NAO"


class SituacaoPrazo(_LabelEnum):
    VENCIDA = "VENCIDA"
    A_VENCER = "A_VENCER"
    NO_PRAZO = "NO_PRAZO"
    SEM_PRAZO = "SEM_PRAZO"
    FECHADA = "FECHADA"


class Fase(_LabelEnum):
    COMPLETACAO_MECANICA = "COMPLETACAO_MECANICA"
    COMISSIONAMENTO = "COMISSIONAMENTO"


class StatusProgramacao(_LabelEnum):
    PROGRAMADA = "PROGRAMADA"
    EXECUTADA = "EXECUTADA"
    CANCELADA = "CANCELADA"
    ATRASADA = "ATRASADA"          # só exibição (programada com data prevista no passado)


_LABELS = [

    (SituacaoPrazo.VENCIDA, "Prazo vencido"),
    (SituacaoPrazo.A_VENCER, "Prazo próximo"),
    (SituacaoPrazo.NO_PRAZO, "No prazo"),
    (SituacaoPrazo.SEM_PRAZO, "Sem prazo"),
    (SituacaoPrazo.FECHADA, "Encerrada"),
    (Fase.COMPLETACAO_MECANICA, "Completação mecânica"),
    (Fase.COMISSIONAMENTO, "Comissionamento"),
    (StatusProgramacao.PROGRAMADA, "Programada"),
    (StatusProgramacao.EXECUTADA, "Executada"),
    (StatusProgramacao.CANCELADA, "Cancelada"),
    (StatusProgramacao.ATRASADA, "Atrasada"),
    (Classificacao.IMPEDITIVA, "Impeditiva"),
    (Classificacao.NAO_IMPEDITIVA, "Não impeditiva"),
    (StatusPendencia.ABERTA, "Aberta"),
    (StatusPendencia.EM_ANDAMENTO, "Em andamento"),
    (StatusPendencia.AGUARDANDO_VERIFICACAO, "Aguardando verificação"),
    (StatusPendencia.SANADA, "Sanada"),
    (StatusPendencia.CANCELADA, "Cancelada"),
    (StatusInspecao.NAO_INSPECIONADA, "Não inspecionada"),
    (StatusInspecao.INSPECIONADA, "Inspecionada"),
    (StatusTorre.IMPEDITIVA, "Pendência impeditiva"),
    (StatusTorre.NAO_IMPEDITIVA, "Pendência não impeditiva"),
    (StatusTorre.LIBERADA, "Liberada"),
    (StatusTorre.NAO_INSPECIONADA, "Não inspecionada"),
    (TipoCampo.TEXTO, "Texto curto"),
    (TipoCampo.TEXTO_LONGO, "Texto longo"),
    (TipoCampo.NUMERO, "Número"),
    (TipoCampo.DATA, "Data"),
    (TipoCampo.LISTA, "Lista de opções"),
    (TipoCampo.SIM_NAO, "Sim / Não"),
]


# (classe, valor) -> rótulo  — evita colisão entre enums com o mesmo valor
_ROTULOS = {(type(m).__name__, m.value): r for m, r in _LABELS}
