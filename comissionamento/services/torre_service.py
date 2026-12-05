"""Casos de uso das torres."""
from __future__ import annotations

from ..core.enums import StatusInspecao, TipoCampo
from ..core.regras import calcular_status_torre, chave_ordenacao_natural, gerar_identificacoes
from ..data.repositories.campos import CamposRepository
from ..data.repositories.historico import HistoricoRepository
from ..data.repositories.torres import Torre, TorreResumo, TorresRepository
from .erros import ErroValidacao


class TorreService:
    def __init__(self, db, torres: TorresRepository, campos: CamposRepository,
                 historico: HistoricoRepository):
        self.db, self.repo, self.campos, self.hist = db, torres, campos, historico

    # ------------------------------------------------------------------ leitura
    def listar_resumo(self) -> list[TorreResumo]:
        itens = self.repo.listar_resumo()
        itens.sort(key=lambda t: (t.ordem, chave_ordenacao_natural(t.identificacao)))
        return itens

    @staticmethod
    def status(t: TorreResumo):
        return calcular_status_torre(t.status_inspecao, t.abertas_por_tipo)

    def obter(self, torre_id: int) -> Torre | None:
        return self.repo.obter(torre_id)

    def contar(self) -> int:
        return self.repo.contar()

    # ------------------------------------------------------------------ escrita
    def _validar(self, t: Torre) -> None:
        t.identificacao = (t.identificacao or "").strip()
        if not t.identificacao:
            raise ErroValidacao("Informe a identificação da torre (ex.: T-001).")
        existente = self.repo.id_por_identificacao(t.identificacao)
        if existente and existente != t.id:
            raise ErroValidacao(f"Já existe uma torre “{t.identificacao}”.")
        if t.status_inspecao not in {s.value for s in StatusInspecao}:
            raise ErroValidacao("Status de inspeção inválido.")
        if t.status_inspecao == StatusInspecao.NAO_INSPECIONADA.value:
            t.data_inspecao = None
        for campo in self.campos.listar(True):
            valor = (t.valores.get(campo.id) or "").strip()
            if campo.obrigatorio and not valor:
                raise ErroValidacao(f"O campo “{campo.rotulo}” é obrigatório.")
            if valor and campo.tipo == TipoCampo.NUMERO.value:
                try:
                    float(valor.replace(",", "."))
                except ValueError:
                    raise ErroValidacao(f"O campo “{campo.rotulo}” deve ser numérico.")

    def criar(self, t: Torre) -> int:
        self._validar(t)
        if not t.ordem:
            t.ordem = self.repo.proxima_ordem()
        with self.db.transacao():
            tid = self.repo.inserir(t)
            self.hist.registrar("TORRE", tid, "CRIAR", depois=t.__dict__)
        return tid

    def atualizar(self, t: Torre) -> None:
        self._validar(t)
        with self.db.transacao():
            antes = self.repo.obter(t.id)
            self.repo.atualizar(t)
            self.hist.registrar("TORRE", t.id, "ATUALIZAR",
                                antes=antes.__dict__ if antes else None, depois=t.__dict__)

    def excluir(self, torre_id: int) -> None:
        with self.db.transacao():
            antes = self.repo.obter(torre_id)
            self.repo.excluir(torre_id)
            self.hist.registrar("TORRE", torre_id, "EXCLUIR",
                                antes=antes.__dict__ if antes else None)

    def criar_em_lote(self, prefixo: str, inicio: int, fim: int, digitos: int,
                      sufixo: str = "", valores_comuns: dict[int, str] | None = None
                      ) -> tuple[list[str], list[str]]:
        """Cria várias torres de uma vez. Retorna (criadas, ignoradas_por_já_existirem)."""
        ids = gerar_identificacoes(prefixo, inicio, fim, digitos, sufixo)
        if len(ids) > 5000:
            raise ErroValidacao("Limite de 5000 torres por lote.")
        existentes = self.repo.identificacoes()
        criadas, ignoradas = [], []
        ordem = self.repo.proxima_ordem()
        with self.db.transacao():
            for ident in ids:
                if ident.lower() in existentes:
                    ignoradas.append(ident)
                    continue
                t = Torre(id=None, identificacao=ident, ordem=ordem,
                          valores=dict(valores_comuns or {}))
                self.repo.inserir(t)
                ordem += 1
                criadas.append(ident)
            if criadas:
                self.hist.registrar("TORRE", None, "CRIAR_LOTE",
                                    depois={"quantidade": len(criadas),
                                            "de": criadas[0], "ate": criadas[-1]})
        return criadas, ignoradas
