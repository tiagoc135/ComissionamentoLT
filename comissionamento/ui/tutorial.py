"""Ajuda → Tutorial (páginas explicativas) e tour guiado pelas principais funções."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QListWidget, QStackedWidget,
                               QTextBrowser, QVBoxLayout, QWidget)

from .layout_util import ajustar_a_tela
from .mensagens import botao

# ----------------------------------------------------------------------------- conteúdo
CAPITULOS = [
    ("Visão geral", """
<h2>Bem-vindo ao Comissionamento LT Simplificado</h2>
<p>O programa organiza o comissionamento de uma linha de transmissão torre a torre:
cadastro das torres, <b>pendências</b> (impeditivas ou não ao comissionamento) com evidências,
<b>soluções</b> com evidências de que a pendência foi sanada, <b>programação</b> das fases,
<b>agenda</b> de marcos, <b>equipamentos</b>, <b>dashboard</b> e relatórios em <b>PDF/Excel</b>.</p>
<p>As abas no topo levam a cada área. O menu <b>Ajuda → Tour guiado</b> mostra na tela onde fica
cada função.</p>
<h3>Modos de uso</h3>
<ul><li><b>Uso individual</b>: os dados ficam numa pasta do seu computador; não precisa de
internet nem de OneDrive.</li>
<li><b>Trabalho em equipe</b>: todos usam a mesma pasta sincronizada pelo OneDrive/SharePoint;
um edita por vez e os outros acompanham.</li>
<li><b>Projeto de exemplo</b>: uma LT fictícia para explorar o programa (Ajuda → Abrir o projeto
de exemplo).</li></ul>
<p>Troque de pasta ou de modo em <b>Arquivo → Trocar pasta de dados / modo de uso</b>.</p>
<h3>Fluxo típico</h3>
<ol><li>Cadastre as listas, tipos de torre e fases em <b>Cadastros → Pré-definições</b>.</li>
<li>Cadastre as torres (uma a uma ou em lote).</li>
<li>Na inspeção, clique na torre → <b>Cadastrar pendência</b>, anexando fotos e documentos.</li>
<li>Quando resolvida, clique em <b>Cadastrar solução para essa pendência</b>.</li>
<li>Programe e registre a execução das fases na aba <b>Programação</b>.</li>
<li>Acompanhe tudo no <b>Dashboard</b> e gere os relatórios.</li></ol>"""),
    ("Torres", """
<h2>Aba Torres</h2>
<p>Cada torre aparece como um botão colorido conforme a situação: <b>pendência impeditiva</b>,
<b>pendência não impeditiva</b>, <b>liberada</b> ou <b>não inspecionada</b>. Cores e ícones são
configuráveis em <b>Configurações → Sinalização</b>.</p>
<ul><li>Use a busca e os filtros para achar torres rapidamente (funciona bem com 200+ torres).</li>
<li>Marque <b>Agrupar por trecho</b> para ver as torres separadas por trecho, em seções que podem
ser recolhidas.</li>
<li>Clique numa torre para abrir o <b>resumo</b>: dados cadastrais, estrutura e fundações,
fases, pendências com evidências e os botões de ação.</li>
<li><b>Nova torre</b> e <b>Cadastrar em lote</b> criam torres; o <b>tipo de torre</b> define
automaticamente quantos pés, estais, mastros, fases e cabos aparecem no cadastro.</li>
<li>A <b>sigla</b> informada no cadastro aparece logo abaixo do nome da torre no botão.</li>
<li><b>Importar planilha</b> cadastra (ou atualiza) muitas torres de uma vez a partir de um
Excel. Baixe o modelo, preencha e importe: o programa mostra uma prévia com erros e avisos antes
de gravar.</li></ul>"""),
    ("Pendências e soluções", """
<h2>Pendências e soluções</h2>
<p>No resumo da torre, <b>Cadastrar pendência</b> abre o formulário: tipo de pendência
(impeditiva, não impeditiva ou outros tipos criados em <b>Cadastros → Tipos de pendência</b>,
cada um com cor e ícone próprios), gravidade, categoria, local na torre, quem identificou, datas e
evidências (fotos, vídeos, documentos ou qualquer arquivo — também é possível arrastar e soltar).</p>
<p>Em cada pendência, <b>Cadastrar solução para essa pendência</b> registra o que foi feito, por
quem, quando e as evidências de que foi sanada.</p>
<p>A aba <b>Pendências</b> lista as pendências de todas as torres com filtros por tipo,
situação, prazo, trecho e sigla.</p>"""),
    ("Programação das fases", """
