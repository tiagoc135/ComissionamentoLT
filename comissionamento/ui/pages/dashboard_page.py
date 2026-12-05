"""Aba Dashboard configurável: cada usuário escolhe indicadores/gráficos de um catálogo."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFrame, QGridLayout,
                               QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem,
                               QMenu, QScrollArea, QTableWidget, QTableWidgetItem, QToolButton,
                               QVBoxLayout, QWidget)

from ...core import tipos_pendencia as tp
from ...core.enums import StatusTorre
from ...core.regras import formatar_data
from ...services.dashboard_service import DashboardService
from ..layout_util import LinhaFluxo, ajustar_a_tela
from ..mensagens import botao
from ..widgets.graficos import (BarraProgressoFase, CartaoKPI, GraficoBarrasH,
                                GraficoColunasSemanais, GraficoRosca)

CORES_STATUS_PEND = {"Aberta": "#C62828", "Em andamento": "#1565C0",
                     "Aguardando verificação": "#6A1B9A", "Sanada": "#2E7D32",
                     "Cancelada": "#9E9E9E"}
PALETA = ["#1565C0", "#EF6C00", "#2E7D32", "#6A1B9A", "#00838F", "#C62828", "#F9A825",
          "#4E342E", "#546E7A", "#AD1457"]

# id: (título, tipo, visuais possíveis, ocupa 2 colunas?)
CATALOGO = {
    "k_insp": ("Torres inspecionadas", "kpi", [], False),
    "k_lib": ("Torres liberadas", "kpi", [], False),
    "k_timp": ("Torres com pendência impeditiva", "kpi", [], False),
    "k_ab": ("Pendências abertas", "kpi", [], False),
    "k_venc": ("Abertas com prazo vencido", "kpi", [], False),
    "k_prox": ("Abertas perto do prazo", "kpi", [], False),
    "k_tempo": ("Tempo médio de resolução", "kpi", [], False),
    "k_noprazo": ("Resolvidas dentro do prazo", "kpi", [], False),
    "k_idade": ("Idade média das pendências abertas", "kpi", [], False),
    "k_calib": ("Equipamentos com calibração vencida/a vencer", "kpi", [], False),
    "k_agenda": ("Marcos e eventos nos próximos 30 dias", "kpi", [], False),
    "g_torres": ("Situação das torres (sinalização)", "graf", ["rosca", "barras"], False),
    "g_status": ("Pendências por status", "graf", ["rosca", "barras"], False),
    "g_trecho": ("Pendências abertas por trecho", "graf", ["barras", "tabela"], False),
    "g_categoria": ("Pendências por categoria", "graf", ["barras", "rosca", "tabela"], False),
    "g_gravidade": ("Pendências por gravidade", "graf", ["rosca", "barras", "tabela"], False),
    "g_responsavel": ("Pendências abertas por responsável", "graf", ["tabela", "barras"], False),
    "g_semana": ("Evolução semanal das pendências", "graf", ["colunas"], True),
    "g_fases": ("Avanço das fases (programação)", "graf", ["progresso", "tabela"], False),
    "g_prog_prox": ("Programação dos próximos 14 dias", "graf", ["lista", "tabela"], False),
    "g_tipo": ("Torres por tipo", "graf", ["rosca", "barras"], False),
    "g_local": ("Pendências abertas por local na torre", "graf", ["barras", "tabela"], False),
    "g_tempo_cat": ("Tempo médio de resolução por categoria", "graf", ["barras", "tabela"], False),
    "g_agenda": ("Próximos marcos e eventos", "graf", ["lista", "tabela"], False),
    "g_calib": ("Calibração dos equipamentos", "graf", ["rosca", "barras"], False),
    "g_insp_trecho": ("Inspeção por trecho", "graf", ["barras", "tabela"], False),
    "g_tipo_pend": ("Pendências por tipo", "graf", ["rosca", "barras", "tabela"], False),
}
PADRAO = ["k_insp", "k_lib", "k_timp", "k_ab", "k_venc", "k_prox", "k_tempo", "k_noprazo",
          "g_torres", "g_status", "g_trecho", "g_categoria", "g_semana", "g_fases",
          "g_responsavel", "g_prog_prox"]
NOMES_VISUAL = {"rosca": "Rosca", "barras": "Barras", "tabela": "Tabela", "lista": "Lista",
                "colunas": "Colunas", "progresso": "Barras de progresso"}


def _dias(v):
    return "—" if v is None else f"{v:.1f} dias".replace(".", ",")


class PersonalizarDashboardDialog(QDialog):
    def __init__(self, itens: list[dict], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Personalizar dashboard")
        ajustar_a_tela(self, 560, 640)
        self.lista = QListWidget()
        self.lista.setDragDropMode(QAbstractItemView.InternalMove)
        presentes = [i["id"] for i in itens]
        visual = {i["id"]: i.get("visual") for i in itens}
        ordem = presentes + [k for k in CATALOGO if k not in presentes]
        for k in ordem:
            titulo, tipo, visuais, _ = CATALOGO[k]
            it = QListWidgetItem(("Indicador: " if tipo == "kpi" else "Gráfico: ") + titulo)
            it.setData(Qt.UserRole, k)
            it.setData(Qt.UserRole + 1, visual.get(k) or (visuais[0] if visuais else None))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if k in presentes else Qt.Unchecked)
            self.lista.addItem(it)
        dica = QLabel(f"{len(CATALOGO)} opções. Marque o que deve aparecer e arraste para mudar a "
                      "ordem. O tipo de gráfico pode ser trocado no menu “⋮” de cada quadro.")
        dica.setWordWrap(True)
        dica.setProperty("secundario", True)
        b_pad = botao("Restaurar padrão")
        b_pad.clicked.connect(self._padrao)
        b_ok = botao("Aplicar", primario=True)
        b_ok.clicked.connect(self.accept)
        b_c = botao("Cancelar")
        b_c.clicked.connect(self.reject)
        rod = QHBoxLayout()
        rod.addWidget(b_pad)
        rod.addStretch()
        rod.addWidget(b_c)
        rod.addWidget(b_ok)
        lay = QVBoxLayout(self)
        lay.addWidget(dica)
        lay.addWidget(self.lista, 1)
        lay.addLayout(rod)

    def _padrao(self):
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in PADRAO else Qt.Unchecked)

    def itens(self) -> list[dict]:
        return [{"id": self.lista.item(i).data(Qt.UserRole),
                 "visual": self.lista.item(i).data(Qt.UserRole + 1)}
                for i in range(self.lista.count())
                if self.lista.item(i).checkState() == Qt.Checked]


class DashboardPage(QWidget):
    ir_para_pendencias = Signal(str)

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName("Pagina")
        self.ctx = ctx
        self.servico = DashboardService(ctx)
        self.tema = ctx.config.obter("tema.interface")["cores"]
        self.sinal = ctx.config.obter("sinalizacao")
        self.ind = None

        self.f_trecho = QComboBox()
        self.f_trecho.setMinimumWidth(180)
        self.f_trecho.currentIndexChanged.connect(self._calcular)
        b_atual = botao("Atualizar indicadores")
        b_atual.clicked.connect(self.recarregar)
        self.b_add = QToolButton()
        self.b_add.setText("+ Adicionar indicador/gráfico")
        self.b_add.setPopupMode(QToolButton.InstantPopup)
        self.b_add.setStyleSheet("QToolButton { padding: 6px 12px; }")
        b_pers = botao("Personalizar…")
        b_pers.clicked.connect(self._personalizar)
        self.lbl_info = QLabel()
        self.lbl_info.setProperty("secundario", True)
        barra = LinhaFluxo()
        barra.add(QLabel("Trecho:"), self.f_trecho, b_atual, self.b_add, b_pers, self.lbl_info)

        self.area = None
        conteudo = QWidget()
        conteudo.setObjectName("Pagina")
        lc = QVBoxLayout(conteudo)
        lc.setContentsMargins(16, 12, 16, 16)
        lc.addWidget(barra)
        self.suporte = QVBoxLayout()
        self.suporte.setContentsMargins(0, 0, 0, 0)
        lc.addLayout(self.suporte)
        lc.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(conteudo)
        self.scroll = scroll
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(scroll)

    # ------------------------------------------------------------------ configuração
    def itens(self) -> list[dict]:
        salvos = self.ctx.preferencias.interface().get("dashboard")
        if not salvos:
            return [{"id": k, "visual": (CATALOGO[k][2] or [None])[0]} for k in PADRAO]
        return [i for i in salvos if i.get("id") in CATALOGO]

    def _salvar_itens(self, itens):
        self.ctx.preferencias.definir_interface(dashboard=itens)
        self._montar()

    def _personalizar(self):
        dlg = PersonalizarDashboardDialog(self.itens(), self)
        if dlg.exec():
            self._salvar_itens(dlg.itens())

    def _menu_adicionar(self):
        menu = QMenu(self)
        presentes = {i["id"] for i in self.itens()}
        for tipo, rot in (("kpi", "Indicadores"), ("graf", "Gráficos")):
            sub = menu.addMenu(rot)
            for k, (titulo, t, visuais, _) in CATALOGO.items():
                if t == tipo:
                    a = sub.addAction(("✓ " if k in presentes else "") + titulo)
                    a.setEnabled(k not in presentes)
                    a.triggered.connect(lambda _=False, k=k, v=visuais: self._salvar_itens(
                        self.itens() + [{"id": k, "visual": (v or [None])[0]}]))
        self.b_add.setMenu(menu)

    def _acao_item(self, k: str, acao: str, valor=None):
        itens = self.itens()
        i = next(n for n, x in enumerate(itens) if x["id"] == k)
        if acao == "remover":
            itens.pop(i)
        elif acao == "mover":
            j = max(0, min(len(itens) - 1, i + valor))
            itens.insert(j, itens.pop(i))
        elif acao == "visual":
            itens[i]["visual"] = valor
        self._salvar_itens(itens)

    # ------------------------------------------------------------------ dados
    def recarregar(self):
        atual = self.f_trecho.currentData()
        self.f_trecho.blockSignals(True)
        self.f_trecho.clear()
        self.f_trecho.addItem("Todos os trechos", None)
        for t in self.servico.trechos():
            self.f_trecho.addItem(t, t)
        self.f_trecho.setCurrentIndex(max(0, self.f_trecho.findData(atual)))
        self.f_trecho.blockSignals(False)
        self._calcular()

    def _calcular(self, *_):
        self.ind = self.servico.calcular(self.f_trecho.currentData())
        self.lbl_info.setText(f"Atualizado às {datetime.now():%H:%M}")
        self._montar()

    def _montar(self):
        if self.ind is None:
            return
        posicao = self.scroll.verticalScrollBar().value()
        self._menu_adicionar()
        if self.area is not None:          # troca o contêiner inteiro (sem sobras na tela)
            self.suporte.removeWidget(self.area)
            self.area.hide()
            self.area.deleteLater()
        self.area = QWidget()
        self.area_lay = QVBoxLayout(self.area)
        self.area_lay.setContentsMargins(0, 0, 0, 0)
        self.suporte.addWidget(self.area)
        itens = self.itens()
        kpis = [i for i in itens if CATALOGO[i["id"]][1] == "kpi"]
        grafs = [i for i in itens if CATALOGO[i["id"]][1] == "graf"]
        if kpis:
            grade = QGridLayout()
            grade.setSpacing(10)
            for n, i in enumerate(kpis):
                grade.addWidget(self._kpi(i["id"]), n // 4, n % 4)
            for c in range(4):
                grade.setColumnStretch(c, 1)
            self.area_lay.addLayout(grade)
        if grafs:
            grade = QGridLayout()
            grade.setSpacing(12)
            linha = col = 0
            for i in grafs:
                largo = CATALOGO[i["id"]][3]
                if largo and col == 1:
                    linha, col = linha + 1, 0
                grade.addWidget(self._quadro(i), linha, col, 1, 2 if largo else 1)
                if largo or col == 1:
                    linha, col = linha + 1, 0
                else:
                    col = 1
            grade.setColumnStretch(0, 1)
            grade.setColumnStretch(1, 1)
            self.area_lay.addSpacing(8)
            self.area_lay.addLayout(grade)
        if not itens:
            vazio = QLabel("Nenhum indicador selecionado. Use “+ Adicionar” ou “Personalizar…”.")
            vazio.setObjectName("Vazio")
            vazio.setAlignment(Qt.AlignCenter)
            self.area_lay.addWidget(vazio)
        self.scroll.verticalScrollBar().setValue(posicao)

    def _menu_item(self, k: str, visual: str | None) -> QToolButton:
        b = QToolButton()
        b.setText("⋮")
        b.setToolTip("Opções deste quadro")
        b.setPopupMode(QToolButton.InstantPopup)
        b.setStyleSheet("QToolButton { border: none; font-size: 13pt; padding: 0 6px; }"
                        "QToolButton::menu-indicator { image: none; }")
        m = QMenu(b)
        visuais = CATALOGO[k][2]
        if len(visuais) > 1:
            sub = m.addMenu("Tipo de gráfico")
            for v in visuais:
                a = sub.addAction(("✓ " if v == visual else "") + NOMES_VISUAL.get(v, v))
                a.triggered.connect(lambda _=False, v=v: self._acao_item(k, "visual", v))
        m.addAction("Mover para cima / antes").triggered.connect(lambda: self._acao_item(k, "mover", -1))
        m.addAction("Mover para baixo / depois").triggered.connect(lambda: self._acao_item(k, "mover", 1))
        m.addSeparator()
        m.addAction("Remover do dashboard").triggered.connect(lambda: self._acao_item(k, "remover"))
        b.setMenu(m)
        return b

    # ------------------------------------------------------------------ indicadores
    def _kpi(self, k: str) -> QWidget:
        ind = self.ind
        tt = ind.torres_total
        cores = {"k_insp": self.tema.get("primaria"), "k_lib": self.sinal.get("LIBERADA", {}).get("cor"),
                 "k_timp": self.sinal.get("IMPEDITIVA", {}).get("cor"),
                 "k_ab": self.sinal.get("NAO_IMPEDITIVA", {}).get("cor"), "k_venc": "#C62828",
                 "k_prox": "#EF6C00", "k_tempo": "#00838F", "k_noprazo": "#2E7D32",
                 "k_idade": "#6A1B9A", "k_calib": "#AD1457", "k_agenda": "#1565C0"}
        c = CartaoKPI(CATALOGO[k][0], cores.get(k) or "")
        if k == "k_insp":
            c.definir(str(ind.torres_inspecionadas),
                      f"de {tt} torres ({ind.pct_inspecionadas:.0f}%)")
        elif k == "k_lib":
            c.definir(str(ind.torres_por_status.get("LIBERADA", 0)),
                      "inspecionadas e sem pendência aberta")
        elif k == "k_timp":
            c.definir(str(ind.torres_impeditivas),
                      f"{ind.torres_nao_impeditivas} só com pendência não impeditiva")
        elif k == "k_ab":
            c.definir(str(ind.pend_abertas), f"{ind.pend_abertas_imp} impeditivas · "
                                             f"{ind.pend_abertas_nimp} não impeditivas")
            c.tornar_clicavel("Ver pendências abertas")
            c.clicado.connect(lambda: self.ir_para_pendencias.emit(""))
        elif k == "k_venc":
            c.definir(str(ind.pend_vencidas), "clique para ver a lista")
            c.tornar_clicavel("Ver pendências vencidas")
            c.clicado.connect(lambda: self.ir_para_pendencias.emit("VENCIDA"))
        elif k == "k_prox":
            c.definir(str(ind.pend_a_vencer),
                      f"até {self.ctx.pendencias.dias_antecedencia()} dia(s) do prazo")
            c.tornar_clicavel("Ver pendências perto do prazo")
            c.clicado.connect(lambda: self.ir_para_pendencias.emit("A_VENCER"))
        elif k == "k_tempo":
            c.definir(_dias(ind.tempo_medio), f"impeditivas: {_dias(ind.tempo_medio_imp)} · "
                                              f"não imp.: {_dias(ind.tempo_medio_nimp)}")
        elif k == "k_noprazo":
            c.definir("—" if ind.no_prazo_pct is None else f"{ind.no_prazo_pct:.0f}%",
                      f"{ind.pend_sanadas} sanadas")
        elif k == "k_idade":
            c.definir(_dias(ind.idade_media_abertas), f"{ind.pend_abertas} abertas")
        elif k == "k_calib":
            cal = ind.calibracao
            c.definir(str(cal.get("VENCIDA", 0) + cal.get("A_VENCER", 0)),
                      f"{cal.get('VENCIDA', 0)} vencida(s) · {cal.get('A_VENCER', 0)} a vencer · "
                      f"{ind.equipamentos_total} equipamentos")
        elif k == "k_agenda":
            atrasados = sum(1 for e in ind.agenda_proxima if e.atrasado)
            c.definir(str(len(ind.agenda_proxima) - atrasados),
                      f"{atrasados} atrasado(s) não concluído(s)")
        c.layout().removeWidget(c.titulo)
        cab = QHBoxLayout()
        cab.setSpacing(2)
        cab.addWidget(c.titulo, 1)
        cab.addWidget(self._menu_item(k, None), 0, Qt.AlignTop)
        c.layout().insertLayout(0, cab)
        return c

    # ------------------------------------------------------------------ gráficos
    def _quadro(self, item: dict) -> QWidget:
        k, visual = item["id"], item.get("visual") or (CATALOGO[item["id"]][2] or [None])[0]
        caixa = QFrame()
        caixa.setObjectName("Cartao")
        lay = QVBoxLayout(caixa)
        lay.setContentsMargins(12, 8, 12, 12)
        cab = QHBoxLayout()
        t = QLabel(CATALOGO[k][0])
        from ..theme.qss_builder import tema_efetivo
        t.setStyleSheet(f"font-weight: 700; color: {tema_efetivo(self.tema).get('primaria')};")
        cab.addWidget(t, 1)
        cab.addWidget(self._menu_item(k, visual))
        lay.addLayout(cab)
        lay.addWidget(self._grafico(k, visual))
        return caixa

    def _dados(self, k):
        """(rótulo, valores[], cores[]) para os gráficos de distribuição."""
        ind = self.ind
        if k == "g_torres":
            return [(s.label, ind.torres_por_status.get(s.value, 0),
                     self.sinal.get(s.value, {}).get("cor", "#999")) for s in tp.status_todos()]
        if k == "g_status":
            return [(r, n, CORES_STATUS_PEND.get(r, "#999")) for r, n in ind.pend_por_status.items() if n]
        if k == "g_categoria":
            return [(c, n, PALETA[i % 10]) for i, (c, a, n) in enumerate(ind.por_categoria)]
        if k == "g_gravidade":
            cores = ["#2E7D32", "#F9A825", "#EF6C00", "#C62828", "#6A1B9A"]
            return [(g, n, cores[i] if i < 5 else "#90A4AE")
                    for i, (g, a, n) in enumerate(ind.por_gravidade)]
        if k == "g_tipo_pend":
            return [(nome, n, self.sinal.get(tid, {}).get("cor", PALETA[i % 10]))
                    for i, (tid, nome, n) in enumerate(ind.por_tipo_pendencia) if n]
        if k == "g_tipo":
            return [(t, n, PALETA[i % 10]) for i, (t, n) in enumerate(ind.por_tipo_torre)]
        if k == "g_calib":
            rot = {"VENCIDA": ("Vencida", "#C62828"), "A_VENCER": ("Vence em 30 dias", "#EF6C00"),
                   "OK": ("Em dia", "#2E7D32"), "SEM_DATA": ("Sem data", "#90A4AE"),
                   "NA": ("Não se aplica", "#CFD8DC")}
            return [(rot[s][0], n, rot[s][1]) for s, n in ind.calibracao.items() if n]
        return []

    def _tabela(self, cab, linhas) -> QTableWidget:
        t = QTableWidget(len(linhas), len(cab))
        t.setHorizontalHeaderLabels(cab)
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for i, l in enumerate(linhas):
            for j, v in enumerate(l):
                it = QTableWidgetItem(str(v))
                if j:
                    it.setTextAlignment(Qt.AlignCenter)
                t.setItem(i, j, it)
        t.setMinimumHeight(min(320, 40 + 28 * max(3, len(linhas))))
        return t

    def _lista(self, linhas: list[str], vazio: str) -> QLabel:
        lbl = QLabel("<br>".join(linhas) if linhas else vazio)
        lbl.setTextFormat(Qt.RichText)
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        lbl.setMinimumHeight(120)
        return lbl

    def _grafico(self, k: str, visual: str) -> QWidget:
        ind = self.ind
        imp = self.sinal.get("IMPEDITIVA", {}).get("cor", "#C62828")
        nimp = self.sinal.get("NAO_IMPEDITIVA", {}).get("cor", "#F9A825")
        if k in ("g_torres", "g_status", "g_categoria", "g_gravidade", "g_tipo", "g_calib",
                 "g_tipo_pend"):
            dados = self._dados(k)
            if visual == "tabela":
                return self._tabela(["Item", "Quantidade"], [(r, n) for r, n, _ in dados])
            if visual == "barras":
                g = GraficoBarrasH(self.tema, [("", "#1565C0")])
                g.series = [("", c) for _, _, c in dados[:1]] or [("", "#1565C0")]
                g.definir([(r, [n]) for r, n, _ in dados])
                return g
            g = GraficoRosca(self.tema)
            total = {"g_torres": ind.torres_total, "g_status": ind.pend_total}.get(
                k, sum(n for _, n, _ in dados))
            g.definir(dados, str(total))
            return g
        if k == "g_trecho":
            if visual == "tabela":
                return self._tabela(["Trecho", "Impeditivas", "Não impeditivas"],
                                    ind.abertas_por_trecho)
            g = GraficoBarrasH(self.tema, [("Impeditivas", imp), ("Não impeditivas", nimp)])
            g.definir([(t, [a, b]) for t, a, b in ind.abertas_por_trecho])
            return g
        if k == "g_responsavel":
            if visual == "barras":
                g = GraficoBarrasH(self.tema, [("Vencidas", "#C62828"), ("No prazo", "#1565C0")])
                g.definir([(r, [v, n - v]) for r, n, v in ind.por_responsavel])
                return g
            return self._tabela(["Responsável", "Abertas", "Vencidas"], ind.por_responsavel)
        if k == "g_semana":
            g = GraficoColunasSemanais(self.tema)
            g.definir(ind.evolucao_semanal)
            return g
        if k == "g_fases":
            if visual == "tabela":
                return self._tabela(["Fase", "Executadas", "Programadas", "Atrasadas", "Sem programação"],
                                    [(d["nome"], d["executadas"], d["programadas"], d["atrasadas"],
                                      d["sem"]) for d in ind.fases.values()])
            w = QWidget()
            l = QVBoxLayout(w)
            l.setContentsMargins(0, 0, 0, 0)
            for d in ind.fases.values():
                pct = 100 * d["executadas"] / ind.torres_total if ind.torres_total else 0
                lb = QLabel(f"<b style='color:{d['cor']}'>{d['nome']}</b>: {d['executadas']} de "
                            f"{ind.torres_total} torres executadas ({pct:.0f}%)")
                lb.setTextFormat(Qt.RichText)
                b = BarraProgressoFase(self.tema)
                b.definir([("Executadas", d["executadas"], "#2E7D32"),
                           ("Programadas", d["programadas"], "#1565C0"),
                           ("Atrasadas", d["atrasadas"], "#C62828"),
                           ("Sem programação", d["sem"], "#CFD8DC")])
                l.addWidget(lb)
                l.addWidget(b)
            return w
        if k == "g_prog_prox":
            itens = ind.programacao_proxima
            if visual == "tabela":
                return self._tabela(["Data", "Fase", "Torre", "Responsável"],
                                    [(formatar_data(d), f, t, r) for d, f, t, r in itens])
            dias = {}
            for d, f, t, r in itens:
                dias.setdefault((d, f), []).append(t)
            return self._lista([f"<b>{formatar_data(d)}</b> — {f}: {', '.join(ts)}"
                                for (d, f), ts in sorted(dias.items())],
                               "Nada programado para os próximos 14 dias.")
        if k == "g_local":
            if visual == "tabela":
                return self._tabela(["Local", "Abertas"], ind.por_local)
            g = GraficoBarrasH(self.tema, [("Abertas", nimp)])
            g.definir([(l, [n]) for l, n in ind.por_local])
            return g
        if k == "g_tempo_cat":
            if visual == "tabela":
                return self._tabela(["Categoria", "Média (dias)", "Sanadas"],
                                    [(c, f"{m:.1f}".replace(".", ","), n)
                                     for c, m, n in ind.tempo_por_categoria])
            g = GraficoBarrasH(self.tema, [("Dias", "#00838F")])
            g.definir([(c, [round(m, 1)]) for c, m, _ in ind.tempo_por_categoria])
            return g
        if k == "g_agenda":
            ev = ind.agenda_proxima
            if visual == "tabela":
                return self._tabela(["Data", "Evento", "Tipo"],
                                    [(formatar_data(e.data) + (" (atrasado)" if e.atrasado else ""),
                                      e.titulo, e.tipo or "") for e in ev])
            return self._lista([f"<b>{formatar_data(e.data)}</b>{(' ' + e.hora) if e.hora else ''}"
                                f" — {e.titulo}" + (f" <i>({e.tipo})</i>" if e.tipo else "")
                                + (" <span style='color:#C62828'>atrasado</span>" if e.atrasado else "")
                                for e in ev], "Nenhum marco ou evento nos próximos 30 dias.")
        if k == "g_insp_trecho":
            if visual == "tabela":
                return self._tabela(["Trecho", "Torres", "Inspecionadas"], ind.torres_por_trecho)
            g = GraficoBarrasH(self.tema, [("Inspecionadas", "#2E7D32"), ("Não inspecionadas", "#CFD8DC")])
            g.definir([(t, [i, n - i]) for t, n, i in ind.torres_por_trecho])
            return g
        return QLabel("—")


def _limpar(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            _limpar(item.layout())
