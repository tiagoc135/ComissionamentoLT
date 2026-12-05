"""Ponta a ponta do modo USO INDIVIDUAL e do projeto de exemplo (sem OneDrive e sem internet).

Uso: xvfb-run python tests/e2e_individual.py <pasta_saida>
"""
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

base = Path(tempfile.mkdtemp())
os.environ.update(COMISSIONAMENTO_CONFIG_DIR=str(base / "appdata"),
                  COMISSIONAMENTO_LOCAL_DIR=str(base / "local"))
os.environ.pop("COMISSIONAMENTO_MODO_TESTE", None)
pasta = base / "Documentos" / "Comissionamento LT"
(base / "appdata").mkdir()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from comissionamento.app.app_config import AppConfig  # noqa: E402
from comissionamento.services import conectividade  # noqa: E402

cfg = AppConfig(nome_usuario="Usuário Individual")
cfg.definir_modo(str(pasta), "INDIVIDUAL")
cfg.data_dir = str(pasta)
pasta.mkdir(parents=True)
cfg.salvar()


def proibido(*a, **k):
    raise AssertionError("o modo individual não pode verificar internet/OneDrive")


conectividade.verificar = proibido

from comissionamento.app.bootstrap import Aplicacao  # noqa: E402
from comissionamento.ui.dialogs.diretorio_dialog import DiretorioDialog  # noqa: E402

saida = Path(sys.argv[1] if len(sys.argv) > 1 else "e2e_ind")
saida.mkdir(parents=True, exist_ok=True)
app = QApplication(sys.argv)
app.setStyle("Fusion")


def fechar_modais():
    w = QApplication.activeModalWidget()
    if w is not None:
        w.close()


t = QTimer()
t.timeout.connect(fechar_modais)
t.start(400)


def esperar(ms):
    from PySide6.QtCore import QEventLoop
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


# 1. abre direto, sem trava e sem internet
ap = Aplicacao(app)
assert ap.iniciar(), "não abriu"
assert ap.ctrl is None and not ap.ctx.db.somente_leitura
assert "uso individual" in ap.janela.windowTitle()
menus = [a.text() for a in ap.janela.menuBar().actions() if a.isVisible()]
assert "&Edição" not in menus, menus
assert ap.janela.barra_sessao is None
ap.ctx.torres.criar_em_lote("T-", 1, 12, 3)
ap.janela.recarregar()
n = sqlite3.connect(pasta / "comissionamento.db").execute("SELECT COUNT(*) FROM torres").fetchone()[0]
assert n == 12, n
print("uso individual: abriu e gravou direto na pasta")

# 2. projeto de exemplo
pasta_ex = base / "Documentos" / "Comissionamento LT - Exemplo"
assert ap._abrir_individual(str(pasta_ex), exemplo=True)
esperar(800)
assert len(ap.ctx.torres.listar_resumo()) == 120 and (pasta_ex / "exemplo.txt").exists()
assert ap.ctx.config.obter("projeto")["nome_lt"].startswith("LT 500 kV Exemplo")
cfg = AppConfig.carregar()
assert cfg.data_dir == str(pasta_ex) and cfg.modo(str(pasta_ex)) == "INDIVIDUAL"
ap.janela.resize(1600, 900)
esperar(600)
ap.janela.grab().save(str(saida / "exemplo_principal.png"))
print("projeto de exemplo criado e aberto")

# 3. volta para o projeto anterior
assert ap.abrir_pasta(str(pasta), "INDIVIDUAL")
assert len(ap.ctx.torres.listar_resumo()) == 12

# 4. tela de boas-vindas (escolha de modo)
dlg = DiretorioDialog(primeira_vez=True)
dlg.show()
esperar(300)
dlg.grab().save(str(saida / "boas_vindas.png"))
dlg.r_ex.setChecked(True)
assert dlg.caminho.text().endswith("Comissionamento LT - Exemplo")
dlg.caminho.setText(str(base / "outro_exemplo"))
dlg._confirmar()
assert dlg.escolhido and dlg.exemplo and dlg.modo == "INDIVIDUAL"
# pasta de equipe nunca abre como individual
equipe = base / "OneDrive" / "Equipe"
(equipe / ".sessao").mkdir(parents=True)
dlg = DiretorioDialog()
dlg.r_ind.setChecked(True)
dlg.caminho.setText(str(equipe))
dlg._confirmar()
assert dlg.modo == "EQUIPE", dlg.modo
cfg = AppConfig.carregar()
cfg.definir_modo(str(equipe), "INDIVIDUAL")      # mesmo que o registro diga individual…
cfg.salvar()
os.environ["COMISSIONAMENTO_MODO_TESTE"] = "1"
conectividade.verificar = lambda *a, **k: conectividade.ResultadoConexao(True, True, True)
assert ap.abrir_pasta(str(equipe), "INDIVIDUAL")
assert ap.ctrl is not None, "…a pasta de equipe deve abrir no modo equipe"
ap.ao_fechar()
ap.janela.close()
esperar(500)
print("E2E INDIVIDUAL OK")
sys.stdout.flush()
os._exit(0)
