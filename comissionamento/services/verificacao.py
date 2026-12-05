"""Rotina única de verificação de prazos (usada pelo programa e pelo agente da bandeja)."""
from __future__ import annotations

from typing import Callable

from . import email_service, segredos


def executar_verificacao(ctx, senha_protegida: str | None = None,
                         mostrar_windows: Callable[[str, str], None] | None = None,
                         hoje=None) -> tuple[list, str | None]:
    """Gera as notificações novas, mostra no Windows e envia o e-mail.

    Retorna (novas_notificacoes, mensagem_de_erro_do_email_ou_None).
    """
    pref = ctx.notificacoes.preferencias()
    if senha_protegida is None:
        senha_protegida = ctx.preferencias.senha_protegida()
    novas = ctx.notificacoes.verificar(hoje)
    erro_email = None
    if not novas:
        return novas, None
    ids = [n.id for n in novas]
    if pref.get("windows") and mostrar_windows:
        titulo, corpo = ctx.notificacoes.resumo_toast(novas)
        try:
            mostrar_windows(titulo, corpo)
            ctx.notificacoes.marcar_enviadas(ids, "windows")
        except Exception:
            pass
    if pref.get("email"):
        cfg = ctx.preferencias.email()
        nome_lt = (ctx.config.obter("projeto") or {}).get("nome_lt", "")
        texto, html = ctx.notificacoes.montar_email(novas, nome_lt)
        try:
            email_service.enviar(cfg, segredos.revelar(senha_protegida),
                                 cfg.get("assunto") or "Pendências", texto, html)
            ctx.notificacoes.marcar_enviadas(ids, "email")
        except Exception as e:  # noqa: BLE001
            erro_email = str(e)
    return novas, erro_email
