"""Agente de notificações: roda na bandeja do Windows (mesmo com o programa fechado).

Iniciado com o Windows (chave Run) ou pelo próprio programa. Verifica os prazos
periodicamente, mostra a notificação do Windows e envia o e-mail.
"""
from __future__ import annotations

import sys

from PySide6.QtCore import QLockFile, QProcess, QTimer
from PySide6.QtGui import QAction, QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .. import APP_NAME
from .app_config import AppConfig, config_dir
from .autostart import comando_agente

ARQ_TRAVA = "agente.lock"


def agente_em_execucao() -> bool:
    config_dir().mkdir(parents=True, exist_ok=True)
    trava = QLockFile(str(config_dir() / ARQ_TRAVA))
    if trava.tryLock(50):
        trava.unlock()
        return False
    return True


def iniciar_agente_em_segundo_plano() -> bool:
    if agente_em_execucao():
        return True
    cmd = comando_agente()
    return QProcess.startDetached(cmd[0], cmd[1:])[0]


def _icone() -> QIcon:
    from ..ui.icones import pixmap
    from pathlib import Path
    png = Path(__file__).resolve().parents[1] / "resources" / "icone.png"
    px = QPixmap(str(png)) if png.exists() else pixmap("torre", "#1F4E79", 32)
    return QIcon(px)


def _abrir_programa(*args: str) -> None:
    cmd = comando_agente()[:-1]          # mesmo executável, sem "--agente"
    QProcess.startDetached(cmd[0], cmd[1:] + list(args))


class Agente:
    def __init__(self, app: QApplication):
        self.app = app
        self.tray = QSystemTrayIcon(_icone(), app)
        self.tray.setToolTip(f"{APP_NAME} — notificações de prazos")
        menu = QMenu()
        for texto, slot in (("Abrir o programa", lambda: _abrir_programa()),
                            ("Abrir central de notificações",
                             lambda: _abrir_programa("--notificacoes")),
                            ("Verificar prazos agora", self.verificar)):
            a = QAction(texto, menu)
            a.triggered.connect(slot)
            menu.addAction(a)
        menu.addSeparator()
        sair = QAction("Encerrar notificações", menu)
        sair.triggered.connect(app.quit)
        menu.addAction(sair)
        self.menu = menu
        self.tray.setContextMenu(menu)
        self.tray.messageClicked.connect(lambda: _abrir_programa("--notificacoes"))
        self.tray.activated.connect(self._ativado)
        self.tray.show()

        self.timer = QTimer()
        self.timer.timeout.connect(self.verificar)
        QTimer.singleShot(20_000, self.verificar)   # primeira verificação logo após o login

    def _ativado(self, motivo):
        if motivo in (QSystemTrayIcon.DoubleClick, QSystemTrayIcon.Trigger):
            _abrir_programa("--notificacoes")

    def mostrar(self, titulo: str, corpo: str):
        self.tray.showMessage(titulo, corpo, QSystemTrayIcon.Warning, 15_000)

    def verificar(self):
        from ..services import sincronizacao
        from ..services.contexto import Contexto
        from ..services.verificacao import executar_verificacao
        from .paths import DataPaths
        cfg = AppConfig.carregar()
        intervalo = max(5, int(cfg.notificacoes.get("intervalo_minutos", 60)))
        try:
            paths = DataPaths(cfg.data_dir) if cfg.data_dir else None
            # lê uma cópia do banco publicado (nunca abre o arquivo do OneDrive diretamente)
            if paths and sincronizacao.copiar_banco(paths.db, paths.db_agente):
                ctx = Contexto(cfg.data_dir, banco=paths.db_agente, somente_leitura=True)
                try:
                    novas, erro = executar_verificacao(ctx, None, self.mostrar)
                    n = ctx.notificacoes.contar_nao_lidas()
                    self.tray.setToolTip(f"{APP_NAME}\n{n} notificação(ões) não lida(s)")
                    if erro:
                        self.tray.showMessage("Falha ao enviar e-mail de notificação", erro[:200],
                                              QSystemTrayIcon.Critical, 10_000)
                finally:
                    ctx.fechar()
        except Exception as e:  # noqa: BLE001 — o agente nunca deve cair
            self.tray.setToolTip(f"{APP_NAME}\nErro na verificação: {e}")
        self.timer.start(intervalo * 60_000)


def executar_agente(app: QApplication) -> int:
    config_dir().mkdir(parents=True, exist_ok=True)
    trava = QLockFile(str(config_dir() / ARQ_TRAVA))
    trava.setStaleLockTime(0)
    if not trava.tryLock(100):
        return 0                       # já existe um agente rodando
    app.setQuitOnLastWindowClosed(False)
    if not QSystemTrayIcon.isSystemTrayAvailable():
        return 1
    agente = Agente(app)  # noqa: F841 — mantém referência viva
    codigo = app.exec()
    trava.unlock()
    return codigo


if __name__ == "__main__":
    sys.exit(executar_agente(QApplication(sys.argv)))
