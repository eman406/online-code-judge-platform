import html
import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import quote

from app.core.config import settings

logger = logging.getLogger(__name__)


def send_email(
    *,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str | None = None,
) -> bool:
    """Send an email via configured SMTP server (Mailpit in local dev)."""
    if not settings.EMAIL_ENABLED:
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
    message["To"] = to_email
    message.set_content(text_body)
    if html_body:
        message.add_alternative(html_body, subtype="html")

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=5) as smtp:
            if settings.SMTP_USE_TLS:
                smtp.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(message)
        return True
    except (OSError, smtplib.SMTPException) as exc:
        logger.warning("Email delivery failed (%s)", type(exc).__name__)
        return False


def send_verification_email(*, to_email: str, full_name: str, raw_token: str) -> bool:
    """Send an account verification link containing a single-use token."""
    encoded_token = quote(raw_token, safe="")
    verify_url = f"{settings.FRONTEND_URL.rstrip('/')}/verify-email?token={encoded_token}"
    safe_name = html.escape(full_name, quote=True)
    subject = f"{settings.APP_NAME} \u2014 Verify your email"
    text_body = (
        f"Hi {full_name},\n\n"
        "Please verify your email address using the link below:\n"
        f"{verify_url}\n\n"
        f"This token expires in {settings.EMAIL_VERIFICATION_EXPIRE_HOURS} hours.\n"
    )
    html_body = (
        f"<p>Hi {safe_name},</p>"
        "<p>Please verify your email address by clicking the link below:</p>"
        f'<p><a href="{verify_url}">Verify Email Address</a></p>'
        f"<p>This token expires in {settings.EMAIL_VERIFICATION_EXPIRE_HOURS} hours.</p>"
    )
    return send_email(
        to_email=to_email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )


def send_password_reset_email(
    *, to_email: str, full_name: str, raw_token: str
) -> bool:
    """Send a password reset link containing a short-lived single-use token."""
    encoded_token = quote(raw_token, safe="")
    reset_url = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={encoded_token}"
    safe_name = html.escape(full_name, quote=True)
    subject = f"{settings.APP_NAME} \u2014 Password Reset"
    text_body = (
        f"Hi {full_name},\n\n"
        "A password reset was requested for your account. Use the link below:\n"
        f"{reset_url}\n\n"
        f"This token expires in {settings.PASSWORD_RESET_EXPIRE_MINUTES} minutes.\n"
        "If you did not request this, you can safely ignore this email.\n"
    )
    html_body = (
        f"<p>Hi {safe_name},</p>"
        "<p>A password reset was requested for your account:</p>"
        f'<p><a href="{reset_url}">Reset Password</a></p>'
        f"<p>This token expires in {settings.PASSWORD_RESET_EXPIRE_MINUTES} minutes.</p>"
        "<p>If you did not request this, you can safely ignore this email.</p>"
    )
    return send_email(
        to_email=to_email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )


def send_submission_notification_email(
    *,
    to_email: str,
    full_name: str,
    problem_title: str,
    verdict: str,
    score: float,
    max_score: float,
) -> bool:
    """Send a submission result summary notification without exposing hidden tests."""
    safe_name = html.escape(full_name, quote=True)
    safe_title = html.escape(problem_title, quote=True)
    subject = f"{settings.APP_NAME} \u2014 Submission Graded: {problem_title}"
    text_body = (
        f"Hi {full_name},\n\n"
        f"Your submission for '{problem_title}' has been evaluated.\n"
        f"Verdict: {verdict}\n"
        f"Score: {score:.2f} / {max_score:.2f}\n"
    )
    html_body = (
        f"<p>Hi {safe_name},</p>"
        f"<p>Your submission for <strong>{safe_title}</strong> has been evaluated.</p>"
        f"<p>Verdict: <strong>{html.escape(verdict, quote=True)}</strong><br>"
        f"Score: {score:.2f} / {max_score:.2f}</p>"
    )
    return send_email(
        to_email=to_email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )
