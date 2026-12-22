"""Idempotently seed the initial Super Admin account and default platform subscription plans.

Reads credentials from environment variables (.env). Never hardcodes passwords or gym emails.
Run from backend/:
    uv run python -m app.scripts.seed_super_admin
"""
from decimal import Decimal

from app.core.config import get_settings
from app.core.db import Base, SessionLocal, engine
from app.core.security import hash_password, normalize_email, utc_now
from app.models import BillingCycle, SubscriptionPlan, User, UserRole


def seed() -> None:
    settings = get_settings()
    if not settings.SUPER_ADMIN_PASSWORD or "CHANGE_ME" in settings.SUPER_ADMIN_PASSWORD:
        raise RuntimeError(
            "Set SUPER_ADMIN_PASSWORD in your .env file to a strong password before running seed_super_admin."
        )

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        email = normalize_email(settings.SUPER_ADMIN_EMAIL)
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            if existing.role != UserRole.SUPER_ADMIN:
                raise RuntimeError(f"Email {email} already belongs to a non-Super-Admin account.")
            print(f"Super Admin already exists: {email}")
        else:
            db.add(
                User(
                    role=UserRole.SUPER_ADMIN,
                    gym_id=None,
                    email=email,
                    full_name=settings.SUPER_ADMIN_NAME,
                    password_hash=hash_password(settings.SUPER_ADMIN_PASSWORD),
                    is_active=True,
                    email_verified_at=utc_now(),
                )
            )
            print(f"Created Super Admin: {email}")

        default_plans = [
            {
                "name": "Free Trial",
                "description": "14-day onboarding trial for approved gyms.",
                "price_inr": Decimal("0.00"),
                "billing_cycle": BillingCycle.MONTHLY,
                "max_customers": 50,
                "features": {"qr_code": True, "whatsapp_alerts": True, "custom_branding": True},
            },
            {
                "name": "Starter",
                "description": "Ideal for single-location independent gyms.",
                "price_inr": Decimal("999.00"),
                "billing_cycle": BillingCycle.MONTHLY,
                "max_customers": 500,
                "features": {"qr_code": True, "whatsapp_alerts": True, "custom_branding": True, "reports": True},
            },
            {
                "name": "Growth",
                "description": "Unlimited leads, automated reminders, and priority onboarding.",
                "price_inr": Decimal("2499.00"),
                "billing_cycle": BillingCycle.QUARTERLY,
                "max_customers": None,
                "features": {
                    "qr_code": True,
                    "whatsapp_alerts": True,
                    "custom_branding": True,
                    "reports": True,
                    "renewal_reminders": True,
                },
            },
        ]
        for plan_data in default_plans:
            if not db.query(SubscriptionPlan).filter(SubscriptionPlan.name == plan_data["name"]).first():
                db.add(SubscriptionPlan(**plan_data))
                print(f"Created platform subscription plan: {plan_data['name']}")

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed()
