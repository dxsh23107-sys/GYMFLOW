# GymFlow — Smart Gym Registration & Management SaaS Platform

GymFlow is a secure, multi-tenant gym registration and customer management platform built with **FastAPI + SQLAlchemy 2.0 + PostgreSQL** and **React + TypeScript + Tailwind CSS**.

## Key Features
- **Two isolated roles:** `SUPER_ADMIN` (platform owner, seeded only via CLI) and `GYM_ADMIN` (scoped strictly to one gym).
- **Email-based gym verification:** Approved emails stored in the database (never hardcoded). Supports all states (`APPROVED`, `PENDING`, `REGISTERED`, `NOT_FOUND`, `REVOKED`), 6-digit OTP verification, expiry, attempt limits, and rate limiting.
- **Request Access workflow:** Unapproved gyms submit requests saved as `PENDING`; Super Admin approves/rejects and triggers onboarding email instructions.
- **Custom branded registration pages:** Dynamic `/gym/:slug` with logo, cover banner, custom colors, membership plans, active date-window offers, and WhatsApp opt-in.
- **Print-ready QR codes:** High-resolution PNG and SVG QR code downloads per gym.
- **Customer CRM, Memberships & Payments:** Full status pipeline, repeat-enquiry flagging, Cash / UPI / Online payment ledger, and CSV export.
- **Official WhatsApp Business Cloud API:** Per-gym encrypted configuration, template messages, consent gating, and sandbox/mock mode for local development.
- **Idempotent Renewal Reminders:** 7-day, 3-day, and expiry-day reminders protected against duplicates via a database unique constraint.

---

## Quick Start (Windows PowerShell)

### 1. Configure Environment
```powershell
Copy-Item .env.example .env
# Edit .env and set JWT_SECRET_KEY and SUPER_ADMIN_PASSWORD
```

### 2. Backend Setup (Python 3.12 via `uv`)
```powershell
Set-Location backend
uv sync --extra dev --python 3.12
uv run python -m app.scripts.seed_super_admin
uv run uvicorn app.main:app --reload --port 8000
```
- API Docs (dev): `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

### 3. Run Automated Tests
```powershell
Set-Location backend
uv run pytest -v
```

### 4. Database Migrations (PostgreSQL / Alembic)
Update `DATABASE_URL` in `.env` to your PostgreSQL connection string (Neon, Supabase, or local Postgres):
```env
DATABASE_URL=postgresql+psycopg://gymflow_user:STRONG_PASSWORD@localhost:5432/gymflow
```
Then run:
```powershell
Set-Location backend
uv run alembic revision --autogenerate -m "initial schema"
uv run alembic upgrade head
uv run python -m app.scripts.seed_super_admin
```

### 5. Frontend Setup (requires Node.js LTS)
Install Node.js LTS if not yet installed:
```powershell
winget install OpenJS.NodeJS.LTS
```
Then in a **new PowerShell window**:
```powershell
Set-Location frontend
npm install
npm run dev
```
- App URL: `http://localhost:5173`

### 6. Daily Renewal Reminder Job
Schedule this command via Windows Task Scheduler / Render Cron / GitHub Actions once daily (IST):
```powershell
Set-Location backend
uv run python -m app.scripts.run_reminders
```

---

## Mock Mode vs. Live Integrations
- **Email (`EMAIL_PROVIDER=mock`):** Prints OTPs, approval links, and password reset links to backend console logs. Switch to `resend` or `smtp` with real keys for production.
- **WhatsApp (`WHATSAPP_PROVIDER=mock`):** Logs formatted payloads into `whatsapp_logs` with `wamid.mock.*` IDs. Switch to `cloud_api` and configure Meta Business Cloud API credentials + approved templates (`gymflow_new_registration`, `gymflow_customer_welcome`, `gymflow_membership_reminder`) for live delivery.
