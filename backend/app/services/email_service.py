import logging
import smtplib
from email.message import EmailMessage
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger("gymflow.email")

# In-memory ring buffer used only in development/test mock mode so OTP & reset tests work cleanly.
_MOCK_OUTBOX: list[dict[str, Any]] = []


def get_mock_outbox() -> list[dict[str, Any]]:
    return list(_MOCK_OUTBOX)


def clear_mock_outbox() -> None:
    _MOCK_OUTBOX.clear()


def send_email(to_email: str, subject: str, html_body: str, text_body: str) -> dict[str, Any]:
    settings = get_settings()
    provider = settings.EMAIL_PROVIDER

    if provider == "mock":
        record = {
            "to": to_email,
            "subject": subject,
            "text": text_body,
            "html": html_body,
            "provider": "mock",
        }
        _MOCK_OUTBOX.append(record)
        if len(_MOCK_OUTBOX) > 100:
            _MOCK_OUTBOX.pop(0)
        logger.info("[MOCK EMAIL] To=%s | Subject=%s | Body=%s", to_email, subject, text_body)
        return {"sent": True, "provider": "mock"}

    if provider == "smtp":
        if not settings.SMTP_HOST:
            logger.error("SMTP_HOST is not configured.")
            return {"sent": False, "provider": "smtp", "error": "SMTP_HOST not configured"}
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.EMAIL_FROM
        msg["To"] = to_email
        msg.set_content(text_body)
        msg.add_alternative(html_body, subtype="html")
        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                if settings.SMTP_USERNAME:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
            return {"sent": True, "provider": "smtp"}
        except Exception as exc:
            logger.exception("SMTP delivery failed")
            return {"sent": False, "provider": "smtp", "error": str(exc)}

    if provider == "resend":
        if not settings.RESEND_API_KEY:
            logger.error("RESEND_API_KEY is not configured.")
            return {"sent": False, "provider": "resend", "error": "RESEND_API_KEY not configured"}
        try:
            resp = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
                json={
                    "from": settings.EMAIL_FROM,
                    "to": [to_email],
                    "subject": subject,
                    "html": html_body,
                    "text": text_body,
                },
                timeout=15.0,
            )
            if resp.status_code >= 400:
                logger.error("Resend error %s: %s", resp.status_code, resp.text)
                return {"sent": False, "provider": "resend", "error": resp.text}
            return {"sent": True, "provider": "resend", "id": resp.json().get("id")}
        except Exception as exc:
            logger.exception("Resend delivery failed")
            return {"sent": False, "provider": "resend", "error": str(exc)}

    return {"sent": False, "provider": provider, "error": "Unsupported email provider"}


def send_gym_otp_email(to_email: str, gym_name: str, otp_code: str, expire_minutes: int) -> dict[str, Any]:
    subject = f"{otp_code} is your GymFlow verification code"
    text_body = (
        f"Hello {gym_name},\n\n"
        f"Your GymFlow email verification code is: {otp_code}\n"
        f"This code expires in {expire_minutes} minutes.\n\n"
        f"If you did not request this, you can safely ignore this email."
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:28px;border:1px solid #e2e8f0;border-radius:12px;">
      <h2 style="margin:0 0 12px;color:#0f172a;">Verify your gym email</h2>
      <p style="color:#475569;margin:0 0 20px;">Use the code below to verify ownership of <strong>{to_email}</strong> for <strong>{gym_name}</strong>.</p>
      <div style="font-size:32px;font-weight:700;letter-spacing:8px;text-align:center;background:#f8fafc;color:#0f172a;padding:18px;border-radius:8px;border:1px solid #cbd5e1;">
        {otp_code}
      </div>
      <p style="color:#64748b;font-size:13px;margin:18px 0 0;">This code expires in {expire_minutes} minutes. Never share it with anyone.</p>
    </div>
    """
    return send_email(to_email, subject, html_body, text_body)


def send_gym_approved_email(to_email: str, gym_name: str, gym_code: str, register_url: str) -> dict[str, Any]:
    subject = f"Welcome to GymFlow — {gym_name} is approved!"
    text_body = (
        f"Congratulations {gym_name}!\n\n"
        f"Your GymFlow access request has been approved (Gym ID: {gym_code}).\n"
        f"Complete your account setup and email verification here:\n{register_url}\n"
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:28px;border:1px solid #e2e8f0;border-radius:12px;">
      <h2 style="margin:0 0 12px;color:#0f172a;">Your gym has been approved</h2>
      <p style="color:#475569;"><strong>{gym_name}</strong> (ID: <code>{gym_code}</code>) is now approved to join GymFlow.</p>
      <p style="margin:24px 0;">
        <a href="{register_url}" style="background:#0f172a;color:#ffffff;text-decoration:none;padding:12px 20px;border-radius:8px;font-weight:600;display:inline-block;">
          Complete Gym Registration
        </a>
      </p>
      <p style="color:#64748b;font-size:13px;">For security, you will verify ownership of {to_email} with a one-time code before setting your password.</p>
    </div>
    """
    return send_email(to_email, subject, html_body, text_body)


def send_password_reset_email(to_email: str, reset_url: str, expire_minutes: int) -> dict[str, Any]:
    subject = "Reset your GymFlow password"
    text_body = (
        f"We received a request to reset your GymFlow password.\n"
        f"Use this link within {expire_minutes} minutes:\n{reset_url}\n\n"
        f"If you did not request this, ignore this email."
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:28px;border:1px solid #e2e8f0;border-radius:12px;">
      <h2 style="margin:0 0 12px;color:#0f172a;">Reset your password</h2>
      <p style="color:#475569;">Click the button below within {expire_minutes} minutes to set a new password for your GymFlow account.</p>
      <p style="margin:24px 0;">
        <a href="{reset_url}" style="background:#2563eb;color:#ffffff;text-decoration:none;padding:12px 20px;border-radius:8px;font-weight:600;display:inline-block;">
          Reset Password
        </a>
      </p>
      <p style="color:#64748b;font-size:13px;">If you did not request a password reset, you can safely ignore this message.</p>
    </div>
    """
    return send_email(to_email, subject, html_body, text_body)
