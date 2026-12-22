import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["APP_ENV"] = "test"
os.environ["EMAIL_PROVIDER"] = "mock"
os.environ["WHATSAPP_PROVIDER"] = "mock"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-pytest-at-least-32-characters-long"
os.environ["OTP_RESEND_COOLDOWN_SECONDS"] = "0"
TEST_DB_PATH = BACKEND_DIR / "test_gymflow.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"

from app.core.config import get_settings
from app.core.db import Base, SessionLocal, engine
from app.core.rate_limit import rate_limiter
from app.core.security import hash_password, utc_now
from app.main import create_app
from app.models import BillingCycle, SubscriptionPlan, User, UserRole
from app.services.email_service import clear_mock_outbox


def _reset_test_db() -> None:
    if engine.dialect.name == "sqlite":
        engine.dispose()
        db_file = BACKEND_DIR / "test_gymflow.db"
        if db_file.exists():
            db_file.unlink()
        Base.metadata.create_all(bind=engine)
    else:
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)


@pytest.fixture()
def test_env(tmp_path):
    get_settings.cache_clear()
    settings = get_settings()
    settings.UPLOAD_DIR = str(tmp_path / "uploads")

    _reset_test_db()
    rate_limiter.reset()
    clear_mock_outbox()

    db = SessionLocal()
    try:
        db.add(
            User(
                role=UserRole.SUPER_ADMIN,
                gym_id=None,
                email="owner@gymflow.in",
                full_name="Platform Owner",
                password_hash=hash_password("SuperPass123"),
                is_active=True,
                email_verified_at=utc_now(),
            )
        )
        db.add(
            SubscriptionPlan(
                name="Starter",
                price_inr=999,
                billing_cycle=BillingCycle.MONTHLY,
                max_customers=500,
                is_active=True,
            )
        )
        db.commit()
    finally:
        db.close()

    app = create_app()
    yield app

    engine.dispose()
    db_file = BACKEND_DIR / "test_gymflow.db"
    if db_file.exists():
        try:
            db_file.unlink()
        except OSError:
            pass


@pytest.fixture()
def client(test_env):
    with TestClient(test_env) as c:
        yield c
