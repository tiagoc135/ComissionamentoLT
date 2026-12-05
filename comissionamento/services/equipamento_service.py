"""Equipamentos necessários em cada fase (com calibração, responsável, guarda e fotos)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, timedelta

from .anexo_service import AnexoService
from .erros import ErroValidacao

SITUACOES = ["Disponível", "Em uso", "Reservado", "Em manutenção", "Em calibração", "Indisponível"]
ESTADOS_CALIBRACAO = ["Calibrado", "Calibração vencida", "Em calibração",
                      "Aguardando calibração", "Não se aplica"]
DIAS_ALERTA_CALIBRACAO = 30


@dataclass
class Equipamento:
    id: int | None
    nome: str
    codigo: str | None = None
    fases: list[str] = field(default_factory=list)
    descricao: str | None = None
    fabricante_modelo: str | None = None
    numero_serie: str | None = None
    quantidade: int = 1
    situacao: str | None = "Disponível"
    estado_calibracao: str | None = None
    data_calibracao: str | None = None
    validade_calibracao: str | None = None
    certificado: str | None = None
    responsavel: str | None = None
    local_guarda: str | None = None
    previsao_inicio: str | None = None
    previsao_fim: str | None = None
    observacoes: str | None = None
    qtd_fotos: int = 0

    def situacao_calibracao(self, hoje: date | None = None) -> str:
        """OK | A_VENCER | VENCIDA | NA (não se aplica / sem data)."""
        if self.estado_calibracao == "Não se aplica":
            return "NA"
        if self.estado_calibracao == "Calibração vencida":
            return "VENCIDA"
        if not self.validade_calibracao:
            return "NA" if not self.estado_calibracao else "SEM_DATA"
        hoje = hoje or date.today()
        val = date.fromisoformat(self.validade_calibracao[:10])
        if val < hoje:
            return "VENCIDA"
        if val <= hoje + timedelta(days=DIAS_ALERTA_CALIBRACAO):
            return "A_VENCER"
        return "OK"


_COLS = ("nome, codigo, fases_json, descricao, fabricante_modelo, numero_serie, quantidade, "
         "situacao, estado_calibracao, data_calibracao, validade_calibracao, certificado, "
         "responsavel, local_guarda, previsao_inicio, previsao_fim, observacoes")


def _row(r) -> Equipamento:
    return Equipamento(r["id"], r["nome"], r["codigo"], json.loads(r["fases_json"] or "[]"),
                       r["descricao"], r["fabricante_modelo"], r["numero_serie"],
                       r["quantidade"] or 1, r["situacao"], r["estado_calibracao"],
                       r["data_calibracao"], r["validade_calibracao"], r["certificado"],
                       r["responsavel"], r["local_guarda"], r["previsao_inicio"],
                       r["previsao_fim"], r["observacoes"],
                       r["fotos"] if "fotos" in r.keys() else 0)


class EquipamentoService:
    def __init__(self, db, anexos: AnexoService, historico):
        self.db, self.anexos, self.hist = db, anexos, historico

    def listar(self, fase: str | None = None) -> list[Equipamento]:
        itens = [_row(r) for r in self.db.query(
            "SELECT e.*, (SELECT COUNT(*) FROM anexos a WHERE a.entidade='EQUIPAMENTO' AND "
            "a.entidade_id=e.id) AS fotos FROM equipamentos e ORDER BY e.nome COLLATE NOCASE")]
        return [e for e in itens if not fase or fase in e.fases]

    def obter(self, eid: int) -> Equipamento | None:
        return next((e for e in self.listar() if e.id == eid), None)

    @staticmethod
    def pasta(eid: int) -> str:
        return f"anexos/equipamentos/{eid}"

    def salvar(self, e: Equipamento, novos_arquivos: list[str] | None = None) -> int:
        e.nome = " ".join((e.nome or "").split())
        if not e.nome:
            raise ErroValidacao("Informe o nome do equipamento.")
        if e.quantidade is None or int(e.quantidade) < 1:
            raise ErroValidacao("A quantidade deve ser pelo menos 1.")
        if e.previsao_inicio and e.previsao_fim and e.previsao_fim < e.previsao_inicio:
            raise ErroValidacao("A previsão de término não pode ser anterior ao início.")
        if e.codigo:
            dup = self.db.scalar("SELECT id FROM equipamentos WHERE codigo=? COLLATE NOCASE",
                                 (e.codigo.strip(),))
            if dup and dup != e.id:
                raise ErroValidacao(f"Já existe um equipamento com o código “{e.codigo}”.")
        vals = (e.nome, (e.codigo or "").strip() or None, json.dumps(e.fases), e.descricao,
                e.fabricante_modelo, e.numero_serie, int(e.quantidade), e.situacao,
                e.estado_calibracao, e.data_calibracao, e.validade_calibracao, e.certificado,
                e.responsavel, e.local_guarda, e.previsao_inicio, e.previsao_fim, e.observacoes)
        with self.db.transacao():
            if e.id:
                sets = ", ".join(f"{c.strip()}=?" for c in _COLS.split(","))
                self.db.execute(f"UPDATE equipamentos SET {sets}, "
                                f"atualizado_em=datetime('now','localtime') WHERE id=?",
                                vals + (e.id,))
                self.hist.registrar("EQUIPAMENTO", e.id, "ATUALIZAR", depois=e.__dict__)
            else:
                e.id = self.db.execute(f"INSERT INTO equipamentos ({_COLS}) VALUES "
                                       f"({','.join('?' * 17)})", vals).lastrowid
                self.hist.registrar("EQUIPAMENTO", e.id, "CRIAR", depois=e.__dict__)
            for arq in novos_arquivos or []:
                self.anexos.adicionar("EQUIPAMENTO", e.id, self.pasta(e.id), arq)
        return e.id

    def excluir(self, eid: int) -> None:
        arquivos = self.anexos.listar("EQUIPAMENTO", eid)
        with self.db.transacao():
            self.db.execute("DELETE FROM anexos WHERE entidade='EQUIPAMENTO' AND entidade_id=?",
                            (eid,))
            self.db.execute("DELETE FROM equipamentos WHERE id=?", (eid,))
            self.hist.registrar("EQUIPAMENTO", eid, "EXCLUIR")
        self.anexos.remover_arquivos(arquivos)

    def alertas_calibracao(self, hoje: date | None = None) -> dict[str, int]:
        cont = {"VENCIDA": 0, "A_VENCER": 0, "OK": 0, "NA": 0, "SEM_DATA": 0}
        for e in self.listar():
            cont[e.situacao_calibracao(hoje)] += 1
        return cont
