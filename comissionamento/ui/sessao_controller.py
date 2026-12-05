"""Controlador da sessão multiusuário (Qt): heartbeat, monitor de conexão e publicação."""
from __future__ import annotations

import time

from PySide6.QtCore import QObject, QThread, QTimer, Signal

from .. import __version__
from ..services import conectividade, sincronizacao
from ..services.sessao import (INTERVALO_HEARTBEAT, LIMITE_EXPIRACAO, GerenciadorSessao,
                               ResultadoTrava)
from .dialogs.acesso_dialogs import esperar_sem_travar
from .edicao import EstadoEdicao

INTERVALO_CONEXAO = 10           # segundos entre verificações de internet/pasta
ESPERA_APOS_RECONECTAR = 10      # tempo para o OneDrive baixar mudanças antes de revalidar


class MonitorConexao(QThread):
    """Thread de fundo: verifica internet + pasta a cada INTERVALO_CONEXAO segundos."""
    resultado = Signal(object)

    def __init__(self, pasta: str, exigir_onedrive: bool, parent=None):
        super().__init__(parent)
        self.pasta, self.exigir = pasta, exigir_onedrive
        self._parar = False
        self._agora = False

    def verificar_agora(self):
        self._agora = True

    def parar(self):
        self._parar = True
        self.wait(8000)

    def run(self):
        while not self._parar:
            try:
                r = conectividade.verificar(self.pasta, self.exigir)
            except Exception as e:  # noqa: BLE001
                r = conectividade.ResultadoConexao(False, False, False, str(e))
            self.resultado.emit(r)
            fim = time.monotonic() + INTERVALO_CONEXAO
            while time.monotonic() < fim and not self._parar and not self._agora:
                self.msleep(200)
            self._agora = False


