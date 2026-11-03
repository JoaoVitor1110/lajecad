"""Envio de e-mail por SMTP (qualquer provedor: Gmail, Outlook, Brevo, Amazon SES, Zoho...)."""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import make_msgid

from . import config
from .config import APP_NAME, CONVITE_DIAS, REDEFINICAO_HORAS

log = logging.getLogger(__name__)


class ErroEmail(RuntimeError):
    pass


def ativo() -> bool:
    return bool(config.SMTP_HOST and config.SMTP_REMETENTE)


def esqueci_disponivel() -> bool:
    """O "esqueci minha senha" só manda link com APP_URL: sem ele o link usaria o endereço do pedido, que quem
    pede escolhe (o e-mail da vítima apontaria para o site do atacante, com o token junto)."""
    return ativo() and bool(config.APP_URL)


def _entregar(msg: EmailMessage) -> None:
    contexto = ssl.create_default_context()
    if config.SMTP_PORT == 465:
        servidor = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=20, context=contexto)
    else:
        servidor = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20)
    with servidor as s:
        if config.SMTP_PORT != 465 and config.SMTP_TLS:
            s.starttls(context=contexto)
        if config.SMTP_USUARIO:
            s.login(config.SMTP_USUARIO, config.SMTP_SENHA)
        s.send_message(msg)


def enviar(para: str, assunto: str, texto: str) -> None:
    if not ativo():
        raise ErroEmail("Envio de e-mail não configurado (SMTP_HOST e SMTP_REMETENTE).")
    msg = EmailMessage()
    msg["From"] = config.SMTP_REMETENTE
    msg["To"] = para
    msg["Subject"] = assunto
    msg["Message-ID"] = make_msgid(domain=config.SMTP_REMETENTE.rsplit("@", 1)[-1].strip("> ") or None)
    msg.set_content(texto)
    try:
        _entregar(msg)
    except (OSError, smtplib.SMTPException) as exc:
        raise ErroEmail(f"Falha ao enviar o e-mail: {exc}") from exc


def link_senha(base_url: str, token: str) -> str:
    return f"{(config.APP_URL or base_url).rstrip('/')}/definir-senha?token={token}"


def enviar_link(nome: str, para: str, tipo: str, link: str, fabrica: str | None = None) -> bool:
    """Manda o convite ou o link de nova senha. Devolve se foi; se falhar, o link continua aparecendo na tela."""
    if not ativo():
        return False
    if tipo == "convite":
        assunto = f"Convite para o {APP_NAME}" + (f" - {fabrica}" if fabrica else "")
        texto = (f"Olá, {nome}!\n\nVocê foi convidado para usar o {APP_NAME}"
                 + (f" na {fabrica}" if fabrica else "") + ".\n\n"
                 f"Crie sua senha neste link (vale {CONVITE_DIAS} dias e só pode ser usado uma vez):\n{link}\n")
    else:
        assunto = f"Nova senha do {APP_NAME}"
        texto = (f"Olá, {nome}!\n\nRecebemos um pedido para criar uma nova senha no {APP_NAME}.\n\n"
                 f"Use este link (vale {REDEFINICAO_HORAS} horas e só pode ser usado uma vez):\n{link}\n\n"
                 "Se não foi você, ignore este e-mail: sua senha atual continua valendo.\n")
    try:
        enviar(para, assunto, texto)
        return True
    except ErroEmail:
        log.exception("Não foi possível enviar o e-mail para %s", para)
        return False
