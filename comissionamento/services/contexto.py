"""Ponto único de acesso aos serviços (injeção de dependência simples)."""
from __future__ import annotations

from pathlib import Path

from ..app.app_config import Preferencias
from ..app.paths import DataPaths
from ..data.database import Database
from ..data.migrations_local import MIGRACOES_LOCAL
from ..data.repositories.campos import CamposRepository
from ..data.repositories.configuracoes import ConfiguracoesRepository
from ..data.repositories.historico import HistoricoRepository
from ..data.repositories.pendencias import PendenciasRepository
from ..data.repositories.torres import TorresRepository
from ..data.seed import aplicar_seed
from .agenda_service import AgendaService
from .anexo_service import AnexoService
from .cadastros_service import FasesService, TiposPendenciaService, ListasService, TiposTorreService
from .campo_service import CampoService
from .equipamento_service import EquipamentoService
from .notificacao_service import NotificacaoService
from .pendencia_service import PendenciaService
from .programacao_service import ProgramacaoService
from .torre_service import TorreService


class Contexto:
    """
    banco:            arquivo SQLite a abrir (padrão: o da pasta de dados — usado nos testes;
                      o programa passa a cópia local de trabalho ou de leitura)
    somente_leitura:  bloqueia qualquer gravação no banco (modo leitura)
    on_escrita:       chamado após cada alteração confirmada (publicação na pasta compartilhada)
    preferencias:     preferências locais do usuário (notificações / e-mail)
    """

    def __init__(self, data_dir: str, banco: str | Path | None = None,
                 somente_leitura: bool = False, on_escrita=None, motivo_leitura: str = "",
                 preferencias: Preferencias | None = None, local_dir: str | Path | None = None):
        self.paths = DataPaths(data_dir, local_dir)
        self.paths.garantir()
        self.preferencias = preferencias or Preferencias()
        self.db = Database(banco or self.paths.db, on_escrita=None)
        aplicar_seed(self.db)
        self.db.on_escrita = on_escrita
        self.definir_somente_leitura(somente_leitura, motivo_leitura)
        self.db_local = Database(self.paths.db_local, migracoes=MIGRACOES_LOCAL)

        self.config = ConfiguracoesRepository(self.db)
        historico = HistoricoRepository(self.db)
        campos_repo = CamposRepository(self.db)
        pend_repo = PendenciasRepository(self.db)
        self.campos = CampoService(self.db, campos_repo, historico)
        self.torres = TorreService(self.db, TorresRepository(self.db), campos_repo, historico)
        self.anexos = AnexoService(self.paths, pend_repo)
        self.pendencias = PendenciaService(self.db, pend_repo, self.anexos, historico,
                                           self.preferencias)
        self.listas = ListasService(self.db, self.config, historico)
        self.fases = FasesService(self.db, self.config, historico)
        self.tipos_pendencia = TiposPendenciaService(self.db, self.config, historico)
        self.tipos_pendencia.sincronizar()
        self.tipos_torre = TiposTorreService(self.db, campos_repo, historico)
        self.programacao = ProgramacaoService(self.db, historico, self.fases)
        self.agenda = AgendaService(self.db, historico)
        self.equipamentos = EquipamentoService(self.db, self.anexos, historico)
        self.notificacoes = NotificacaoService(self.db_local, self.preferencias, pend_repo)

    @property
    def somente_leitura(self) -> bool:
        return self.db.somente_leitura

    def definir_somente_leitura(self, ativo: bool, motivo: str = "") -> None:
        self.db.somente_leitura = ativo
        self.db.motivo_leitura = motivo

    def excluir_torre(self, torre_id: int) -> None:
        """Exclui a torre com pendências, soluções, anexos (registros e arquivos)."""
        with self.db.transacao():
            self.db.execute(
                """DELETE FROM anexos WHERE
                   (entidade='PENDENCIA' AND entidade_id IN
                        (SELECT id FROM pendencias WHERE torre_id=?))
                   OR (entidade='SOLUCAO' AND entidade_id IN
                        (SELECT s.id FROM solucoes s JOIN pendencias p ON p.id=s.pendencia_id
                         WHERE p.torre_id=?))
                   OR (entidade='TORRE' AND entidade_id=?)""", (torre_id, torre_id, torre_id))
            self.torres.excluir(torre_id)
        self.anexos.apagar_pasta_torre(torre_id)

    def fechar(self) -> None:
        self.db.fechar()
        self.db_local.fechar()
