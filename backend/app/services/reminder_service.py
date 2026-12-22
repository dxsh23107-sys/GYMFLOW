from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import utc_now
from app.models import (
    Customer,
    CustomerMembership,
    Gym,
    MembershipStatus,
    ReminderStatus,
    ReminderType,
    RenewalReminder,
    WhatsAppDeliveryStatus,
)
from app.services.whatsapp_service import send_renewal_reminder_message


def today_in_app_tz() -> date:
    tz = ZoneInfo(get_settings().APP_TIMEZONE)
    return datetime.now(tz).date()


_REMINDER_OFFSETS: list[tuple[int, ReminderType, str]] = [
    (7, ReminderType.DAYS_7, "in 7 days"),
    (3, ReminderType.DAYS_3, "in 3 days"),
    (0, ReminderType.ON_EXPIRY, "today"),
]


def run_renewal_reminders(db: Session, *, gym_id: str | None = None, as_of_date: date | None = None) -> dict:
    """Idempotently dispatch 7-day, 3-day, and expiry-day reminders. Duplicate sends prevented by DB unique key."""
    today = as_of_date or today_in_app_tz()
    summary = {"as_of": today.isoformat(), "checked": 0, "sent": 0, "skipped": 0, "failed": 0, "already_processed": 0}

    for offset_days, reminder_type, label in _REMINDER_OFFSETS:
        target_expiry = date.fromordinal(today.toordinal() + offset_days)
        query = db.query(CustomerMembership).filter(
            CustomerMembership.status == MembershipStatus.ACTIVE,
            CustomerMembership.expiry_date == target_expiry,
        )
        if gym_id:
            query = query.filter(CustomerMembership.gym_id == gym_id)

        memberships = query.all()
        for membership in memberships:
            summary["checked"] += 1
            existing = (
                db.query(RenewalReminder)
                .filter(
                    RenewalReminder.customer_membership_id == membership.id,
                    RenewalReminder.reminder_type == reminder_type,
                )
                .first()
            )
            if existing:
                summary["already_processed"] += 1
                continue

            gym = db.query(Gym).filter(Gym.id == membership.gym_id).first()
            customer = db.query(Customer).filter(Customer.id == membership.customer_id).first()
            if not gym or not customer:
                continue

            wa_log = send_renewal_reminder_message(
                db,
                gym=gym,
                customer=customer,
                plan_name=membership.plan_name_snapshot,
                expiry_date_str=membership.expiry_date.strftime("%d %b %Y"),
                days_label=label,
            )

            if wa_log.status in (WhatsAppDeliveryStatus.SENT, WhatsAppDeliveryStatus.DELIVERED):
                rem_status = ReminderStatus.SENT
                summary["sent"] += 1
            elif wa_log.status == WhatsAppDeliveryStatus.SKIPPED_NO_CONSENT:
                rem_status = ReminderStatus.SKIPPED
                summary["skipped"] += 1
            else:
                rem_status = ReminderStatus.FAILED
                summary["failed"] += 1

            db.add(
                RenewalReminder(
                    gym_id=gym.id,
                    customer_membership_id=membership.id,
                    reminder_type=reminder_type,
                    scheduled_for=today,
                    sent_at=utc_now() if rem_status == ReminderStatus.SENT else None,
                    status=rem_status,
                    whatsapp_log_id=wa_log.id,
                )
            )
    db.commit()
    return summary
