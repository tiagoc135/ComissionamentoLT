"""Teste de ponta a ponta (programa completo em modo teste): aparência, publicação e relatórios.

Uso: xvfb-run python tests/e2e_aparencia.py <pasta_saida>
"""
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

base = Path(tempfile.mkdtemp())
os.environ.update(COMISSIONAMENTO_MODO_TESTE="1",
                  COMISSIONAMENTO_CONFIG_DIR=str(base / "appdata"),
                  COMISSIONAMENTO_LOCAL_DIR=str(base / "local"))
compart = base / "OneDrive" / "Comissionamento LT"
compart.mkdir(parents=True)
(base / "appdata").mkdir()
(base / "appdata" / "app_config.json").write_text(json.dumps(
    {"data_dir": str(compart), "nome_usuario": "Teste E2E"}))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from comissionamento.app.bootstrap import Aplicacao  # noqa: E402

saida = Path(sys.argv[1] if len(sys.argv) > 1 else "e2e")
saida.mkdir(parents=True, exist_ok=True)
app = QApplication(sys.argv)
app.setStyle("Fusion")


def fechar_modais():          # responde "OK"/"Fechar" às caixas de mensagem automaticamente
    w = QApplication.activeModalWidget()
    if w is not None and w.windowTitle() not in ("Trava de edição", "Verificando conexão",
                                                 "Pedido de edição", "Solicitar edição"):
        w.close()


t = QTimer()
t.timeout.connect(fechar_modais)
t.start(400)


def esperar(ms):
    from PySide6.QtCore import QEventLoop
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


ap = Aplicacao(app)
assert ap.iniciar(), "não abriu"
assert ap.ctrl.editando, "deveria estar editando"
ctx = ap.ctx
ctx.torres.criar_em_lote("T-", 1, 40, 3)
ap.janela.recarregar()
esperar(2500)                                   # publicação (debounce 1,5 s)
publ = sqlite3.connect(compart / "comissionamento.db")
assert publ.execute("SELECT COUNT(*) FROM torres").fetchone()[0] == 40
print("publicado: 40 torres")

w = ap.janela
pg = w.pg_config
w.abas.setCurrentWidget(pg)
pg.pal_ui.combo.setCurrentText("Verde energia")
pg.sin_cor["IMPEDITIVA"].definir("#6A1B9A")
pg.sin_ico["IMPEDITIVA"].setCurrentIndex(pg.sin_ico["IMPEDITIVA"].findData("estrela"))
pg.e_codigo.setText("RT-E2E-001")
janela_antiga = ap.janela
pg._salvar()
esperar(800)
assert ap.janela is not janela_antiga, "janela não foi remontada"
assert "#1B5E20" in app.styleSheet(), "tema verde não aplicado"
ap.janela.abas.setCurrentIndex(0)
esperar(300)
ap.janela.grab().save(str(saida / "e2e_tema_verde.png"))
esperar(2500)
cfg = dict(sqlite3.connect(compart / "comissionamento.db").execute(
    "SELECT chave, valor_json FROM configuracoes").fetchall())
assert json.loads(cfg["tema.interface"])["paleta"] == "Verde energia"
assert json.loads(cfg["sinalizacao"])["IMPEDITIVA"] == {"cor": "#6A1B9A", "icone": "estrela"}
print("aparência salva e publicada")

# v0.5: indicador de sinal e acessibilidade (local)
esperar(500)
assert ap.janela.sinal.isVisibleTo(ap.janela) and ap.janela.sinal.barras >= 0, "sinal sem leitura"
print("sinal:", ap.janela.sinal.toolTip())
janela_antiga = ap.janela
ap.janela._escala(+0.2)
esperar(600)
assert ap.janela is not janela_antiga, "acessibilidade não remontou a janela"
assert "font-size: 12.0pt" in app.styleSheet(), "fonte não aumentou"
cfgapp = json.loads((base / "appdata" / "app_config.json").read_text(encoding="utf-8"))
assert cfgapp["interface"]["acessibilidade"]["escala"] == 1.2
ap.janela._escala(None)
esperar(600)
print("acessibilidade OK")

# v0.6: pedido de edição entre dois usuários (o outro usuário é simulado na mesma pasta)
import time  # noqa: E402
from comissionamento.services import sincronizacao as sync  # noqa: E402
from comissionamento.services.sessao import GerenciadorSessao  # noqa: E402
beto = GerenciadorSessao(compart, "Beto", maquina="PC-BETO")


def aceitar_pedido_na_tela():
    from comissionamento.ui.dialogs.pedido_edicao import PedidoRecebidoDialog
    for w in QApplication.topLevelWidgets():
        if isinstance(w, PedidoRecebidoDialog) and w.isVisible():
            w._aceitar()
            return True
    QTimer.singleShot(300, aceitar_pedido_na_tela)


assert ap.ctrl.editando
pedido = beto.enviar_pedido(beto.dono_atual())
QTimer.singleShot(300, aceitar_pedido_na_tela)
esperar(7000)
resp = beto.ler_resposta(pedido.id)
assert resp and resp["aceito"], resp
assert not ap.ctrl.editando, "quem aceitou deveria estar em somente leitura"
assert beto.reserva_valida()["para_sessao"] == beto.sessao_id
assert resp["sha256"] == sync.hash_arquivo(compart / "comissionamento.db")
assert beto.tentar_assumir().ok
print("pedido aceito: edição passada para Beto")

# agora o programa pede de volta; Beto aceita (simulado)
def beto_responde():
    ps = beto.pedidos_para_mim()
    if not ps:
        QTimer.singleShot(300, beto_responde)
        return
    sha = sync.hash_arquivo(compart / "comissionamento.db")
    beto.reservar_para(ps[0], sha)
    beto.liberar()
    beto.responder(ps[0], True, sha256=sha)


QTimer.singleShot(500, beto_responde)
t0 = time.monotonic()
ap.solicitar_edicao()
esperar(1500)
assert ap.ctrl.editando, "a edição deveria ter voltado para o programa"
print(f"pedido de volta aceito e edição assumida em {time.monotonic() - t0:.0f} s")
# recusa automática: Beto pede e ninguém responde em 15 s
beto2 = GerenciadorSessao(compart, "Beto", maquina="PC-BETO")
pedido = beto2.enviar_pedido(beto2.dono_atual())
esperar(20000)
resp = beto2.ler_resposta(pedido.id)
assert resp and not resp["aceito"] and "15" in resp["motivo"], resp
assert ap.ctrl.editando
print("pedido sem resposta recusado automaticamente")

from comissionamento.ui.relatorios_ui import exportar_excel, gerar_pdf_torre  # noqa: E402
gerar_pdf_torre(ap.janela, ap.ctx, ap.ctx.torres.listar_resumo()[0].id)
exportar_excel(ap.janela, ap.ctx)
pdfs = list((compart / "relatorios").glob("*.pdf"))
xlsx = list((compart / "exportacoes").glob("*.xlsx"))
assert pdfs and xlsx, "relatórios não gerados"
import pypdf  # noqa: E402
assert "RT-E2E-001" in pypdf.PdfReader(str(pdfs[0])).pages[0].extract_text()
print("PDF e Excel gerados:", pdfs[0].name, xlsx[0].name)

ap.janela.close()
esperar(300)
assert not (compart / ".sessao" / "edicao.json").exists(), "trava não liberada ao fechar"
print("trava liberada ao fechar")
print("E2E OK")
