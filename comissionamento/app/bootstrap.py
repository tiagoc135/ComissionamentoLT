"""Inicialização e orquestração do modo multiusuário (pasta compartilhada no OneDrive).

Fluxo ao abrir:
  1. nome do usuário (obrigatório na 1ª vez neste computador)
  2. pasta de dados (OneDrive)
  3. portão de conexão: internet + pasta acessível (+ OneDrive) — sem isso, não abre
  4. tenta assumir a trava de edição (grava, espera 3 s, relê)
       ok   → modo EDIÇÃO: copia o banco publicado para a cópia local de trabalho
       não  → modo SOMENTE LEITURA: copia o banco publicado para a cópia local de leitura
  5. durante o uso: heartbeat 15 s, monitor de conexão 10 s, publicação após cada alteração
"""
from __future__ import annotations

import json
import sys
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication, QMessageBox

from .. import APP_ID, APP_NAME, __version__
from ..data.database import BancoMaisNovoError, ErroSomenteLeitura
from ..data.repositories import historico as historico_mod
from ..services import conectividade, sincronizacao
from ..services.contexto import Contexto
from .app_config import AppConfig, config_dir
from .paths import DataPaths


class Aplicacao:
    def __init__(self, app: QApplication):
        self.app = app
        self.config = AppConfig.carregar()
        self.ctx: Contexto | None = None
        self.janela = None
        self.ctrl = None
        self.paths: DataPaths | None = None

    # ================================================================== início
    def iniciar(self) -> bool:
        if not self._garantir_usuario():
            return False
        data_dir = self.config.data_dir
        if not data_dir or not Path(data_dir).exists():
            data_dir = self._escolher_diretorio(primeira_vez=not data_dir, atual=data_dir)
            if not data_dir:
                return False
        return self.abrir_pasta(data_dir)

    def _garantir_usuario(self) -> bool:
        if self.config.nome_usuario:
            historico_mod.USUARIO_ATUAL = self.config.nome_usuario
            return True
        from ..ui.dialogs.acesso_dialogs import UsuarioDialog
        dlg = UsuarioDialog(obrigatorio=True)
        if not dlg.exec() or not dlg.nome:
            return False
        self.config = AppConfig.carregar()
        self.config.nome_usuario = dlg.nome
        self.config.salvar()
        historico_mod.USUARIO_ATUAL = dlg.nome
        return True

    def alterar_usuario(self):
        from ..ui.dialogs.acesso_dialogs import UsuarioDialog
        dlg = UsuarioDialog(self.config.nome_usuario, obrigatorio=False, parent=self.janela)
        if dlg.exec() and dlg.nome:
            self.config = AppConfig.carregar()
            self.config.nome_usuario = dlg.nome
            self.config.salvar()
            historico_mod.USUARIO_ATUAL = dlg.nome
            if self.ctrl:
                self.ctrl.alterar_usuario(dlg.nome)
            self._atualizar_titulo()

    def _escolher_diretorio(self, primeira_vez=False, atual=None) -> str | None:
        from ..ui.dialogs.diretorio_dialog import DiretorioDialog
        dlg = DiretorioDialog(atual=atual, primeira_vez=primeira_vez, parent=self.janela)
        return dlg.escolhido if dlg.exec() else None

    def _portao_conexao(self, data_dir: str) -> str | None:
        """Só deixa passar com internet + pasta válida. Retorna a pasta (pode ter mudado)."""
        from ..ui.dialogs.acesso_dialogs import ConexaoBloqueadaDialog, executar_com_espera
        while True:
            r = executar_com_espera("Verificando conexão",
                                    "Verificando a conexão com a internet e o acesso à pasta "
                                    "compartilhada do OneDrive…",
                                    lambda: conectividade.verificar(
                                        data_dir, self.config.exigir_onedrive), self.janela)
            if r.ok:
                return data_dir
            dlg = ConexaoBloqueadaDialog(r, data_dir, self.janela)
            dlg.exec()
            if dlg.escolha == ConexaoBloqueadaDialog.TENTAR:
                continue
            if dlg.escolha == ConexaoBloqueadaDialog.OUTRA_PASTA:
                nova = self._escolher_diretorio(atual=data_dir)
                if nova:
                    data_dir = nova
                continue
            return None

    def abrir_pasta(self, data_dir: str) -> bool:
        from ..ui.sessao_controller import ControladorSessao
        data_dir = self._portao_conexao(data_dir)
        if not data_dir:
            return False
        if self.ctrl:
            self.ctrl.encerrar()
        self.config.definir_data_dir(data_dir)
        self.paths = DataPaths(data_dir)
        self.paths.garantir()
        self.ctrl = ControladorSessao(self.paths, self.config.nome_usuario,
                                      self.config.exigir_onedrive)
        self.ctrl.perdeu_trava.connect(self._perdeu_trava)
        self.ctrl.pedido_recebido.connect(self._pedido_recebido)
        self.ctrl.conexao_voltou.connect(self._atualizar_estado_edicao)
        r = self._tentar_assumir()
        ok = self.abrir_modo(editar=r.ok)
        if ok:
            self.ctrl.iniciar()
            if not r.ok and r.dono:
                self._aviso_leitura(r)
        return ok

    def _tentar_assumir(self):
        dlg_texto = ("Verificando se outro usuário está editando…\n"
                     "(a trava é gravada, conferida novamente após 3 segundos)")
        try:
            # a espera de 3 s acontece dentro do gerenciador (sem travar a interface)
            from PySide6.QtWidgets import QDialog, QLabel, QProgressBar, QVBoxLayout
            espera = QDialog(self.janela)
            espera.setWindowTitle("Trava de edição")
            lay = QVBoxLayout(espera)
            lay.addWidget(QLabel(dlg_texto))
            barra = QProgressBar()
            barra.setRange(0, 0)
            lay.addWidget(barra)
            espera.setMinimumWidth(420)
            espera.show()
            try:
                return self.ctrl.tentar_assumir()
            finally:
                espera.close()
                espera.deleteLater()
        except OSError as e:
            QMessageBox.critical(self.janela, APP_NAME, f"Falha ao acessar a trava de edição:\n{e}")
            from ..services.sessao import ResultadoTrava
            return ResultadoTrava(False, None, str(e))

    def _aviso_leitura(self, r):
        d = r.dono
        QMessageBox.information(
            self.janela, "Modo somente leitura",
            f"{d.usuario} (computador {d.maquina}) está editando no momento.\n\n"
            "O programa foi aberto em MODO SOMENTE LEITURA: você pode consultar torres, "
            "evidências, programação e notificações, mas cadastros, edições, exclusões e anexos "
            "estão bloqueados.\n\nQuando a edição for liberada, use “Assumir edição”.")

    # ================================================================== modos
    def abrir_modo(self, editar: bool) -> bool:
        """(Re)abre o contexto e a janela no modo pedido."""
        from ..ui.main_window import MainWindow
        from ..ui.theme.qss_builder import construir_qss
        from ..ui.edicao import EstadoEdicao
        paths = self.paths
        aba, geometria = 0, None
        if self.janela:
            aba = self.janela.abas.currentIndex()
            geometria = self.janela.saveGeometry()
        try:
            if editar:
                existia = sincronizacao.copiar_banco(paths.db, paths.db_trabalho)
                if not existia and paths.db_trabalho.exists():
                    paths.db_trabalho.unlink()          # pasta nova: começa do zero
                novo = Contexto(str(paths.raiz), banco=paths.db_trabalho,
                                on_escrita=self.ctrl.agendar_publicacao)
                self.ctrl.ctx = novo
                if not existia:
                    self.ctrl.publicar_agora(forcar=True)   # cria o banco na pasta compartilhada
                else:
                    self._backup_compartilhado()
            else:
                existia = sincronizacao.copiar_banco(paths.db, paths.db_leitura)
                if not existia and paths.db_leitura.exists():
                    paths.db_leitura.unlink()
                novo = Contexto(str(paths.raiz), banco=paths.db_leitura, somente_leitura=True,
                                motivo_leitura=self._motivo_leitura())
                self.ctrl.ctx = None
        except BancoMaisNovoError as e:
            if editar:
                self.ctrl.liberar()
            QMessageBox.critical(self.janela, APP_NAME, str(e))
            return False
        except Exception as e:  # noqa: BLE001
            if editar:
                self.ctrl.liberar()
            QMessageBox.critical(self.janela, APP_NAME,
                                 f"Não foi possível abrir os dados da pasta compartilhada:\n\n{e}")
            return False

        self._migrar_preferencias_antigas(novo)
        if self.ctx and self.ctx is not novo:
            antigo = self.ctx
        else:
            antigo = None
        self.ctx = novo
        EstadoEdicao.instancia().definir(editar and self.ctrl.conectado, self._motivo_leitura())
        self._montar_janela(aba, geometria)
        if antigo:
            antigo.fechar()
        return True

    def reconstruir_janela(self):
        """Remonta a janela com o mesmo banco (ex.: depois de mudar cores/logos/sinalização)."""
        self._montar_janela(self.janela.abas.currentIndex() if self.janela else 0,
                            self.janela.saveGeometry() if self.janela else None)

    def _montar_janela(self, aba: int, geometria):
        from ..ui.main_window import MainWindow
        from ..ui.theme.qss_builder import construir_qss
        if self.janela:
            self.janela.reconstruindo = True
            self.janela.close()
            self.janela.deleteLater()
        from ..ui.theme.qss_builder import aplicar_na_aplicacao
        aplicar_na_aplicacao(self.app, self.ctx)
        from ..ui.icones import pixmap
        pixmap.cache_clear()
        self.janela = MainWindow(self.ctx, self.ctrl)
        self.janela.pedir_reconstruir.connect(self.reconstruir_janela)
        self.janela.pedir_troca_diretorio.connect(self.trocar_diretorio)
        self.janela.pedir_assumir.connect(self.assumir_edicao)
        self.janela.pedir_solicitar.connect(self.solicitar_edicao)
        self.janela.pedir_liberar.connect(self.liberar_edicao)
        self.janela.pedir_atualizar.connect(self.atualizar_dados)
        self.janela.pedir_alterar_usuario.connect(self.alterar_usuario)
        self.janela.fechando.connect(self.ao_fechar)
        if geometria is not None:
            self.janela.restoreGeometry(geometria)
        self.janela.abas.setCurrentIndex(aba)
        self.janela.show()
        self._atualizar_titulo()

    def _motivo_leitura(self) -> str:
        dono = self.ctrl.dono_externo() if self.ctrl else None
        if self.ctrl and not self.ctrl.conectado:
            return "Sem conexão com a internet/pasta compartilhada."
        if dono:
            return f"{dono.usuario} ({dono.maquina}) está editando. Modo somente leitura."
        return "Modo somente leitura. Clique em “Assumir edição” para editar."

    def _atualizar_estado_edicao(self):
        from ..ui.edicao import EstadoEdicao
        pode = bool(self.ctrl and self.ctrl.editando and self.ctrl.conectado)
        EstadoEdicao.instancia().definir(pode, "" if pode else self._motivo_leitura())
        if self.ctx:
            self.ctx.definir_somente_leitura(not pode, self._motivo_leitura())

    def _atualizar_titulo(self):
        if self.janela:
            modo = "editando" if self.ctrl and self.ctrl.editando else "somente leitura"
            self.janela.setWindowTitle(f"{APP_NAME} — {self.config.nome_usuario} ({modo})")

    # ------------------------------------------------------------------ pedidos de edição
    def solicitar_edicao(self):
        from ..ui.dialogs.pedido_edicao import SolicitarEdicaoDialog
        if self.ctrl.editando:
            return
        if not self.ctrl.conectado:
            QMessageBox.warning(self.janela, APP_NAME, "Sem conexão: não é possível pedir a "
                                                       "edição agora.")
            return
        self.ctrl.tick()
        dono = self.ctrl.dono_externo()
        if dono is None:
            self.assumir_edicao()             # ninguém editando: assume direto
            return
        try:
            pedido = self.ctrl.enviar_pedido()
        except OSError as e:
            QMessageBox.warning(self.janela, APP_NAME, f"Não foi possível enviar o pedido:\n{e}")
            return
        dlg = SolicitarEdicaoDialog(self.ctrl, pedido, dono_nome=dono.usuario, parent=self.janela)
        if dlg.exec():
            self._assumir_apos_passagem()
        elif dlg.mensagem_final:
            QMessageBox.information(self.janela, "Solicitar edição", dlg.mensagem_final)
        self.ctrl.tick()

    def _assumir_apos_passagem(self):
        r = self._tentar_assumir()
        if r.ok:
            self.abrir_modo(editar=True)
            QMessageBox.information(self.janela, "Edição", "A edição foi passada para você.")
        else:
            QMessageBox.information(self.janela, "Edição indisponível",
                                    r.motivo or "Não foi possível assumir a edição.")

    def _pedido_recebido(self, pedido):
        from ..ui.dialogs.pedido_edicao import PedidoRecebidoDialog
        if getattr(self, "_pedido_aberto", False):
            self.ctrl.recusar_pedido(pedido, "Outro pedido de edição já está em análise.")
            return
        self._pedido_aberto = True
        try:
            dlg = PedidoRecebidoDialog(pedido, self.janela)
            dlg.exec()
            if not dlg.aceito:
                self.ctrl.recusar_pedido(pedido, "Sem resposta em 15 segundos (recusa automática)."
                                         if dlg.automatico else "")
                return
            ok, msg = self.ctrl.aceitar_pedido(pedido)
            if ok:
                self.abrir_modo(editar=False)
                QMessageBox.information(self.janela, "Edição passada",
                                        f"Suas alterações foram publicadas e a edição foi passada "
                                        f"para {pedido.de_usuario}. Você está em somente leitura.")
            else:
                QMessageBox.warning(self.janela, "Edição", msg)
        finally:
            self._pedido_aberto = False

    def assumir_edicao(self):
        if self.ctrl.editando:
            return
        if not self.ctrl.conectado:
            QMessageBox.warning(self.janela, APP_NAME, "Sem conexão: não é possível assumir a "
                                                       "edição agora.")
            return
        reserva = self.ctrl.ger.reserva_valida()
        if reserva and reserva.get("para_sessao") == self.ctrl.ger.sessao_id \
                and not self.ctrl.banco_sincronizado(reserva.get("sha256", "")):
            from ..ui.dialogs.pedido_edicao import SolicitarEdicaoDialog
            dlg = SolicitarEdicaoDialog(self.ctrl, sha_inicial=reserva.get("sha256", ""),
                                        parent=self.janela)
            if not dlg.exec():
                if dlg.mensagem_final:
                    QMessageBox.information(self.janela, "Assumir edição", dlg.mensagem_final)
                return
        r = self._tentar_assumir()
        if r.ok:
            self.abrir_modo(editar=True)
        else:
            QMessageBox.information(self.janela, "Edição indisponível",
                                    r.motivo or "Outro usuário está editando.")
            self.ctrl.tick()

    def liberar_edicao(self):
        if not self.ctrl.editando:
            return
        self.ctrl.publicar_agora()
        if self.ctrl.publicacao_pendente:
            if QMessageBox.question(
                    self.janela, "Liberar edição",
                    f"Não foi possível publicar as últimas alterações:\n{self.ctrl.erro_publicacao}"
                    "\n\nLiberar mesmo assim? (as alterações não publicadas serão perdidas)") \
                    != QMessageBox.Yes:
                return
        self.ctrl.liberar()
        self.abrir_modo(editar=False)

    def atualizar_dados(self):
        if self.ctrl.editando:
            self.janela.recarregar()          # quem edita já tem a versão mais recente
            return
        if self.janela.barra_sessao:
            self.janela.barra_sessao.limpar_aviso_novos()
        self.ctrl.tick()
        self.abrir_modo(editar=False)

    def _perdeu_trava(self, motivo: str):
        QMessageBox.warning(self.janela, "Edição encerrada", motivo +
                            "\n\nO programa voltou para o modo somente leitura.")
        self.abrir_modo(editar=False)

    def _backup_compartilhado(self):
        try:
            pasta = self.paths.backups
            destino = pasta / f"comissionamento_{datetime.now():%Y-%m-%d_%H%M%S}_auto.db"
            sincronizacao.copiar_banco(self.paths.db, destino)
            for antigo in sorted(pasta.glob("comissionamento_*_auto.db"))[:-10]:
                antigo.unlink(missing_ok=True)
        except Exception:
            pass

    def _migrar_preferencias_antigas(self, ctx):
        """v0.2.0 guardava notificações/e-mail no banco; agora são locais por usuário."""
        cfg = AppConfig.carregar()
        if cfg.notificacoes_cfg is not None:
            return
        try:
            n = ctx.db.query_one("SELECT valor_json FROM configuracoes WHERE chave='notificacoes'")
            e = ctx.db.query_one("SELECT valor_json FROM configuracoes WHERE chave='email'")
            cfg.notificacoes_cfg = json.loads(n[0]) if n else {}
            if e:
                cfg.email_cfg = json.loads(e[0])
            cfg.salvar()
        except Exception:
            pass

    def trocar_diretorio(self):
        novo = self._escolher_diretorio(atual=str(self.paths.raiz) if self.paths else None)
        if novo and (not self.paths or Path(novo).resolve() != self.paths.raiz.resolve()):
            if self.ctrl and self.ctrl.editando:
                self.ctrl.publicar_agora()
            self.abrir_pasta(novo)

    def ao_fechar(self):
        if self.ctrl:
            self.ctrl.encerrar()
            self.ctrl = None


