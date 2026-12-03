import html
import logging
import smtplib
from email.message import EmailMessage

from api.configuracoes import (
    APP_URL,
    SMTP_HOST,
    SMTP_PORT,
    SMTP_REMETENTE,
    SMTP_SENHA,
    SMTP_USUARIO,
)
from api.erros import EmailEnvioError

logger = logging.getLogger(__name__)


def enviar_email(
    destinatario: str,
    assunto: str,
    corpo_html: str,
    corpo_texto: str = "",
) -> None:
    mensagem = EmailMessage()
    mensagem["From"] = SMTP_REMETENTE or SMTP_USUARIO
    mensagem["To"] = destinatario
    mensagem["Subject"] = assunto
    if corpo_texto:
        mensagem.set_content(corpo_texto)
    else:
        mensagem.set_content(
            "IF Orbit — abra este email em um cliente com suporte a HTML."
        )
    mensagem.add_alternative(corpo_html, subtype="html")

    try:
        if SMTP_PORT == 465:
            with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30) as servidor:
                servidor.login(SMTP_USUARIO, SMTP_SENHA)
                servidor.send_message(mensagem)
        else:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as servidor:
                servidor.starttls()
                servidor.login(SMTP_USUARIO, SMTP_SENHA)
                servidor.send_message(mensagem)
    except Exception as exc:
        logger.exception(
            "Falha de SMTP ao enviar email de assunto %r para %s.",
            assunto,
            destinatario,
        )
        raise EmailEnvioError() from exc


def enviar_email_confirmacao(email: str, token: str) -> None:
    link = f"{APP_URL.rstrip('/')}/confirmar-email?token={token}"
    enviar_email(
        destinatario=email,
        assunto="Confirme seu email — IF Orbit",
        corpo_html=_montar_corpo_html(
            titulo="Confirme seu email",
            mensagem=(
                "Bem-vindo(a) ao IF Orbit! Clique no botão abaixo para "
                "confirmar seu email e ativar sua conta na plataforma "
                "da BraganTec."
            ),
            link=link,
            texto_botao="Confirmar email",
        ),
        corpo_texto=(
            "IF Orbit — Confirme seu email\n\n"
            "Bem-vindo(a) ao IF Orbit! Confirme seu email abrindo o link "
            "abaixo:\n\n"
            f"{link}\n\n"
            "O link expira em 24 horas."
        ),
    )


def enviar_email_recuperacao(email: str, token: str) -> None:
    link = f"{APP_URL.rstrip('/')}/redefinir-senha?token={token}"
    enviar_email(
        destinatario=email,
        assunto="Redefinição de senha — IF Orbit",
        corpo_html=_montar_corpo_html(
            titulo="Redefinição de senha",
            mensagem=(
                "Recebemos um pedido de redefinição de senha para sua "
                "conta no IF Orbit. Clique no botão abaixo para escolher "
                "uma nova senha."
            ),
            link=link,
            texto_botao="Redefinir senha",
        ),
        corpo_texto=(
            "IF Orbit — Redefinição de senha\n\n"
            "Recebemos um pedido de redefinição de senha. Abra o link "
            "abaixo para escolher uma nova senha:\n\n"
            f"{link}\n\n"
            "O link expira em 1 hora e pode ser usado apenas uma vez.\n\n"
            "Se você não pediu esta redefinição, ignore este email."
        ),
    )


def _montar_corpo_html(
    titulo: str, mensagem: str, link: str | None = None, texto_botao: str = ""
) -> str:
    bloco_botao = ""
    if link:
        bloco_botao = f"""
            <tr>
              <td align="center">
                <a href="{link}" style="display:inline-block;background-color:#39FF14;color:#0D0D0D;font-weight:bold;font-size:14px;padding:12px 28px;border-radius:8px;text-decoration:none;">{texto_botao}</a>
              </td>
            </tr>
            <tr>
              <td style="color:#555555;font-size:12px;line-height:18px;padding-top:24px;">
                Se o botão não funcionar, copie e cole este link no navegador:<br>
                <a href="{link}" style="color:#2ECC71;word-break:break-all;">{link}</a>
              </td>
            </tr>"""
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
  <body style="margin:0;padding:0;background-color:#0D0D0D;font-family:Arial,Helvetica,sans-serif;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background-color:#0D0D0D;padding:32px 16px;">
      <tr>
        <td align="center">
          <table role="presentation" width="480" cellpadding="0" cellspacing="0" style="background-color:#1A1A2E;border-radius:12px;padding:32px;">
            <tr>
              <td style="color:#F0F0F0;font-size:20px;font-weight:bold;padding-bottom:8px;">
                IF <span style="color:#39FF14;">Orbit</span>
              </td>
            </tr>
            <tr>
              <td style="color:#F0F0F0;font-size:18px;font-weight:bold;padding-bottom:16px;">{titulo}</td>
            </tr>
            <tr>
              <td style="color:#A0A0A0;font-size:14px;line-height:20px;padding-bottom:24px;">{mensagem}</td>
            </tr>{bloco_botao}
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>"""


def enviar_email_exclusao_projeto(
    destinatario: str, titulo_projeto: str, justificativa: str
) -> None:
    titulo_seguro = html.escape(titulo_projeto, quote=True)
    motivo_seguro = html.escape(justificativa, quote=True)
    enviar_email(
        destinatario=destinatario,
        assunto=f'Seu projeto "{titulo_projeto}" foi removido',
        corpo_html=_montar_corpo_html(
            titulo="Projeto removido",
            mensagem=(
                f'Seu projeto "{titulo_seguro}" foi removido por um '
                f"administrador da plataforma IF Orbit. "
                f"Motivo: {motivo_seguro}"
            ),
        ),
        corpo_texto=(
            f'IF Orbit — Seu projeto "{titulo_projeto}" foi removido '
            f"por um administrador da plataforma.\n\n"
            f"Motivo: {justificativa}"
        ),
    )