class ControladorSessao(QObject):
    estado_mudou = Signal()
    perdeu_trava = Signal(str)        # mensagem para o usuário
    novos_dados = Signal(dict)        # publicação feita por outro usuário
    conexao_voltou = Signal()
    sinal_mudou = Signal(object)      # ResultadoConexao (barras de sinal de internet)
    pedido_recebido = Signal(object)  # Pedido de outro usuário para assumir a edição

    def __init__(self, paths, usuario: str, exigir_onedrive: bool, parent=None):
        super().__init__(parent)
        self.paths = paths
        self.ger = GerenciadorSessao(paths.raiz, usuario, __version__,
                                     esperar=esperar_sem_travar)
        self.ctx = None
        self.conectado = True
        self.ultimo_resultado = None
        self.motivo_conexao = ""
        self.online = []
        self.dono = None
        self.conflitos = []
        self.ultima_publicacao_vista: str | None = None
        self.ultima_publicacao_minha: float | None = None
        self.ultimo_hash_publicado = ""
        self.erro_publicacao = ""
        self._pendente = False
        self._revalidando = False
        self._desconectado_em: float | None = None

        self.t_heartbeat = QTimer(self)
        self.t_heartbeat.timeout.connect(self.tick)
        self.t_publicar = QTimer(self)
        self.t_publicar.setSingleShot(True)
        self.t_publicar.timeout.connect(self._publicar)
        self._pedidos_vistos: set[str] = set()
        self.t_pedidos = QTimer(self)            # pedidos de edição: verificação rápida
        self.t_pedidos.timeout.connect(self._verificar_pedidos)
        self.monitor = MonitorConexao(str(paths.raiz), exigir_onedrive)
        self.monitor.resultado.connect(self._resultado_conexao)

    # ------------------------------------------------------------------ ciclo
    def iniciar(self):
        pub = self.ger.ler_publicacao()
        self.ultima_publicacao_vista = pub.get("marca") if pub else None
        self.tick()
        self.t_heartbeat.start(INTERVALO_HEARTBEAT * 1000)
        self.t_pedidos.start(2000)
        self.monitor.start()

    def encerrar(self):
        self.t_heartbeat.stop()
        self.t_pedidos.stop()
        try:
            if self.ger.editando and self.conectado:
                self.publicar_agora()
            if self.ger.editando:
                self.ger.liberar()
            self.ger.remover_presenca()
        except Exception:
            pass
        self.monitor.parar()

    @property
    def editando(self) -> bool:
        return self.ger.editando

    def alterar_usuario(self, nome: str):
        self.ger.usuario = nome
        self.tick()

    # ------------------------------------------------------------------ trava
    def tentar_assumir(self) -> ResultadoTrava:
        r = self.ger.tentar_assumir()            # grava, espera 3 s, relê
        self.tick()
        return r

    def liberar(self):
        self.t_publicar.stop()
        self.ger.liberar()
        self._pendente = False
        self.tick()

    def dono_externo(self):
        """Quem está editando (se não for esta sessão)."""
        d = self.dono
        return d if d and d.sessao_id != self.ger.sessao_id else None

    def tick(self):
        """Executado a cada 15 s: heartbeat, presença, quem edita, novas publicações."""
        if not self.conectado or self._revalidando:
            self.estado_mudou.emit()
            return
        try:
            if self.ger.editando:
                r = self.ger.heartbeat()
                if not r.ok:
                    self._perdeu(r.motivo)
                    return
            self.ger.atualizar_presenca()
            self.online = self.ger.online()
            self.dono = self.ger.dono_atual()
            self.conflitos = sincronizacao.copias_de_conflito(self.paths.raiz)
            pub = self.ger.ler_publicacao()
            if pub and pub.get("marca") != self.ultima_publicacao_vista:
                self.ultima_publicacao_vista = pub.get("marca")
                if pub.get("sessao_id") != self.ger.sessao_id:
                    self.novos_dados.emit(pub)
        except OSError as e:
            self._resultado_conexao(conectividade.ResultadoConexao(
                False, True, False, f"Falha ao acessar a pasta compartilhada: {e}"))
            return
        self.estado_mudou.emit()

    def _perdeu(self, motivo: str):
        self.t_publicar.stop()
        self._pendente = False
        try:
            self.ger.liberar()          # apaga só a trava desta sessão (se ainda existir)
        except OSError:
            self.ger.editando = False
        self.perdeu_trava.emit(motivo)
        self.estado_mudou.emit()

    # ------------------------------------------------------------------ conexão
    def _resultado_conexao(self, r):
        self.ultimo_resultado = r
        self.sinal_mudou.emit(r)
        if r.ok == self.conectado and r.ok:
            return
        if not r.ok:
            primeira = self.conectado
            self.conectado = False
            self.motivo_conexao = r.motivo or r.titulo
            if primeira:
                self._desconectado_em = time.time()
                self.t_publicar.stop()          # nada é publicado sem conexão
                motivo = ("Sem conexão: " + r.titulo.lower() + ". A edição volta quando a "
                          "conexão for restabelecida e validada.")
                EstadoEdicao.instancia().definir(False, motivo)
                if self.ctx:                     # segunda barreira: o banco também trava
                    self.ctx.definir_somente_leitura(True, motivo)
            self.estado_mudou.emit()
            return
        # conexão voltou
        self.conectado = True
        self.motivo_conexao = ""
        if self.ger.editando:
            self._revalidando = True
            self.estado_mudou.emit()
            QTimer.singleShot(ESPERA_APOS_RECONECTAR * 1000, self._revalidar_apos_volta)
        else:
            self.tick()
            self.conexao_voltou.emit()

    def _revalidar_apos_volta(self):
        """Após a queda: só continua editando se a própria trava ainda for válida."""
        self._revalidando = False
        try:
            minhas = [i for i in self.ger.travas_existentes() if i.sessao_id == self.ger.sessao_id]
            dono = self.ger.dono_atual()
            idade = max((time.time() - i.heartbeat_ts for i in minhas), default=1e9)
            if not minhas or idade > LIMITE_EXPIRACAO or (dono and dono.sessao_id !=
                                                          self.ger.sessao_id):
                self._perdeu("Durante a queda de conexão a sua trava de edição expirou "
                             "(mais de 2 minutos sem atualização). Os dados foram recarregados "
                             "da pasta compartilhada em modo somente leitura.")
                return
            r = self.ger.tentar_assumir()
            if not r.ok:
                self._perdeu(r.motivo)
                return
        except OSError as e:
            self._resultado_conexao(conectividade.ResultadoConexao(False, True, False, str(e)))
            return
        if self._pendente:
            self._publicar()
        self.tick()
        self.conexao_voltou.emit()

    def verificar_conexao_agora(self):
        self.monitor.verificar_agora()

    # ------------------------------------------------------------------ publicação
    def agendar_publicacao(self):
        if self.ger.editando:
            self._pendente = True
            self.t_publicar.start(1500)        # agrupa alterações seguidas

    def publicar_agora(self, forcar: bool = False):
        """Publica já as alterações pendentes (ou sempre, com forcar=True)."""
        self.t_publicar.stop()
        if forcar:
            self._pendente = True
        self._publicar()

    def _publicar(self):
        if not (self._pendente and self.ger.editando and self.conectado and self.ctx):
            return
        try:
            sincronizacao.publicar(self.ctx.db.conn, self.paths.db)
            self.ultimo_hash_publicado = sincronizacao.hash_arquivo(self.paths.db)
            self.ger.registrar_publicacao(self.ultimo_hash_publicado)
            pub = self.ger.ler_publicacao()
            self.ultima_publicacao_vista = pub.get("marca") if pub else None
            self.ultima_publicacao_minha = time.time()
            self._pendente = False
            self.erro_publicacao = ""
        except Exception as e:  # noqa: BLE001
            self.erro_publicacao = str(e)
            self.t_publicar.start(5000)        # tenta de novo
        self.estado_mudou.emit()

    @property
    def publicacao_pendente(self) -> bool:
        return self._pendente

    # ------------------------------------------------------------------ pedidos de edição
    def _verificar_pedidos(self):
        if not (self.ger.editando and self.conectado) or self._revalidando:
            return
        try:
            for p in self.ger.pedidos_para_mim():
                if p.id not in self._pedidos_vistos:
                    self._pedidos_vistos.add(p.id)
                    self.pedido_recebido.emit(p)
        except OSError:
            pass

    def enviar_pedido(self):
        """Quem está em leitura pede a edição a quem está editando."""
        dono = self.dono_externo()
        if dono is None:
            return None
        return self.ger.enviar_pedido(dono)

    def recusar_pedido(self, p, motivo: str = "") -> None:
        try:
            self.ger.responder(p, False, motivo)
        except OSError:
            pass

    def aceitar_pedido(self, p) -> tuple[bool, str]:
        """Publica, reserva a edição para o solicitante, libera a trava e responde.
        Retorna (ok, mensagem). Se não conseguir publicar, recusa (nada se perde)."""
        if not (self.ger.editando and self.conectado):
            self.recusar_pedido(p, "Quem estava editando perdeu a conexão.")
            return False, "Sem conexão: o pedido foi recusado."
        if not (self.ger.dir_pedidos / f"pedido-{p.id}.json").exists():
            return False, f"{p.de_usuario} cancelou o pedido."
        self.publicar_agora(forcar=True)
        if self._pendente or self.erro_publicacao:
            motivo = f"Não foi possível publicar as alterações ({self.erro_publicacao})."
            self.recusar_pedido(p, motivo)
            return False, motivo
        try:
            sha = sincronizacao.hash_arquivo(self.paths.db)
            self.ger.reservar_para(p, sha)          # ninguém mais assume enquanto isso
            self.t_publicar.stop()
            self.ger.liberar()
            self.ger.responder(p, True, sha256=sha)
        except OSError as e:
            return False, f"Falha ao gravar na pasta compartilhada: {e}"
        self.tick()
        return True, ""

    def banco_sincronizado(self, sha256: str) -> bool:
        """O banco da pasta compartilhada nesta máquina já é o que foi publicado na passagem?"""
        return bool(sha256) and sincronizacao.hash_arquivo(self.paths.db) == sha256