# ====================================================================== utilitários
def _registrar_erros():
    log = config_dir() / "erros.log"

    def handler(tipo, valor, tb):
        if isinstance(valor, ErroSomenteLeitura):       # segunda barreira contra gravação
            if QApplication.instance():
                QMessageBox.warning(None, "Somente leitura", str(valor))
            return
        texto = "".join(traceback.format_exception(tipo, valor, tb))
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("a", encoding="utf-8") as f:
                f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {texto}\n")
        except OSError:
            pass
        sys.__excepthook__(tipo, valor, tb)
        if QApplication.instance():
            QMessageBox.critical(None, APP_NAME,
                                 f"Ocorreu um erro inesperado:\n\n{valor}\n\n"
                                 f"Detalhes registrados em:\n{log}")
    sys.excepthook = handler


def _autoteste(app: QApplication) -> int:
    import tempfile
    from ..ui.main_window import MainWindow
    from ..ui.theme.qss_builder import construir_qss
    with tempfile.TemporaryDirectory() as tmp:
        ctx = Contexto(tmp)
        ctx.torres.criar_em_lote("T-", 1, 50, 3)
        from ..ui.theme.qss_builder import aplicar_na_aplicacao
        aplicar_na_aplicacao(app, ctx)
        janela = MainWindow(ctx)
        janela.show()
        app.processEvents()
        for i in range(janela.abas.count()):
            janela.abas.setCurrentIndex(i)
            app.processEvents()
        ok = janela.pg_torres.grade.modelo.rowCount() == 50
        # sessão: trava + publicação numa pasta temporária
        from ..services.sessao import GerenciadorSessao
        g = GerenciadorSessao(tmp, "autoteste", esperar=lambda s: None)
        ok = ok and g.tentar_assumir().ok
        sincronizacao.publicar(ctx.db.conn, Path(tmp) / "publicado.db")
        ok = ok and sincronizacao.copiar_banco(Path(tmp) / "publicado.db", Path(tmp) / "c.db")
        g.liberar()
        # relatórios: confirma que ReportLab / openpyxl / Pillow foram empacotados
        from ..data.repositories.pendencias import Pendencia
        from ..services.exportacao_excel import ExportadorExcel
        from ..services.relatorio_pdf import GeradorRelatorio
        from PIL import Image as _Img
        foto = Path(tmp) / "foto.jpg"
        _Img.new("RGB", (300, 200), "#8D6E63").save(foto)
        tid = ctx.torres.listar_resumo()[0].id
        ctx.pendencias.salvar(Pendencia(None, tid, titulo="Teste", classificacao="IMPEDITIVA",
                                        data_identificacao="2026-01-01",
                                        identificado_por="autoteste"), [str(foto)])
        pdf = GeradorRelatorio(ctx).gerar_torre(tid)
        xlsx = ExportadorExcel(ctx).exportar()
        ok = ok and pdf.stat().st_size > 2000 and xlsx.stat().st_size > 2000
        from ..services.agenda_service import Evento
        from ..services.equipamento_service import Equipamento
        from ..services.relatorio_pdf import RelatorioProgramacao
        ctx.agenda.salvar(Evento(None, "Marco de teste", "2026-01-10"))
        ctx.equipamentos.salvar(Equipamento(None, "Megômetro", "EQ-1", ctx.fases.ids()[:1]),
                                [str(foto)])
        fases = ctx.fases.ids()
        xp = ExportadorExcel(ctx).exportar_programacao("2026-01-01", "2026-12-31", fases)
        pp = RelatorioProgramacao(ctx).gerar_periodo("2026-01-01", "2026-12-31", fases)
        lote = ExportadorExcel(ctx).exportar(torre_ids=[tid])
        ok = ok and xp.exists() and pp.exists() and lote.exists()
        # v0.6: importação, auditoria, diário/semanário/mês, tipos de pendência
        from ..services import resumo_periodico as rp
        from ..services.auditoria_service import AuditoriaService
        from ..services.importacao_torres import ImportadorTorres
        from ..services.relatorio_pdf import RelatorioResumoPeriodo
        ctx.tipos_pendencia.adicionar("Segurança", "IMPEDITIVA", "#6A1B9A", "losango")
        imp = ImportadorTorres(ctx)
        modelo = imp.gerar_modelo(ctx.paths.exportacoes / "modelo.xlsx")
        analise = imp.analisar(modelo)
        achados = AuditoriaService(ctx).executar()
        pr = RelatorioResumoPeriodo(ctx).gerar_resumo(rp.gerar(ctx, "SEMANA"))
        ok = ok and modelo.exists() and analise.aba == "Torres" and bool(achados) and pr.exists()
        janela.recarregar()
        app.processEvents()
        janela.reconstruindo = True
        janela.close()
        ctx.fechar()
    print("AUTOTESTE OK" if ok else "AUTOTESTE FALHOU")
    return 0 if ok else 1


def main() -> int:
    _registrar_erros()
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"{APP_ID}.{__version__}")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_ID)
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    QLocale.setDefault(QLocale(QLocale.Portuguese, QLocale.Brazil))
    tradutor = QTranslator(app)
    if tradutor.load(QLocale(QLocale.Portuguese, QLocale.Brazil), "qtbase", "_",
                     QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(tradutor)

    from ..data.defaults import PALETA_PADRAO, PALETAS
    from ..ui.theme.qss_builder import construir_qss
    app.setStyleSheet(construir_qss(PALETAS[PALETA_PADRAO]))   # tema já nas primeiras janelas

    if "--autoteste" in sys.argv:          # usado no build para validar o .exe
        return _autoteste(app)
    if "--agente" in sys.argv:             # notificações na bandeja (programa fechado)
        from .agente import executar_agente
        return executar_agente(app)

    aplicacao = Aplicacao(app)
    if not aplicacao.iniciar():
        return 0
    if "--notificacoes" in sys.argv and aplicacao.janela:
        aplicacao.janela.abrir_notificacoes()
    app.aboutToQuit.connect(aplicacao.ao_fechar)
    return app.exec()
