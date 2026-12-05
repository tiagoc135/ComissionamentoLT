"""Casos de uso de pendências e soluções."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from ..core import tipos_pendencia as tp
from ..core.enums import Classificacao, StatusPendencia, STATUS_PENDENCIA_FECHADOS
from ..core.regras import situacao_prazo
from ..data.repositories.historico import HistoricoRepository
from ..data.repositories.pendencias import Pendencia, PendenciasRepository, Solucao
from .anexo_service import AnexoService
from .erros import ErroValidacao


class PendenciaService:
    def __init__(self, db, repo: PendenciasRepository, anexos: AnexoService,
                 historico: HistoricoRepository, config):
        self.db, self.repo, self.anexos, self.hist, self.config = (
            db, repo, anexos, historico, config)

    # ------------------------------------------------------------------ leitura
    def listar_por_torre(self, torre_id: int) -> list[Pendencia]:
        return self.repo.listar_por_torre(torre_id)

    def listar_todas(self) -> list[Pendencia]:
        return self.repo.listar_todas()

    def obter(self, pid: int) -> Pendencia | None:
        return self.repo.obter(pid)

    def solucoes(self, pid: int) -> list[Solucao]:
        return self.repo.listar_solucoes(pid)

    def sugestoes(self, coluna: str) -> list[str]:
        return self.repo.valores_distintos(coluna)

    def dias_antecedencia(self) -> int:
        return int(self.config.notificacoes().get("dias_antecedencia", 3))

    def situacao(self, p: Pendencia, hoje: date | None = None):
        return situacao_prazo(p.data_prevista_resolucao, p.status, self.dias_antecedencia(), hoje)

    # ------------------------------------------------------------------ validação
    @staticmethod
    def _validar(p: Pendencia) -> None:
        p.titulo = (p.titulo or "").strip()
        if not p.titulo:
            raise ErroValidacao("Informe o título/resumo da pendência.")
        if p.classificacao not in tp.ids():
            raise ErroValidacao("Informe se a pendência é impeditiva ou não impeditiva.")
        if not p.data_identificacao:
            raise ErroValidacao("Informe a data de identificação.")
        if not (p.identificado_por or "").strip():
            raise ErroValidacao("Informe quem identificou a pendência.")
        if p.data_prevista_resolucao and p.data_prevista_resolucao < p.data_identificacao:
            raise ErroValidacao("A data proposta para resolução não pode ser anterior "
                                "à data de identificação.")
        if StatusPendencia(p.status) == StatusPendencia.SANADA and not p.data_resolucao:
            p.data_resolucao = date.today().isoformat()
        if StatusPendencia(p.status) not in STATUS_PENDENCIA_FECHADOS:
            p.data_resolucao = None

    # ------------------------------------------------------------------ escrita
    def salvar(self, p: Pendencia, novos_arquivos: list[str] | None = None) -> int:
        self._validar(p)
        with self.db.transacao():
            if p.id:
                antes = self.repo.obter(p.id)
                self.repo.atualizar(p)
                self.hist.registrar("PENDENCIA", p.id, "ATUALIZAR",
                                    antes=antes.__dict__ if antes else None, depois=p.__dict__)
            else:
                p.numero = self.repo.proximo_numero(p.torre_id)
                p.id = self.repo.inserir(p)
                self.hist.registrar("PENDENCIA", p.id, "CRIAR", depois=p.__dict__)
            pasta = AnexoService.pasta_pendencia(p.torre_id, p.id)
            for arq in novos_arquivos or []:
                self.anexos.adicionar("PENDENCIA", p.id, pasta, arq)
        return p.id

    def excluir(self, pid: int) -> None:
        p = self.repo.obter(pid)
        if not p:
            return
        arquivos = self.repo.anexos_de_pendencia_completa(pid)
        with self.db.transacao():
            for s in self.repo.listar_solucoes(pid):
                self.db.execute("DELETE FROM anexos WHERE entidade='SOLUCAO' AND entidade_id=?",
                                (s.id,))
            self.db.execute("DELETE FROM anexos WHERE entidade='PENDENCIA' AND entidade_id=?",
                            (pid,))
            self.repo.excluir(pid)
            self.hist.registrar("PENDENCIA", pid, "EXCLUIR", antes=p.__dict__)
        self.anexos.remover_arquivos(arquivos)

    def registrar_solucao(self, s: Solucao, novo_status: str | None,
                          novos_arquivos: list[str] | None = None) -> int:
        """Registra a solução e, opcionalmente, muda o status da pendência."""
        s.descricao = (s.descricao or "").strip()
        if not s.descricao:
            raise ErroValidacao("Descreva a solução aplicada.")
        if not s.data_solucao:
            raise ErroValidacao("Informe a data da solução.")
        p = self.repo.obter(s.pendencia_id)
        if not p:
            raise ErroValidacao("Pendência não encontrada.")
        if s.data_solucao < p.data_identificacao:
            raise ErroValidacao("A data da solução não pode ser anterior à identificação.")
        with self.db.transacao():
            if s.id:
                self.repo.atualizar_solucao(s)
                self.hist.registrar("SOLUCAO", s.id, "ATUALIZAR", depois=s.__dict__)
            else:
                s.id = self.repo.inserir_solucao(s)
                self.hist.registrar("SOLUCAO", s.id, "CRIAR", depois=s.__dict__)
            pasta = AnexoService.pasta_solucao(p.torre_id, p.id, s.id)
            for arq in novos_arquivos or []:
                self.anexos.adicionar("SOLUCAO", s.id, pasta, arq)
            if novo_status and novo_status != p.status:
                p.status = novo_status
                if novo_status == StatusPendencia.SANADA.value:
                    p.data_resolucao = s.data_verificacao or s.data_solucao
                self._validar(p)
                self.repo.atualizar(p)
                self.hist.registrar("PENDENCIA", p.id, "STATUS", depois={"status": p.status})
        return s.id

    def excluir_solucao(self, sid: int, pendencia_id: int) -> None:
        arquivos = self.repo.listar_anexos("SOLUCAO", sid)
        with self.db.transacao():
            self.db.execute("DELETE FROM anexos WHERE entidade='SOLUCAO' AND entidade_id=?", (sid,))
            self.repo.excluir_solucao(sid)
            self.hist.registrar("SOLUCAO", sid, "EXCLUIR", antes={"pendencia_id": pendencia_id})
        self.anexos.remover_arquivos(arquivos)

    def anexar(self, entidade: str, entidade_id: int, arquivos: list[str]) -> None:
        """Anexa arquivos a uma pendência ou solução já existente."""
        if entidade == "PENDENCIA":
            p = self.repo.obter(entidade_id)
            pasta = AnexoService.pasta_pendencia(p.torre_id, p.id)
        else:
            r = self.db.query_one("SELECT pendencia_id FROM solucoes WHERE id=?", (entidade_id,))
            p = self.repo.obter(r["pendencia_id"])
            pasta = AnexoService.pasta_solucao(p.torre_id, p.id, entidade_id)
        with self.db.transacao():
            for arq in arquivos:
                if Path(arq).is_file():
                    self.anexos.adicionar(entidade, entidade_id, pasta, arq)