<h2>Programação</h2>
<p>Registre qual fase (ex.: completação mecânica, comissionamento, ramp up…) será ou foi executada
em cada torre e em que dia. As fases (até 5) e sua ordem de execução são definidas em
<b>Cadastros → Pré-definições → Fases</b>.</p>
<ul><li>Cada programação tem data e, opcionalmente, <b>horário</b>.</li>
<li>Filtre a lista e o quadro por fase, situação, <b>trecho</b> e <b>sigla</b>.</li>
<li><b>Programar em lote</b>: várias torres de uma vez.</li>
<li><b>Editar selecionadas em lote</b>: muda data programada, data executada, situação ou
responsável de várias linhas ao mesmo tempo; <b>Excluir selecionadas</b> remove em lote.</li>
<li><b>WhatsApp / PDF / Excel</b>: escolha o período e compartilhe ou exporte a programação.</li></ul>"""),
    ("Agenda e equipamentos", """
<h2>Agenda</h2>
<p>Cadastre marcos e eventos importantes (energização, reuniões, auditorias…). O calendário
destaca os dias com eventos; atrasados aparecem em vermelho.</p>
<h2>Equipamentos</h2>
<p>Lista de equipamentos por fase com código, situação, calibração (com alerta de vencimento),
responsável, local de guarda, previsão de uso, outras informações e fotos.</p>"""),
    ("Dashboard", """
<h2>Dashboard</h2>
<p>Indicadores e gráficos do andamento: torres inspecionadas, pendências por classificação,
tempo médio de resolução, avanço das fases e muito mais.</p>
<p>Use <b>+ Adicionar indicador/gráfico</b> para escolher entre mais de 20 opções e o botão
<b>⋮</b> de cada quadro para trocar o tipo de gráfico, mudar a ordem ou remover.
<b>Personalizar…</b> permite marcar/desmarcar e arrastar para reordenar. A escolha fica salva
no seu computador.</p>"""),
    ("Relatórios e compartilhamento", """
<h2>Relatórios</h2>
<ul><li><b>PDF da torre</b>: no resumo da torre, com todas as pendências abertas e sanadas e
suas evidências. Cores, logomarcas e o bloco Código/Revisão/Data são configuráveis.</li>
<li><b>Exportar torres em lote</b>: escolha várias torres (todas, filtradas, faixa ou marcando
na lista) e gere PDF (um por torre ou único) ou Excel.</li>
<li><b>Exportar tudo (Excel)</b>: todas as informações em uma planilha organizada.</li>
<li><b>Compartilhar no WhatsApp</b>: no resumo da torre e na programação, monta um texto
organizado que pode ser copiado ou aberto direto no WhatsApp.</li></ul>"""),
    ("Vários usuários (OneDrive)", """
<h2>Uso por vários usuários (modo equipe)</h2>
<p>Os dados ficam numa pasta compartilhada do OneDrive. Só uma pessoa edita por vez: quem
abriu primeiro fica com a <b>edição</b>; os demais entram em <b>modo somente leitura</b> e veem
quem está editando.</p>
<ul><li><b>Liberar edição</b> passa a vez; <b>Assumir edição</b> pega a edição quando estiver
livre.</li>
<li><b>Solicitar edição</b>: quem está em leitura pede a edição a quem está editando. Essa
pessoa tem 15 segundos para aceitar (sem resposta, o pedido é recusado). Ao aceitar, as alterações
são publicadas e a edição só passa quando o OneDrive terminar de entregar os dados no outro
computador — assim não há conflito.</li>
<li>Sem internet ou sem acesso à pasta, a edição é bloqueada automaticamente. As barrinhas ao
lado do sino mostram a qualidade da conexão.</li></ul>"""),
    ("Auditoria, Diário, Semanário e Mês", """
