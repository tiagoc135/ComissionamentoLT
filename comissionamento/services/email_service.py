"""Envio de e-mail via SMTP (Office 365, Gmail, servidor da empresa…)."""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from .erros import ErroValidacao

PRESETS = {
    "Microsoft 365 / Outlook": ("smtp.office365.com", 587, "STARTTLS"),
    "Gmail / Google Workspace": ("smtp.gmail.com", 587, "STARTTLS"),
    "Outro (servidor da empresa)": ("", 587, "STARTTLS"),
}


def _destinatarios(cfg: dict) -> list[str]:
    dest = cfg.get("destinatarios") or []
    if isinstance(dest, str):
        dest = [d for d in dest.replace(";", ",").split(",")]
    return [d.strip() for d in dest if d and d.strip()]


def validar_config(cfg: dict) -> None:
    if not (cfg.get("servidor") or "").strip():
        raise ErroValidacao("Informe o servidor SMTP.")
    if not (cfg.get("remetente") or cfg.get("usuario") or "").strip():
        raise ErroValidacao("Informe o e-mail remetente.")
    if not _destinatarios(cfg):
        raise ErroValidacao("Informe pelo menos um destinatário.")


def enviar(cfg: dict, senha: str, assunto: str, texto: str, html: str | None = None,
           timeout: int = 20) -> None:
    validar_config(cfg)
    remetente = (cfg.get("remetente") or cfg.get("usuario")).strip()
    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = remetente
    msg["To"] = ", ".join(_destinatarios(cfg))
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="comissionamento-lt")
    msg.set_content(texto)
    if html:
        msg.add_alternative(html, subtype="html")

    servidor, porta = cfg["servidor"].strip(), int(cfg.get("porta") or 587)
    seguranca = (cfg.get("seguranca") or "STARTTLS").upper()
    contexto = ssl.create_default_context()
    if seguranca == "SSL":
        smtp = smtplib.SMTP_SSL(servidor, porta, timeout=timeout, context=contexto)
    else:
        smtp = smtplib.SMTP(servidor, porta, timeout=timeout)
    try:
        smtp.ehlo()
        if seguranca == "STARTTLS":
            smtp.starttls(context=contexto)
            smtp.ehlo()
        usuario = (cfg.get("usuario") or "").strip()
        if usuario:
            smtp.login(usuario, senha)
        smtp.send_message(msg)
    finally:
        try:
            smtp.quit()
        except Exception:
            pass
