"""CLI entry point for scheduled daily renewal reminders (7d / 3d / on expiry).

Run from backend/:
    uv run python -m app.scripts.run_reminders
"""
from app.core.db import SessionLocal
from app.services.reminder_service import run_renewal_reminders


def main() -> None:
    db = SessionLocal()
    try:
        result = run_renewal_reminders(db)
        print(f"Renewal reminder run completed: {result}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