<h2>Auditoria dos dados</h2>
<p><b>Ferramentas → Auditoria dos dados</b> procura erros de preenchimento, cadastros incompletos
e dados contraditórios (ex.: prazo anterior à identificação, pendência sanada sem solução,
torre sem trecho ou tipo, programação atrasada, calibração vencida, evidência que sumiu da
pasta). Cada item explica <b>como corrigir</b> e o botão <b>Abrir para corrigir</b> leva direto
ao cadastro.</p>
<h2>Diário, Semanário e Mês</h2>
<p>No menu <b>Relatórios</b>: um resumo do dia, da semana ou do mês com as pendências que vencem,
as já vencidas, a programação (com horários), a agenda, calibrações e notificações importantes.
Pode ser compartilhado no WhatsApp ou gerado em PDF (atalho do Diário: Ctrl+D).</p>"""),
    ("Personalização e acessibilidade", """
<h2>Personalização</h2>
<p><b>Cadastros → Pré-definições</b>: listas suspensas (trechos, responsáveis, locais,
fundações, gravidades…), tipos de torre, fases e tipos de pendência. <b>Configurações</b>: cores da interface e do
PDF, logomarcas, sinalização das torres e cabeçalho do PDF.</p>
<h2>Acessibilidade</h2>
<p>No menu <b>Exibir</b>: aumentar/diminuir a fonte (Ctrl + / Ctrl −), inverter as cores e
texto em negrito. Essas opções valem só para o seu computador.</p>"""),
]


class TutorialDialog(QDialog):
    def __init__(self, parent=None, iniciar_tour=None):
        super().__init__(parent)
        self.setWindowTitle("Tutorial — Comissionamento LT Simplificado")
        ajustar_a_tela(self, 860, 600)
        self.indice = QListWidget()
        self.indice.setFixedWidth(220)
        self.paginas = QStackedWidget()
        for titulo, html in CAPITULOS:
            self.indice.addItem(titulo)
            tb = QTextBrowser()
            tb.setOpenExternalLinks(True)
            tb.setHtml(html)
            self.paginas.addWidget(tb)
        self.indice.currentRowChanged.connect(self._ir)
        self.b_ant = botao("◀ Anterior")
        self.b_ant.clicked.connect(lambda: self.indice.setCurrentRow(self.indice.currentRow() - 1))
        self.b_prox = botao("Próximo ▶", primario=True)
        self.b_prox.clicked.connect(lambda: self.indice.setCurrentRow(self.indice.currentRow() + 1))
        self.lbl = QLabel()
        self.lbl.setProperty("secundario", True)
        rod = QHBoxLayout()
        if iniciar_tour:
            b_tour = botao("Iniciar tour guiado")
            b_tour.clicked.connect(lambda: (self.accept(), iniciar_tour()))
            rod.addWidget(b_tour)
        rod.addWidget(self.lbl, 1)
        b_f = botao("Fechar")
        b_f.clicked.connect(self.accept)
        rod.addWidget(self.b_ant)
        rod.addWidget(self.b_prox)
        rod.addWidget(b_f)
        corpo = QHBoxLayout()
        corpo.addWidget(self.indice)
        corpo.addWidget(self.paginas, 1)
        lay = QVBoxLayout(self)
        lay.addLayout(corpo, 1)
        lay.addLayout(rod)
        self.indice.setCurrentRow(0)

    def _ir(self, i):
        if i < 0:
            return
        self.paginas.setCurrentIndex(i)
        self.b_ant.setEnabled(i > 0)
        self.b_prox.setEnabled(i < len(CAPITULOS) - 1)
        self.lbl.setText(f"{i + 1} de {len(CAPITULOS)}")


# ----------------------------------------------------------------------------- tour guiado
class Passo:
    def __init__(self, titulo: str, texto: str, alvo=None, aba=None):
        self.titulo, self.texto = titulo, texto
        self.alvo = alvo          # callable -> QWidget | QRect (coord. da janela) | None
        self.aba = aba            # callable -> página a mostrar antes


class TourGuiado(QWidget):
    """Camada escura sobre a janela, com um “buraco” destacando o elemento e um balão de texto."""

    def __init__(self, janela, passos: list[Passo]):
        super().__init__(janela)
        self.janela, self.passos, self.i = janela, passos, 0
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setGeometry(janela.rect())
        self.balao = QFrame(self)
        self.balao.setObjectName("Cartao")
        self.balao.setStyleSheet("QFrame#Cartao { background: #FFFFFF; border: 2px solid #1565C0;"
                                 "border-radius: 10px; } QLabel { color: #1E2329; }")
        self.balao.setFixedWidth(380)
        self.l_tit = QLabel()
        self.l_tit.setStyleSheet("font-size: 12pt; font-weight: 700; color: #1565C0;")
        self.l_tit.setWordWrap(True)
        self.l_txt = QLabel()
        self.l_txt.setWordWrap(True)
        self.l_txt.setTextFormat(Qt.RichText)
        self.l_pos = QLabel()
        self.l_pos.setStyleSheet("color: #5B6573;")
        self.b_ant = botao("◀ Anterior")
        self.b_ant.clicked.connect(lambda: self.ir(self.i - 1))
        self.b_prox = botao("Próximo ▶", primario=True)
        self.b_prox.clicked.connect(lambda: self.ir(self.i + 1))
        b_sair = botao("Encerrar")
        b_sair.clicked.connect(self.close)
        rod = QHBoxLayout()
        rod.addWidget(self.l_pos, 1)
        rod.addWidget(b_sair)
        rod.addWidget(self.b_ant)
        rod.addWidget(self.b_prox)
        lb = QVBoxLayout(self.balao)
        lb.setContentsMargins(16, 12, 16, 12)
        lb.addWidget(self.l_tit)
        lb.addWidget(self.l_txt)
        lb.addLayout(rod)
        self._filtro = _FiltroRedimensionar(self)
        janela.installEventFilter(self._filtro)
        self.alvo_rect = QRect()
        self.show()
        self.raise_()
        self.ir(0)

    def ir(self, i: int):
        if i >= len(self.passos):
            self.close()
            return
        self.i = max(0, i)
        p = self.passos[self.i]
        if p.aba:
            try:
                pg = p.aba()
                if pg is not None:
                    self.janela.abas.setCurrentWidget(pg)
            except Exception:  # noqa: BLE001
                pass
        self.l_tit.setText(p.titulo)
        self.l_txt.setText(p.texto)
        self.l_pos.setText(f"{self.i + 1} de {len(self.passos)}")
        self.b_ant.setEnabled(self.i > 0)
        self.b_prox.setText("Concluir" if self.i == len(self.passos) - 1 else "Próximo ▶")
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()
        self.posicionar()

    def _rect_alvo(self) -> QRect:
        p = self.passos[self.i]
        if p.alvo is None:
            return QRect()
        try:
            a = p.alvo()
        except Exception:  # noqa: BLE001
            return QRect()
        if isinstance(a, QRect):
            return a
        if a is None or not a.isVisible():
            return QRect()
        tl = a.mapTo(self.janela, a.rect().topLeft())
        return QRect(tl, a.size()).adjusted(-6, -6, 6, 6).intersected(self.janela.rect())

    def posicionar(self):
        self.setGeometry(self.janela.rect())
        self.alvo_rect = self._rect_alvo()
        self.balao.adjustSize()
        bw, bh = self.balao.width(), self.balao.sizeHint().height()
        W, H = self.width(), self.height()
        r = self.alvo_rect
        if r.isNull():
            x, y = (W - bw) // 2, (H - bh) // 2
        elif r.bottom() + 12 + bh < H:
            x, y = r.left(), r.bottom() + 12
        elif r.top() - 12 - bh > 0:
            x, y = r.left(), r.top() - 12 - bh
        elif r.right() + 12 + bw < W:
            x, y = r.right() + 12, r.top()
        else:
            x, y = r.left() - 12 - bw, r.top()
        x = max(8, min(W - bw - 8, x))
        y = max(8, min(H - bh - 8, y))
        self.balao.setGeometry(x, y, bw, bh)
        self.raise_()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        caminho = QPainterPath()
        caminho.addRect(QRectF(self.rect()))
        if not self.alvo_rect.isNull():
            furo = QPainterPath()
            furo.addRoundedRect(QRectF(self.alvo_rect), 8, 8)
            caminho = caminho.subtracted(furo)
            p.setPen(QPen(QColor("#FFD54F"), 3))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(self.alvo_rect), 8, 8)
        p.fillPath(caminho, QColor(0, 0, 0, 140))
        p.end()

    def mousePressEvent(self, e):
        e.accept()      # bloqueia cliques na janela durante o tour

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
        elif e.key() in (Qt.Key_Right, Qt.Key_Return, Qt.Key_Enter):
            self.ir(self.i + 1)
        elif e.key() == Qt.Key_Left:
            self.ir(self.i - 1)

    def closeEvent(self, e):
        self.janela.removeEventFilter(self._filtro)
        super().closeEvent(e)


class _FiltroRedimensionar(QObject):
    def __init__(self, tour):
        super().__init__(tour)
        self.tour = tour

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Resize:
            self.tour.posicionar()
        return False


def _tab(janela, pagina):
    """Retângulo da aba (cabeçalho) de uma página, em coordenadas da janela."""
    bar = janela.abas.tabBar()
    i = janela.abas.indexOf(pagina)
    if i < 0:
        return None
    r = bar.tabRect(i)
    tl = bar.mapTo(janela, r.topLeft())
    return QRect(tl, r.size()).adjusted(-4, -4, 4, 4)


def passos_padrao(j) -> list[Passo]:
    ps = [Passo("Tour guiado", "Este tour mostra as principais funções do programa. Use "
                "<b>Próximo</b> (ou a seta →) para avançar e <b>Esc</b> para sair a qualquer momento.")]
    ps.append(Passo("Notificações e conexão",
                    "O <b>sino</b> mostra as notificações de pendências com prazo vencido ou "
                    "perto de vencer. As <b>barrinhas</b> ao lado indicam a qualidade da conexão "
                    "com a internet.", lambda: j.caixa_status))
    if getattr(j, "barra_sessao", None) is not None:
        ps.append(Passo("Quem está editando", "Esta barra mostra se você está com a edição ou em "
                        "modo somente leitura, quem está online e os botões Assumir, Solicitar e Liberar edição.",
                        lambda: j.barra_sessao))
    ps += [
        Passo("Torres", "Cada torre é um botão colorido conforme a sinalização de pendências. "
              "Clique em uma torre para ver o resumo, cadastrar pendências e soluções.",
              lambda: j.pg_torres.pilha, lambda: j.pg_torres),
        Passo("Busca, filtros e agrupamento", "Busque pela identificação, filtre pela situação ou "
              "por qualquer campo e agrupe por trecho. Os botões ao lado cadastram torres e "
              "exportam relatórios em lote.", lambda: j.pg_torres.busca.parentWidget(),
              lambda: j.pg_torres),
        Passo("Pendências", "Lista de todas as pendências com filtros por situação, prazo, "
              "gravidade e trecho. Duplo clique abre a torre.", lambda: _tab(j, j.pg_pend),
              lambda: j.pg_pend),
        Passo("Programação", "Programe as fases nas torres, registre a execução e edite, exclua, "
              "compartilhe ou exporte em lote.", lambda: _tab(j, j.pg_prog), lambda: j.pg_prog),
        Passo("Agenda", "Marcos e eventos importantes do projeto, com calendário.",
              lambda: _tab(j, j.pg_agenda), lambda: j.pg_agenda),
        Passo("Equipamentos", "Equipamentos de cada fase, com calibração, responsável, local de "
              "guarda, previsão de uso e fotos.", lambda: _tab(j, j.pg_equip), lambda: j.pg_equip),
        Passo("Dashboard", "Indicadores e gráficos. Adicione, remova e troque o tipo de cada "
              "gráfico pelo botão “+ Adicionar” e pelo “⋮” de cada quadro.",
              lambda: _tab(j, j.pg_dash), lambda: j.pg_dash),
        Passo("Configurações", "Cores da interface e do PDF, logomarcas, sinalização das torres, "
              "cabeçalho do PDF e notificações.", lambda: _tab(j, j.pg_config), lambda: j.pg_config),
        Passo("Menus", "<b>Cadastros</b>: pré-definições, tipos de torre e de pendência, importar "
              "planilha. <b>Relatórios</b>: Diário, Semanário e Mês. <b>Ferramentas</b>: Auditoria "
              "dos dados. <b>Exibir</b>: acessibilidade. <b>Ajuda</b>: este tour e o tutorial.",
              lambda: j.menuBar()),
        Passo("Pronto!", "Você pode rever este tour e o tutorial completo a qualquer momento no "
              "menu <b>Ajuda</b>.", None, lambda: j.pg_torres),
    ]
    return ps


def iniciar_tour(janela) -> TourGuiado:
    return TourGuiado(janela, passos_padrao(janela))
