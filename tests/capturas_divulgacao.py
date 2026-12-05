"""Capturas de tela para divulgação (README, LinkedIn) a partir do projeto de exemplo.

Uso (servidor sem tela):
  QT_SCALE_FACTOR=1.25 xvfb-run -s "-screen 0 2000x1125x24" python tests/capturas_divulgacao.py saida
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

base = Path(tempfile.mkdtemp())
os.environ.update(COMISSIONAMENTO_CONFIG_DIR=str(base / "appdata"),
                  COMISSIONAMENTO_LOCAL_DIR=str(base / "local"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from comissionamento.app.app_config import PreferenciasMemoria  # noqa: E402
from comissionamento.services import exemplo  # noqa: E402
from comissionamento.services.contexto import Contexto  # noqa: E402
from comissionamento.ui.main_window import MainWindow  # noqa: E402
from comissionamento.ui.theme.qss_builder import aplicar_na_aplicacao  # noqa: E402

saida = Path(sys.argv[1] if len(sys.argv) > 1 else "capturas")
saida.mkdir(parents=True, exist_ok=True)
app = QApplication(sys.argv)
app.setStyle("Fusion")


def esperar(ms=500):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def tela(nome, dialogo=None):
    """Captura a janela; com `dialogo`, compõe o diálogo sobre a janela escurecida, com sombra
    (o servidor sem tela não desenha bordas de janela)."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QPainter, QPainterPath
    w.statusBar().clearMessage()
    esperar(700)
    fundo = w.grab().toImage()
    if dialogo is not None:
        dpr = fundo.devicePixelRatio()
        img = dialogo.grab().toImage()
        p = QPainter(fundo)
        p.setRenderHint(QPainter.Antialiasing)
        lw, lh = fundo.width() / dpr, fundo.height() / dpr
        p.fillRect(QRectF(0, 0, lw, lh), QColor(15, 23, 42, 110))
        dw, dh = img.width() / dpr, img.height() / dpr
        x, y = (lw - dw) / 2, (lh - dh) / 2
        for k in range(14, 0, -2):                      # sombra suave
            sombra = QPainterPath()
            sombra.addRoundedRect(QRectF(x - k, y - k + 6, dw + 2 * k, dh + 2 * k), 12 + k, 12 + k)
            p.fillPath(sombra, QColor(0, 0, 0, 10))
        recorte = QPainterPath()
        recorte.addRoundedRect(QRectF(x, y, dw, dh), 10, 10)
        p.setClipPath(recorte)
        p.drawImage(QRectF(x, y, dw, dh), img)
        p.end()
    fundo.save(str(saida / f"{nome}.png"))
    print("capturado:", nome)


ctx = Contexto(str(base / "Comissionamento LT - Exemplo"), preferencias=PreferenciasMemoria())
exemplo.criar(ctx, base / "fotos")
ctx.preferencias.definir_interface(tutorial_visto=True)
aplicar_na_aplicacao(app, ctx)
geo = app.primaryScreen().geometry()

# 00 — boas-vindas (sobre a janela principal, como na primeira execução)
w = MainWindow(ctx)
w.setGeometry(geo)
w.show()
from comissionamento.ui.dialogs.diretorio_dialog import DiretorioDialog  # noqa: E402
dlg = DiretorioDialog(primeira_vez=True, parent=w)
dlg.show()
dlg.move(geo.center() - dlg.rect().center())
tela("00_boas_vindas", dlg)
dlg.close()

tela("01_tela_principal")
w.pg_torres.c_agrupar.setChecked(True)
tela("02_torres_por_trecho")
w.pg_torres.c_agrupar.setChecked(False)

from comissionamento.ui.dialogs.torre_resumo_dialog import TorreResumoDialog  # noqa: E402
t1 = ctx.torres.listar_resumo()[0].id
r = TorreResumoDialog(ctx, t1, w)
r.show()
r.resize(int(geo.width() * 0.72), int(geo.height() * 0.9))
r.move(geo.center() - r.rect().center())
tela("03_resumo_da_torre", r)
r._scroll.verticalScrollBar().setValue(r._scroll.verticalScrollBar().maximum() // 2)
tela("04_pendencias_com_evidencias", r)
r.close()

from comissionamento.ui.dialogs.pendencia_form_dialog import PendenciaFormDialog  # noqa: E402
pid = ctx.pendencias.listar_por_torre(t1)[0].id
f = PendenciaFormDialog(ctx, t1, pid, w)
f.show()
f.move(geo.center() - f.rect().center())
tela("05_cadastro_de_pendencia", f)
f.close()

w.abas.setCurrentWidget(w.pg_dash)
tela("06_dashboard")
w.abas.setCurrentWidget(w.pg_prog)
tela("07_programacao")
w.abas.setCurrentWidget(w.pg_pend)
tela("08_lista_de_pendencias")
w.abas.setCurrentWidget(w.pg_agenda)
tela("09_agenda")
w.abas.setCurrentWidget(w.pg_torres)

from comissionamento.ui.dialogs.auditoria_dialog import AuditoriaDialog  # noqa: E402
a = AuditoriaDialog(ctx, w)
a.show()
a.move(geo.center() - a.rect().center())
tela("10_auditoria", a)
a.close()

from comissionamento.ui.dialogs.resumo_periodo_dialog import ResumoPeriodoDialog  # noqa: E402
d = ResumoPeriodoDialog(ctx, "SEMANA", w)
d.show()
d.move(geo.center() - d.rect().center())
tela("11_semanario", d)
d.close()

from comissionamento.ui.dialogs.whatsapp_dialog import WhatsAppDialog  # noqa: E402
from comissionamento.services.compartilhar import texto_torre  # noqa: E402
z = WhatsAppDialog("Compartilhar T-001 no WhatsApp", lambda b: texto_torre(ctx, t1, b),
                   "Incluir pendências sanadas", w)
z.show()
z.move(geo.center() - z.rect().center())
tela("12_compartilhar_whatsapp", z)
z.close()

# 13 — relatório PDF da torre (página 1 e 2 renderizadas)
from comissionamento.services.relatorio_pdf import GeradorRelatorio  # noqa: E402
pdf = GeradorRelatorio(ctx).gerar([t1], base / "relatorio_T-001.pdf")
subprocess.run(["pdftoppm", "-png", "-r", "110", "-f", "1", "-l", "2", str(pdf),
                str(saida / "13_relatorio_pdf")], check=False)
print("capturado: 13_relatorio_pdf")
w.close()
esperar(300)
sys.stdout.flush()
os._exit(0)
