import logging
import re
import uuid
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.models import (
    Customer,
    Gym,
    GymWhatsAppConfig,
    WhatsAppDeliveryStatus,
    WhatsAppLog,
    WhatsAppMessageType,
)

logger = logging.getLogger("gymflow.whatsapp")


def normalize_e164(phone: str, default_country_code: str = "91") -> str:
    digits = re.sub(r"\D+", "", phone or "")
    if not digits:
        return ""
    if len(digits) == 10:
        return f"+{default_country_code}{digits}"
    return f"+{digits}"


def _send_via_cloud_api(
    *,
    phone_number_id: str,
    access_token: str,
    recipient_e164: str,
    template_name: str,
    body_params: list[str],
    language_code: str = "en_US",
) -> tuple[WhatsAppDeliveryStatus, str | None, str | None, dict[str, Any]]:
    settings = get_settings()
    to_digits = recipient_e164.lstrip("+")
    payload = {
        "messaging_product": "whatsapp",
        "to": to_digits,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language_code},
            "components": [
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": str(p)[:250]} for p in body_params],
                }
            ],
        },
    }

    if settings.WHATSAPP_PROVIDER == "mock":
        fake_id = f"wamid.mock.{uuid.uuid4().hex[:16]}"
        logger.info("[MOCK WHATSAPP] To=%s | Template=%s | Params=%s", recipient_e164, template_name, body_params)
        return WhatsAppDeliveryStatus.SENT, fake_id, None, payload

    url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{phone_number_id}/messages"
    try:
        resp = httpx.post(
            url,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=15.0,
        )
        data = resp.json() if resp.content else {}
        if resp.status_code >= 400:
            err = data.get("error", {}).get("message", resp.text)
            logger.error("WhatsApp Cloud API error %s: %s", resp.status_code, err)
            return WhatsAppDeliveryStatus.FAILED, None, err, payload
        messages = data.get("messages") or []
        msg_id = messages[0].get("id") if messages else None
        return WhatsAppDeliveryStatus.SENT, msg_id, None, payload
    except Exception as exc:
        logger.exception("WhatsApp Cloud API call failed")
        return WhatsAppDeliveryStatus.FAILED, None, str(exc), payload


def _resolve_credentials(config: GymWhatsAppConfig | None) -> tuple[str | None, str | None]:
    settings = get_settings()
    phone_id = (config.phone_number_id if config else None) or settings.WHATSAPP_DEFAULT_PHONE_NUMBER_ID
    token = (
        decrypt_secret(config.encrypted_access_token) if config and config.encrypted_access_token else None
    ) or settings.WHATSAPP_DEFAULT_ACCESS_TOKEN
    if settings.WHATSAPP_PROVIDER == "mock":
        return phone_id or "mock-phone-id", token or "mock-token"
    return phone_id, token


def send_admin_new_registration_alert(
    db: Session,
    *,
    gym: Gym,
    customer: Customer,
    plan_name: str,
) -> WhatsAppLog | None:
    config = db.query(GymWhatsAppConfig).filter(GymWhatsAppConfig.gym_id == gym.id).first()
    if not config or not config.is_enabled or not config.owner_phone_e164:
        return None

    recipient = normalize_e164(config.owner_phone_e164)
    phone_id, token = _resolve_credentials(config)
    formatted_text = (
        f"NEW GYM REGISTRATION\n"
        f"Gym: {gym.name}\n"
        f"Customer: {customer.full_name}\n"
        f"Mobile: {customer.mobile_number}\n"
        f"Goal: {customer.fitness_goal.value.replace('_', ' ').title()}\n"
        f"Timing: {customer.preferred_workout_time}\n"
        f"Membership: {plan_name}\n"
        f"ID: {customer.registration_code}\n"
        f"Status: New Enquiry"
    )
    if not phone_id or not token:
        log = WhatsAppLog(
            gym_id=gym.id,
            customer_id=customer.id,
            message_type=WhatsAppMessageType.ADMIN_NEW_REG,
            recipient_e164=recipient,
            template_name=config.admin_alert_template_name,
            status=WhatsAppDeliveryStatus.FAILED,
            error_message="WhatsApp Cloud API credentials are not configured.",
            payload_json={"preview": formatted_text},
        )
        db.add(log)
        return log

    status, msg_id, error, payload = _send_via_cloud_api(
        phone_number_id=phone_id,
        access_token=token,
        recipient_e164=recipient,
        template_name=config.admin_alert_template_name,
        body_params=[
            gym.name,
            customer.full_name,
            customer.mobile_number,
            customer.fitness_goal.value.replace("_", " ").title(),
            customer.preferred_workout_time,
            plan_name,
            customer.registration_code,
        ],
    )
    payload["preview"] = formatted_text
    log = WhatsAppLog(
        gym_id=gym.id,
        customer_id=customer.id,
        message_type=WhatsAppMessageType.ADMIN_NEW_REG,
        recipient_e164=recipient,
        template_name=config.admin_alert_template_name,
        provider_message_id=msg_id,
        status=status,
        error_message=error,
        payload_json=payload,
    )
    db.add(log)
    return log


