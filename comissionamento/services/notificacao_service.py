"""Central de notificações: gera avisos de prazo vencido / próximo de vencer."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from html import escape

from ..core import tipos_pendencia as tp
from ..core.enums import Classificacao, SituacaoPrazo
from ..core.regras import dias_para_prazo, formatar_data, situacao_prazo


@dataclass
class Notificacao:
    id: int
    pendencia_id: int | None
    tipo: str
    titulo: str
    mensagem: str
    data_ref: str
    criada_em: str
    lida: bool
    enviada_windows: bool
    enviada_email: bool
    torre_id: int | None = None


def _row(r) -> Notificacao:
    return Notificacao(id=r["id"], pendencia_id=r["pendencia_id"], tipo=r["tipo"],
                       titulo=r["titulo"], mensagem=r["mensagem"], data_ref=r["data_ref"],
                       criada_em=r["criada_em"], lida=bool(r["lida"]),
                       enviada_windows=bool(r["enviada_windows"]),
                       enviada_email=bool(r["enviada_email"]),
                       torre_id=r["torre_id"] if "torre_id" in r.keys() else None)


_SQL = "SELECT n.* FROM notificacoes n"


def descrever(p, dias: int) -> tuple[str, str]:
    cls = tp.rotulo(p.classificacao)
    if dias < 0:
        quando = f"vencida há {-dias} dia(s)"
    elif dias == 0:
        quando = "vence hoje"
    else:
        quando = f"vence em {dias} dia(s)"
    titulo = f"Torre {p.torre_identificacao} · {p.codigo} — {quando}"
    partes = [p.titulo, f"{cls}", f"Prazo: {formatar_data(p.data_prevista_resolucao)}"]
    if p.responsavel:
        partes.append(f"Responsável: {p.responsavel}")
    return titulo, " · ".join(partes)


class NotificacaoService:
    """Pendências vêm do banco compartilhado (cópia local); as notificações ficam no banco
    LOCAL de cada usuário — quem está em somente leitura também recebe e marca como lida."""

    def __init__(self, db_local, preferencias, pendencias_repo):
        self.db, self.prefs, self.pend = db_local, preferencias, pendencias_repo

    def preferencias(self) -> dict:
        return self.prefs.notificacoes()

    # ------------------------------------------------------------------ alertas
    def alertas_atuais(self, hoje: date | None = None):
        """Pendências abertas com prazo vencido ou próximo (calculado na hora)."""
        pref = self.preferencias()
        dias = int(pref.get("dias_antecedencia", 3))
        hoje = hoje or date.today()
        itens = []
        for p in self.pend.listar_todas():
            sit = situacao_prazo(p.data_prevista_resolucao, p.status, dias, hoje)
            if sit == SituacaoPrazo.VENCIDA and pref.get("avisar_vencidas", True):
                itens.append((p, sit))
            elif sit == SituacaoPrazo.A_VENCER and pref.get("avisar_a_vencer", True):
                itens.append((p, sit))
        itens.sort(key=lambda x: (x[0].data_prevista_resolucao or "", x[0].torre_identificacao))
        return itens

    def verificar(self, hoje: date | None = None) -> list[Notificacao]:
        """Cria registros para alertas ainda não avisados no intervalo de repetição.

        Retorna apenas as notificações NOVAS (para mostrar no Windows / enviar por e-mail).
        """
        hoje = hoje or date.today()
        repetir = max(1, int(self.preferencias().get("repetir_a_cada_dias", 1)))
        limite = (hoje - timedelta(days=repetir - 1)).isoformat()
        novas_ids = []
        with self.db.transacao():
            for p, sit in self.alertas_atuais(hoje):
                ja = self.db.scalar(
                    "SELECT 1 FROM notificacoes WHERE pendencia_id=? AND tipo=? AND data_ref>=?",
                    (p.id, sit.value, limite))
                if ja:
                    continue
                titulo, msg = descrever(p, dias_para_prazo(p.data_prevista_resolucao, hoje))
                cur = self.db.execute(
                    """INSERT OR IGNORE INTO notificacoes (pendencia_id, torre_id, tipo, titulo,
                       mensagem, data_ref) VALUES (?,?,?,?,?,?)""",
                    (p.id, p.torre_id, sit.value, titulo, msg, hoje.isoformat()))
                if cur.rowcount:
                    novas_ids.append(cur.lastrowid)
        if not novas_ids:
            return []
        marcadores = ",".join("?" * len(novas_ids))
        return [_row(r) for r in self.db.query(
            _SQL + f" WHERE n.id IN ({marcadores}) ORDER BY n.tipo DESC, n.id", novas_ids)]

    # ------------------------------------------------------------------ central
    def listar(self, somente_nao_lidas: bool = False, limite: int = 500) -> list[Notificacao]:
        sql = _SQL + (" WHERE n.lida = 0" if somente_nao_lidas else "")
        return [_row(r) for r in self.db.query(sql + " ORDER BY n.criada_em DESC, n.id DESC "
                                                     "LIMIT ?", (limite,))]

    def contar_nao_lidas(self) -> int:
        return self.db.scalar("SELECT COUNT(*) FROM notificacoes WHERE lida = 0") or 0

    def marcar_lida(self, nid: int, lida: bool = True) -> None:
        self.db.execute("UPDATE notificacoes SET lida=? WHERE id=?", (int(lida), nid))

    def marcar_todas_lidas(self) -> None:
        self.db.execute("UPDATE notificacoes SET lida=1 WHERE lida=0")

    def limpar_lidas(self) -> None:
        self.db.execute("DELETE FROM notificacoes WHERE lida=1")

    def marcar_enviadas(self, ids: list[int], canal: str) -> None:
        col = {"windows": "enviada_windows", "email": "enviada_email"}[canal]
        for i in ids:
            self.db.execute(f"UPDATE notificacoes SET {col}=1 WHERE id=?", (i,))

    # ------------------------------------------------------------------ textos
    @staticmethod
    def resumo_toast(novas: list[Notificacao]) -> tuple[str, str]:
        venc = sum(1 for n in novas if n.tipo == SituacaoPrazo.VENCIDA.value)
        prox = len(novas) - venc
        partes = []
        if venc:
            partes.append(f"{venc} vencida(s)")
        if prox:
            partes.append(f"{prox} perto do prazo")
        titulo = "Pendências: " + " e ".join(partes)
        if len(novas) == 1:
            return novas[0].titulo, novas[0].mensagem
        corpo = "\n".join(n.titulo for n in novas[:4])
        if len(novas) > 4:
            corpo += f"\n… e mais {len(novas) - 4}"
        return titulo, corpo

    @staticmethod
    def montar_email(novas: list[Notificacao], nome_lt: str = "") -> tuple[str, str]:
        """Retorna (texto, html) do e-mail de resumo."""
        grupos = [(SituacaoPrazo.VENCIDA.value, "Prazo de resolução VENCIDO", "#C62828"),
                  (SituacaoPrazo.A_VENCER.value, "Prazo de resolução PRÓXIMO", "#EF6C00")]
        texto = [f"Comissionamento LT{(' – ' + nome_lt) if nome_lt else ''}", ""]
        html = [f"<div style='font-family:Segoe UI,Arial,sans-serif;font-size:14px;color:#1E2329'>"
                f"<h2 style='color:#1F4E79;margin:0 0 4px'>Comissionamento LT"
                f"{(' – ' + escape(nome_lt)) if nome_lt else ''}</h2>"
                f"<p style='color:#5B6573;margin:0 0 16px'>Aviso automático de prazos de "
                f"pendências ({date.today().strftime('%d/%m/%Y')})</p>"]
        for tipo, rotulo, cor in grupos:
            itens = [n for n in novas if n.tipo == tipo]
            if not itens:
                continue
            texto += [f"{rotulo} ({len(itens)})"] + [f" - {n.titulo}: {n.mensagem}" for n in itens]
            texto.append("")
            html.append(f"<h3 style='color:{cor};margin:16px 0 6px'>{rotulo} ({len(itens)})</h3>"
                        "<table style='border-collapse:collapse;width:100%'>")
            for n in itens:
                html.append(f"<tr><td style='border-left:4px solid {cor};padding:6px 10px;"
                            f"border-bottom:1px solid #E3E7EC'><b>{escape(n.titulo)}</b><br>"
                            f"<span style='color:#5B6573'>{escape(n.mensagem)}</span></td></tr>")
            html.append("</table>")
        html.append("<p style='color:#9AA0A6;font-size:12px;margin-top:20px'>Enviado pelo "
                    "programa Comissionamento LT Simplificado.</p></div>")
        return "\n".join(texto), "".join(html)
