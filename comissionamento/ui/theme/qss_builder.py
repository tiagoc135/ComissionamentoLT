"""Gera a folha de estilo (QSS) a partir dos tokens de cor do tema."""
from PySide6.QtGui import QColor


def _mix(c1: str, c2: str, t: float) -> str:
    a, b = QColor(c1), QColor(c2)
    return QColor(round(a.red() + (b.red() - a.red()) * t),
                  round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t)).name()


def texto_sobre(cor: str) -> str:
    """Branco ou quase-preto, o que tiver mais contraste com a cor dada."""
    c = QColor(cor)
    lum = 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()
    return "#1E2329" if lum > 0.55 else "#FFFFFF"


def construir_qss(t: dict) -> str:
    p, s, f, sup = t["primaria"], t["secundaria"], t["fundo"], t["superficie"]
    tx, tx2, b = t["texto"], t["texto_secundario"], t["borda"]
    sobre_p = texto_sobre(p)
    hover_p = _mix(p, "#000000", 0.12)
    sel = _mix(sup, s, 0.18)
    return f"""
* {{ font-family: "Segoe UI", "Inter", "Roboto", sans-serif; font-size: 10pt; color: {tx}; }}
QMainWindow, QDialog, QWidget#Pagina {{ background: {f}; }}
QWidget#Cabecalho {{ background: {p}; }}
QWidget#Cabecalho QLabel {{ color: {sobre_p}; }}
QLabel#TituloApp {{ font-size: 14pt; font-weight: 600; }}
QLabel#SubtituloApp {{ font-size: 9pt; }}
QLabel#Titulo {{ font-size: 13pt; font-weight: 600; }}
QLabel#Secundario, QLabel[secundario="true"] {{ color: {tx2}; }}
QLabel#Vazio {{ color: {tx2}; font-size: 11pt; padding: 40px; }}

QMenuBar {{ background: {sup}; border-bottom: 1px solid {b}; }}
QMenuBar::item:selected {{ background: {sel}; }}
QMenu {{ background: {sup}; border: 1px solid {b}; }}
QMenu::item {{ padding: 6px 24px 6px 12px; }}
QMenu::item:selected {{ background: {sel}; }}

QTabWidget::pane {{ border: none; background: {f}; }}
QTabBar::tab {{ background: transparent; padding: 9px 18px; margin-right: 2px;
               border-bottom: 3px solid transparent; color: {tx2}; font-weight: 500; }}
QTabBar::tab:selected {{ color: {p}; border-bottom-color: {p}; }}
QTabBar::tab:hover {{ color: {tx}; }}

QPushButton {{ background: {sup}; border: 1px solid {b}; border-radius: 6px;
              padding: 6px 14px; }}
QPushButton:hover {{ border-color: {s}; }}
QPushButton:disabled {{ color: {tx2}; background: {f}; }}
QPushButton[primario="true"] {{ background: {p}; color: {sobre_p}; border-color: {p};
                                font-weight: 600; }}
QPushButton[primario="true"]:hover {{ background: {hover_p}; }}
QPushButton[primario="true"]:disabled {{ background: {_mix(p, f, 0.65)}; border-color: {_mix(p, f, 0.65)};
                                         color: {_mix(sobre_p, f, 0.15)}; }}
QPushButton:disabled {{ color: {_mix(tx2, f, 0.35)}; background: {f}; border-color: {_mix(b, f, 0.3)}; }}
QToolButton {{ background: {sup}; color: {tx}; border: 1px solid {b}; border-radius: 6px;
              padding: 4px 8px; }}
QToolButton:hover {{ border-color: {s}; }}
QPushButton[perigo="true"] {{ color: #C62828; }}
QPushButton[perigo="true"]:disabled {{ color: #E0A3A3; }}

QLineEdit, QComboBox, QDateEdit, QPlainTextEdit, QTextEdit {{
    background: {sup}; border: 1px solid {b}; border-radius: 6px; padding: 5px 8px;
    selection-background-color: {s}; }}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QPlainTextEdit:focus {{
    border-color: {p}; }}
QSpinBox, QDoubleSpinBox {{ min-height: 24px; }}
QComboBox QAbstractItemView {{ background: {sup}; selection-background-color: {sel};
                               selection-color: {tx}; }}

QGroupBox {{ background: {sup}; border: 1px solid {b}; border-radius: 8px;
            margin-top: 14px; padding: 14px 10px 10px 10px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; color: {p}; }}

QListView#GradeTorres {{ background: {f}; border: none; }}
QTableWidget, QTableView, QTreeWidget {{ background: {sup}; border: 1px solid {b};
    border-radius: 6px; gridline-color: {b}; selection-background-color: {sel};
    selection-color: {tx}; }}
QHeaderView::section {{ background: {f}; border: none; border-bottom: 1px solid {b};
                       padding: 6px; font-weight: 600; color: {tx2}; }}

QFrame#Cartao {{ background: {sup}; border: 1px solid {b}; border-radius: 8px; }}
QFrame#Chip {{ background: {sup}; border: 1px solid {b}; border-radius: 12px; }}
QStatusBar {{ background: {sup}; border-top: 1px solid {b}; color: {tx2}; }}
QScrollArea {{ border: none; background: transparent; }}
QToolTip {{ background: {tx}; color: {sup}; border: none; padding: 4px 8px; }}
"""


