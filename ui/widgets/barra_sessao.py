"""Barra de sessão (abaixo do cabeçalho): quem edita, quem está online, conexão e ações."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from ...services.sessao import formatar_horario_local
from ..layout_util import LinhaFluxo
from ..mensagens import botao

ESTILOS = {
    "editando": ("#E8F5E9", "#1B5E20", "#2E7D32"),
    "leitura": ("#FFF8E1", "#7A4F01", "#F9A825"),
    "livre": ("#E3F2FD", "#0D47A1", "#1565C0"),
    "offline": ("#FFEBEE", "#B71C1C", "#C62828"),
}


class BarraSessao(QFrame):
    assumir = Signal()
    solicitar = Signal()
    liberar = Signal()
    atualizar = Signal()

    def __init__(self, controlador, parent=None):
        super().__init__(parent)
        self.ctrl = controlador
        self.novos: dict | None = None
        self.setObjectName("BarraSessao")

        self.status = QLabel()
        self.status.setTextFormat(Qt.RichText)
        self.status.setWordWrap(True)
        self.detalhe = QLabel()
        self.detalhe.setTextFormat(Qt.RichText)
        self.detalhe.setWordWrap(True)
        esquerda = QVBoxLayout()
        esquerda.setSpacing(1)
        esquerda.addWidget(self.status)
        esquerda.addWidget(self.detalhe)

        # caixinha "online"
        self.caixa_online = QLabel()
        self.caixa_online.setTextFormat(Qt.RichText)
        self.caixa_online.setObjectName("CaixaOnline")
        self.caixa_online.setStyleSheet("QLabel#CaixaOnline { background: rgba(255,255,255,0.75);"
                                        "border: 1px solid rgba(0,0,0,0.12); border-radius: 6px;"
                                        "padding: 3px 8px; }")

        self.b_assumir = botao("Assumir edição", primario=True)
        self.b_assumir.clicked.connect(self.assumir)
        self.b_solicitar = botao("Solicitar edição", primario=True)
        self.b_solicitar.setToolTip("Pede a quem está editando para passar a edição para você "
                                    "(a pessoa tem 15 s para aceitar)")
        self.b_solicitar.clicked.connect(self.solicitar)
        self.b_liberar = botao("Liberar edição")
        self.b_liberar.setToolTip("Publica as alterações e libera para outro usuário editar")
        self.b_liberar.clicked.connect(self.liberar)
        self.b_atualizar = botao("Atualizar dados")
        self.b_atualizar.setToolTip("Recarrega os dados da pasta compartilhada")
        self.b_atualizar.clicked.connect(self.atualizar)
        acoes = LinhaFluxo(espaco=6)
        acoes.add(self.caixa_online, self.b_atualizar, self.b_liberar, self.b_assumir,
                  self.b_solicitar)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 6, 14, 6)
        lay.addLayout(esquerda, 3)
        lay.addWidget(acoes, 4)
        controlador.estado_mudou.connect(self.atualizar_visual)
        controlador.novos_dados.connect(self._novos_dados)
        self.atualizar_visual()

    def _novos_dados(self, pub: dict):
        if not self.ctrl.editando:
            self.novos = pub
            self.atualizar_visual()

    def limpar_aviso_novos(self):
        self.novos = None
        self.atualizar_visual()

    def atualizar_visual(self):
        c = self.ctrl
        dono = c.dono_externo()
        if not c.conectado:
            modo = "offline"
            txt = "<b>● Sem conexão — edição bloqueada</b>"
            det = (c.motivo_conexao.split("\n")[0] + " Verificando novamente a cada 10 s…")
        elif c._revalidando:
            modo = "offline"
            txt = "<b>Conexão restabelecida — validando a trava de edição…</b>"
            det = "Aguardando o OneDrive sincronizar antes de liberar a edição."
        elif c.editando:
            modo = "editando"
            txt = "<b>● Você está editando</b> — os outros usuários estão em somente leitura."
            if c.erro_publicacao:
                det = f"<span style='color:#C62828'>Falha ao publicar: {c.erro_publicacao}" \
                      f" (tentando novamente)</span>"
            elif c.publicacao_pendente:
                det = "Publicando alterações na pasta compartilhada…"
            elif c.ultima_publicacao_minha:
                det = ("Alterações publicadas às "
                       f"{datetime.fromtimestamp(c.ultima_publicacao_minha):%H:%M:%S}.")
            else:
                det = "Cada alteração é publicada automaticamente na pasta compartilhada."
        elif dono:
            modo = "leitura"
            txt = (f"<b>● Modo somente leitura</b> — <b>{dono.usuario}</b> está editando "
                   f"(computador {dono.maquina}, desde {formatar_horario_local(dono.inicio)}).")
            det = "Você pode consultar, abrir evidências, gerar relatórios e exportar."
        else:
            modo = "livre"
            txt = "<b>Ninguém está editando.</b> Clique em “Assumir edição” para editar."
            det = "Enquanto isso, você está em somente leitura."
        if self.novos and not c.editando:
            det += (f" <span style='color:#0D47A1'><b>Novos dados publicados por "
                    f"{self.novos.get('usuario', '?')} às "
                    f"{formatar_horario_local(self.novos.get('horario', ''))} — clique em "
                    f"“Atualizar dados”.</b></span>")
        if c.conflitos:
            det += (f" <span style='color:#C62828'>Atenção: o OneDrive criou cópia(s) de conflito "
                    f"({', '.join(p.name for p in c.conflitos[:2])}). Avise o administrador.</span>")
        fundo, texto, borda = ESTILOS[modo]
        self.setStyleSheet(f"QFrame#BarraSessao {{ background:{fundo}; border-bottom: 2px solid "
                           f"{borda}; }} QFrame#BarraSessao QLabel {{ color:{texto}; }}")
        self.status.setText(txt)
        self.detalhe.setText(det)

        nomes = []
        for i in c.online:
            eu = i.sessao_id == c.ger.sessao_id
            nome = f"{i.usuario}{' (você)' if eu else ''}"
            nomes.append(f"<b>{nome} (editando)</b>" if i.editando else nome)
        self.caixa_online.setText(f"<b>Online ({len(c.online)}):</b> " + (", ".join(nomes) or "—"))
        self.caixa_online.setToolTip("\n".join(
            f"{i.usuario} — computador {i.maquina} — desde {formatar_horario_local(i.inicio)}"
            + (" — EDITANDO" if i.editando else "") for i in c.online))

        self.b_liberar.setVisible(c.editando and c.conectado)
        self.b_assumir.setVisible(not c.editando and dono is None)
        self.b_solicitar.setVisible(not c.editando and dono is not None and c.conectado
                                    and dono.arquivo != "reserva.json")
        self.b_assumir.setEnabled(c.conectado and dono is None and not c._revalidando)
        self.b_assumir.setToolTip("" if dono is None else f"{dono.usuario} está editando")