def send_customer_confirmation(
    db: Session,
    *,
    gym: Gym,
    customer: Customer,
    plan_name: str,
) -> WhatsAppLog | None:
    config = db.query(GymWhatsAppConfig).filter(GymWhatsAppConfig.gym_id == gym.id).first()
    if not config or not config.is_enabled or not config.send_customer_confirmation:
        return None

    recipient = normalize_e164(customer.mobile_number)
    if not customer.whatsapp_opt_in:
        log = WhatsAppLog(
            gym_id=gym.id,
            customer_id=customer.id,
            message_type=WhatsAppMessageType.CUSTOMER_CONFIRMATION,
            recipient_e164=recipient,
            template_name=config.customer_welcome_template_name,
            status=WhatsAppDeliveryStatus.SKIPPED_NO_CONSENT,
            error_message="Customer did not opt in to WhatsApp updates.",
        )
        db.add(log)
        return log

    phone_id, token = _resolve_credentials(config)
    preview = (
        f"Hi {customer.full_name}, thank you for registering at {gym.name}! "
        f"Your Registration ID is {customer.registration_code} ({plan_name})."
    )
    if not phone_id or not token:
        log = WhatsAppLog(
            gym_id=gym.id,
            customer_id=customer.id,
            message_type=WhatsAppMessageType.CUSTOMER_CONFIRMATION,
            recipient_e164=recipient,
            template_name=config.customer_welcome_template_name,
            status=WhatsAppDeliveryStatus.FAILED,
            error_message="WhatsApp Cloud API credentials are not configured.",
            payload_json={"preview": preview},
        )
        db.add(log)
        return log

    status, msg_id, error, payload = _send_via_cloud_api(
        phone_number_id=phone_id,
        access_token=token,
        recipient_e164=recipient,
        template_name=config.customer_welcome_template_name,
        body_params=[customer.full_name, gym.name, customer.registration_code, plan_name],
    )
    payload["preview"] = preview
    log = WhatsAppLog(
        gym_id=gym.id,
        customer_id=customer.id,
        message_type=WhatsAppMessageType.CUSTOMER_CONFIRMATION,
        recipient_e164=recipient,
        template_name=config.customer_welcome_template_name,
        provider_message_id=msg_id,
        status=status,
        error_message=error,
        payload_json=payload,
    )
    db.add(log)
    return log


def send_renewal_reminder_message(
    db: Session,
    *,
    gym: Gym,
    customer: Customer,
    plan_name: str,
    expiry_date_str: str,
    days_label: str,
) -> WhatsAppLog:
    config = db.query(GymWhatsAppConfig).filter(GymWhatsAppConfig.gym_id == gym.id).first()
    recipient = normalize_e164(customer.mobile_number)
    template_name = config.reminder_template_name if config else "gymflow_membership_reminder"

    if not config or not config.is_enabled:
        log = WhatsAppLog(
            gym_id=gym.id,
            customer_id=customer.id,
            message_type=WhatsAppMessageType.RENEWAL_REMINDER,
            recipient_e164=recipient,
            template_name=template_name,
            status=WhatsAppDeliveryStatus.FAILED,
            error_message="WhatsApp notifications are disabled for this gym.",
        )
        db.add(log)
        db.flush()
        return log

    if not customer.whatsapp_opt_in:
        log = WhatsAppLog(
            gym_id=gym.id,
            customer_id=customer.id,
            message_type=WhatsAppMessageType.RENEWAL_REMINDER,
            recipient_e164=recipient,
            template_name=template_name,
            status=WhatsAppDeliveryStatus.SKIPPED_NO_CONSENT,
            error_message="Customer did not opt in to WhatsApp reminders.",
        )
        db.add(log)
        db.flush()
        return log

    phone_id, token = _resolve_credentials(config)
    preview = (
        f"Hi {customer.full_name}, your {plan_name} membership at {gym.name} "
        f"expires {days_label} ({expiry_date_str}). Visit the desk to renew!"
    )
    if not phone_id or not token:
        log = WhatsAppLog(
            gym_id=gym.id,
            customer_id=customer.id,
            message_type=WhatsAppMessageType.RENEWAL_REMINDER,
            recipient_e164=recipient,
            template_name=template_name,
            status=WhatsAppDeliveryStatus.FAILED,
            error_message="WhatsApp Cloud API credentials are not configured.",
            payload_json={"preview": preview},
        )
        db.add(log)
        db.flush()
        return log

    status, msg_id, error, payload = _send_via_cloud_api(
        phone_number_id=phone_id,
        access_token=token,
        recipient_e164=recipient,
        template_name=template_name,
        body_params=[customer.full_name, plan_name, gym.name, days_label, expiry_date_str],
    )
    payload["preview"] = preview
    log = WhatsAppLog(
        gym_id=gym.id,
        customer_id=customer.id,
        message_type=WhatsAppMessageType.RENEWAL_REMINDER,
        recipient_e164=recipient,
        template_name=template_name,
        provider_message_id=msg_id,
        status=status,
        error_message=error,
        payload_json=payload,
    )
    db.add(log)
    db.flush()
    return log