# --------------------------------------------------------------------------- acessibilidade
ACESSIBILIDADE_PADRAO = {"escala": 1.0, "inverter": False, "negrito": False}
ESCALA_MIN, ESCALA_MAX = 0.8, 1.8
_INVERTIDO = [False]


def cores_invertidas() -> bool:
    return _INVERTIDO[0]


def tema_efetivo(tema: dict) -> dict:
    """Tokens do tema como aparecem na tela (invertidos quando a acessibilidade pede)."""
    if not _INVERTIDO[0]:
        return tema
    out = {}
    for k, v in tema.items():
        c = QColor(v) if isinstance(v, str) else None
        out[k] = (QColor(255 - c.red(), 255 - c.green(), 255 - c.blue()).name()
                  if c is not None and c.isValid() else v)
    return out


def _inverter_hex(m) -> str:
    h = m.group(1)
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    v = int(h, 16) ^ 0xFFFFFF
    return f"#{v:06X}"


def aplicar_acessibilidade(qss: str, acess: dict | None) -> str:
    """Escala as fontes, inverte as cores e/ou aplica negrito à folha de estilo inteira."""
    import re
    a = {**ACESSIBILIDADE_PADRAO, **(acess or {})}
    escala = max(ESCALA_MIN, min(ESCALA_MAX, float(a.get("escala") or 1.0)))
    if abs(escala - 1.0) > 0.01:
        qss = re.sub(r"font-size:\s*([\d.]+)pt",
                     lambda m: f"font-size: {float(m.group(1)) * escala:.1f}pt", qss)
    if a.get("inverter"):
        qss = re.sub(r"#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\b", _inverter_hex, qss)
        qss = re.sub(r"rgba\((\d+),\s*(\d+),\s*(\d+)",
                     lambda m: f"rgba({255 - int(m.group(1))},{255 - int(m.group(2))},"
                               f"{255 - int(m.group(3))}", qss)
    if a.get("negrito"):
        qss += "\n* { font-weight: 700; }\n"
    return qss


def acessibilidade_de(ctx) -> dict:
    try:
        return {**ACESSIBILIDADE_PADRAO, **(ctx.preferencias.interface().get("acessibilidade") or {})}
    except Exception:  # noqa: BLE001
        return dict(ACESSIBILIDADE_PADRAO)


def qss_do_contexto(ctx) -> str:
    """Folha de estilo da aplicação: tema do projeto + preferências de acessibilidade locais."""
    return aplicar_acessibilidade(construir_qss(ctx.config.obter("tema.interface")["cores"]),
                                  acessibilidade_de(ctx))


def aplicar_na_aplicacao(app, ctx) -> None:
    from PySide6.QtGui import QPalette, QColor
    a = acessibilidade_de(ctx)
    _INVERTIDO[0] = bool(a.get("inverter"))
    app.setStyleSheet(qss_do_contexto(ctx))
    pal = app.style().standardPalette()
    if a.get("inverter"):
        for grupo in (QPalette.Active, QPalette.Inactive, QPalette.Disabled):
            for r in QPalette.ColorRole:
                if r.name == "NColorRoles":
                    continue
                try:
                    c = pal.color(grupo, r)
                    pal.setColor(grupo, r, QColor(255 - c.red(), 255 - c.green(), 255 - c.blue()))
                except Exception:  # noqa: BLE001
                    pass
    app.setPalette(pal)
