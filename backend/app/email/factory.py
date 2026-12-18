"""Build the configured mailer: console in dev, Gmail SMTP for real, always behind the daily cap."""

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.email.quota import EmailQuotaRepository
from app.email.sender import ConsoleSender, EmailSender, EmailSendFailed, Mailer, SmtpSender


def build_mailer(session: Session) -> Mailer:
    settings = get_settings()
    if settings.email_provider == "smtp":
        if not (settings.smtp_user and settings.smtp_password):
            raise EmailSendFailed("Email isn't set up on this server (SMTP_USER/SMTP_PASSWORD).")
        sender: EmailSender = SmtpSender(
            host=settings.smtp_host,
            port=settings.smtp_port,
            user=settings.smtp_user,
            password=settings.smtp_password,
            sender=settings.email_from or f"Sanchara <{settings.smtp_user}>",
        )
    else:
        sender = ConsoleSender()
    return Mailer(
        sender,
        EmailQuotaRepository(session),
        cap=settings.email_daily_cap,
        code_share=settings.email_code_share,
        commit=session.commit,
    )
