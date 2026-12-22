import io
import re
from datetime import date, timedelta

from fastapi.testclient import TestClient
from PIL import Image

from app.core.db import SessionLocal
from app.models import CustomerMembership, MembershipStatus, RenewalReminder
from app.services.email_service import get_mock_outbox


def _extract_otp(email: str) -> str:
    for msg in reversed(get_mock_outbox()):
        if msg["to"] == email:
            m = re.search(r"\b(\d{6})\b", msg["text"])
            if m:
                return m.group(1)
    raise AssertionError(f"No OTP found in mock outbox for {email}")


def _extract_reset_token(email: str) -> str:
    for msg in reversed(get_mock_outbox()):
        if msg["to"] == email:
            m = re.search(r"token=([A-Za-z0-9\-_]+)", msg["text"])
            if m:
                return m.group(1)
    raise AssertionError(f"No reset token found in mock outbox for {email}")


def _login(client: TestClient, email: str, password: str):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()


def _register_gym_via_otp(client: TestClient, email: str, gym_name: str, owner_name: str, password: str):
    chk = client.post("/api/v1/auth/check-email", json={"email": email})
    assert chk.status_code == 200
    assert chk.json()["status"] == "APPROVED"

    send = client.post("/api/v1/auth/send-otp", json={"email": email})
    assert send.status_code == 200, send.text
    otp = _extract_otp(email)

    ver = client.post("/api/v1/auth/verify-otp", json={"email": email, "otp": otp})
    assert ver.status_code == 200, ver.text
    token = ver.json()["verification_token"]

    done = client.post(
        "/api/v1/auth/complete-gym-signup",
        json={
            "email": email,
            "verification_token": token,
            "owner_name": owner_name,
            "password": password,
            "gym_name": gym_name,
            "contact_number": "9876543210",
        },
    )
    assert done.status_code == 201, done.text
    return done.json()


def test_health_and_security_headers(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"


def test_full_onboarding_isolation_whatsapp_qr_and_reminders(test_env):
    super_client = TestClient(test_env)
    gym_a_client = TestClient(test_env)
    gym_b_client = TestClient(test_env)
    anon_client = TestClient(test_env)

    # 1. Anonymous user cannot access Super Admin or Gym Admin endpoints
    assert anon_client.get("/api/v1/super-admin/stats").status_code == 401
    assert anon_client.get("/api/v1/gym/overview").status_code == 401

    # 2. Email not found -> Request Access -> Pending state -> Super Admin Approve
    missing = anon_client.post("/api/v1/auth/check-email", json={"email": "fitnesspro@example.com"})
    assert missing.json()["status"] == "NOT_FOUND"
    assert missing.json()["can_request_access"] is True

    req = anon_client.post(
        "/api/v1/auth/request-access",
        json={
            "gym_name": "Fitness Pro",
            "owner_name": "Arjun Mehta",
            "business_email": "fitnesspro@example.com",
            "mobile_number": "9876543210",
            "address": "MG Road 12",
            "city": "Pune",
            "additional_info": "Launching next month",
        },
    )
    assert req.status_code == 201
    req_id = req.json()["id"]

    pending = anon_client.post("/api/v1/auth/check-email", json={"email": "fitnesspro@example.com"})
    assert pending.json()["status"] == "PENDING"

    # Login Super Admin, approve Fitness Pro, and directly add Iron Paradise
    _login(super_client, "owner@gymflow.in", "SuperPass123")
    approved = super_client.post(
        f"/api/v1/super-admin/access-requests/{req_id}/approve",
        json={"review_notes": "Verified gym address"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "APPROVED"

    add_b = super_client.post(
        "/api/v1/super-admin/approved-emails",
        json={"gym_name": "Iron Paradise", "email": "ironparadise@example.com"},
    )
    assert add_b.status_code == 201
    assert add_b.json()["gym_code"].startswith("GYM")

    # 3. Wrong OTP tracking + successful OTP registration for both gyms
    gym_a_client.post("/api/v1/auth/send-otp", json={"email": "fitnesspro@example.com"})
    bad = gym_a_client.post(
        "/api/v1/auth/verify-otp",
        json={"email": "fitnesspro@example.com", "otp": "000000"},
    )
    # Only assert error if randomly not equal to generated otp
    real_otp = _extract_otp("fitnesspro@example.com")
    if real_otp != "000000":
        assert bad.status_code == 400
    ver = gym_a_client.post(
        "/api/v1/auth/verify-otp",
        json={"email": "fitnesspro@example.com", "otp": real_otp},
    )
    assert ver.status_code == 200
    signup_a = gym_a_client.post(
        "/api/v1/auth/complete-gym-signup",
        json={
            "email": "fitnesspro@example.com",
            "verification_token": ver.json()["verification_token"],
            "owner_name": "Arjun Mehta",
            "password": "GymPassword1",
            "gym_name": "Fitness Pro",
            "contact_number": "9876543210",
        },
    )
    assert signup_a.status_code == 201
    assert signup_a.json()["user"]["role"] == "GYM_ADMIN"
    gym_a_slug = signup_a.json()["gym_slug"]

    # Already registered check & RBAC block on Super Admin
    already = anon_client.post("/api/v1/auth/check-email", json={"email": "fitnesspro@example.com"})
    assert already.json()["status"] == "REGISTERED"
    assert gym_a_client.get("/api/v1/super-admin/stats").status_code == 403

    # Register Gym B
    signup_b = _register_gym_via_otp(
        gym_b_client, "ironparadise@example.com", "Iron Paradise", "Rohan Verma", "GymPassword2"
    )
    gym_b_slug = signup_b["gym_slug"]

    # 4. Profile, Branding, Secure Upload Validation
    bad_color = gym_a_client.patch("/api/v1/gym/branding", json={"primary_color": "red"})
    assert bad_color.status_code == 422
    good_brand = gym_a_client.patch(
        "/api/v1/gym/branding",
        json={"primary_color": "#111827", "secondary_color": "#10B981", "background_color": "#F8FAFC"},
    )
    assert good_brand.status_code == 200
    assert good_brand.json()["secondary_color"] == "#10B981"

    # Reject SVG upload (XSS protection)
    svg_resp = gym_a_client.post(
        "/api/v1/gym/upload/logo",
        files={"file": ("logo.svg", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", "image/svg+xml")},
    )
    assert svg_resp.status_code == 400

    # Accept valid PNG upload
    img_buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(16, 185, 129)).save(img_buf, format="PNG")
    img_buf.seek(0)
    png_upload = gym_a_client.post(
        "/api/v1/gym/upload/logo",
        files={"file": ("logo.png", img_buf.getvalue(), "image/png")},
    )
    assert png_upload.status_code == 200
    assert png_upload.json()["logo_url"].startswith("/uploads/")

    # 5. Membership Plans & Offers (active vs expired)
    today = date.today()
    plan_a = gym_a_client.post(
        "/api/v1/gym/plans",
        json={"name": "Quarterly", "duration_days": 90, "price_inr": 2499, "is_active": True},
    )
    assert plan_a.status_code == 201
    plan_a_id = plan_a.json()["id"]

    active_offer = gym_a_client.post(
        "/api/v1/gym/offers",
        json={
            "plan_id": plan_a_id,
            "name": "New Year Special",
            "original_price": 2499,
            "discount_percent": 20,
            "starts_at": (today - timedelta(days=1)).isoformat(),
            "expires_at": (today + timedelta(days=10)).isoformat(),
            "is_active": True,
        },
    )
    assert active_offer.status_code == 201
    assert float(active_offer.json()["final_price"]) == 1999.20

    expired_offer = gym_a_client.post(
        "/api/v1/gym/offers",
        json={
            "name": "Old Promo",
            "original_price": 1000,
            "discount_percent": 50,
            "starts_at": (today - timedelta(days=20)).isoformat(),
            "expires_at": (today - timedelta(days=5)).isoformat(),
            "is_active": True,
        },
    )
    assert expired_offer.status_code == 201

    # Public page shows only active in-window offers
    pub_a = anon_client.get(f"/api/v1/public/gyms/{gym_a_slug}")
    assert pub_a.status_code == 200
    offer_names = [o["name"] for o in pub_a.json()["active_offers"]]
    assert "New Year Special" in offer_names
    assert "Old Promo" not in offer_names

    # 6. WhatsApp Config + Customer Registration (with opt-in & repeat check)
    wa_cfg = gym_a_client.put(
        "/api/v1/gym/whatsapp/config",
        json={
            "is_enabled": True,
            "owner_phone_e164": "9876500000",
            "access_token": "secret-meta-token-123456",
            "send_customer_confirmation": True,
        },
    )
    assert wa_cfg.status_code == 200
    assert wa_cfg.json()["has_access_token"] is True
    assert "secret-meta-token" not in (wa_cfg.json()["access_token_masked"] or "")

    reg1 = anon_client.post(
        f"/api/v1/public/gyms/{gym_a_slug}/register",
        json={
            "full_name": "Rahul Patel",
            "mobile_number": "9876543210",
            "age": 25,
            "gender": "Male",
            "address": "FC Road, Pune",
            "fitness_goal": "MUSCLE_BUILDING",
            "previous_experience": "Beginner",
            "preferred_workout_time": "Morning",
            "preferred_plan_id": plan_a_id,
            "preferred_start_date": today.isoformat(),
            "whatsapp_opt_in": True,
        },
    )
    assert reg1.status_code == 201
    assert reg1.json()["registration_code"].startswith("GF-")
    assert reg1.json()["is_repeat_enquiry"] is False

    # Repeat enquiry within 24h flagged
    reg2 = anon_client.post(
        f"/api/v1/public/gyms/{gym_a_slug}/register",
        json={
            "full_name": "Rahul Patel",
            "mobile_number": "9876543210",
            "age": 25,
            "address": "FC Road, Pune",
            "fitness_goal": "WEIGHT_LOSS",
            "preferred_workout_time": "Evening",
            "preferred_start_date": today.isoformat(),
            "whatsapp_opt_in": False,
        },
    )
    assert reg2.status_code == 201
    assert reg2.json()["is_repeat_enquiry"] is True

    # WhatsApp logs captured admin alert + customer welcome + opt-out skipped
    wa_logs = gym_a_client.get("/api/v1/gym/whatsapp/logs").json()
    statuses = [log["status"] for log in wa_logs]
    assert "SENT" in statuses
    assert "SKIPPED_NO_CONSENT" in statuses

    # 7. QR Code PNG & SVG
    qr_png = gym_a_client.get("/api/v1/gym/qr/png")
    assert qr_png.status_code == 200
    assert qr_png.content.startswith(b"\x89PNG")
    qr_svg = gym_a_client.get("/api/v1/gym/qr/svg")
    assert qr_svg.status_code == 200
    assert b"<svg" in qr_svg.content

    # 8. Strict Cross-Tenant Data Isolation (Gym B CANNOT access Gym A data)
    customers_a = gym_a_client.get("/api/v1/gym/customers").json()
    assert len(customers_a) == 2
    cust_a_id = customers_a[0]["id"]

    assert gym_b_client.get("/api/v1/gym/customers").json() == []
    assert gym_b_client.get(f"/api/v1/gym/customers/{cust_a_id}").status_code == 404
    assert gym_b_client.patch(f"/api/v1/gym/customers/{cust_a_id}", json={"notes": "hack"}).status_code == 404
    assert gym_b_client.delete(f"/api/v1/gym/customers/{cust_a_id}").status_code == 404
    assert gym_b_client.patch(f"/api/v1/gym/plans/{plan_a_id}", json={"price_inr": 1}).status_code == 404
    assert (
        anon_client.post(
            f"/api/v1/public/gyms/{gym_b_slug}/register",
            json={
                "full_name": "Test Cross",
                "mobile_number": "9999988888",
                "age": 22,
                "address": "Somewhere",
                "fitness_goal": "GENERAL_FITNESS",
                "preferred_workout_time": "Morning",
                "preferred_plan_id": plan_a_id,  # Gym A plan submitted to Gym B!
                "preferred_start_date": today.isoformat(),
            },
        ).status_code
        == 400
    )

    # 9. Enroll Membership, Payment, Idempotent Renewal Reminders (7d)
    enrolled = gym_a_client.post(
        "/api/v1/gym/memberships",
        json={
            "customer_id": next(c["id"] for c in customers_a if c["whatsapp_opt_in"]),
            "plan_id": plan_a_id,
            "start_date": today.isoformat(),
            "expiry_date": (today + timedelta(days=7)).isoformat(),
            "amount": 2499,
            "payment_status": "PAID",
            "payment_method": "UPI",
            "reference_no": "UPI123456",
        },
    )
    assert enrolled.status_code == 201

    first_run = gym_a_client.post("/api/v1/gym/reminders/run").json()
    assert first_run["sent"] == 1
    second_run = gym_a_client.post("/api/v1/gym/reminders/run").json()
    assert second_run["sent"] == 0
    assert second_run["already_processed"] == 1

    # DB double-check exactly 1 reminder row exists
    db = SessionLocal()
    try:
        assert db.query(RenewalReminder).count() == 1
        assert db.query(CustomerMembership).filter(CustomerMembership.status == MembershipStatus.ACTIVE).count() == 1
    finally:
        db.close()

    # 10. Reports & CSV Export
    report = gym_a_client.get("/api/v1/gym/reports").json()
    assert report["total_leads"] == 2
    assert report["converted_members"] == 1
    assert report["total_revenue_inr"] == 2499.0
    csv_resp = gym_a_client.get("/api/v1/gym/reports/customers.csv")
    assert csv_resp.status_code == 200
    assert "Rahul Patel" in csv_resp.text

    # 11. Password Recovery Flow
    anon_client.post("/api/v1/auth/forgot-password", json={"email": "fitnesspro@example.com"})
    reset_tok = _extract_reset_token("fitnesspro@example.com")
    rst = anon_client.post(
        "/api/v1/auth/reset-password",
        json={"email": "fitnesspro@example.com", "token": reset_tok, "new_password": "NewPassword99"},
    )
    assert rst.status_code == 200
    _login(gym_a_client, "fitnesspro@example.com", "NewPassword99")

    # 12. Super Admin suspends Gym A -> public page & Gym Admin APIs blocked
    gyms_list = super_client.get("/api/v1/super-admin/gyms").json()
    gym_a_id = next(g["id"] for g in gyms_list if g["slug"] == gym_a_slug)
    susp = super_client.patch(
        f"/api/v1/super-admin/gyms/{gym_a_id}/status",
        json={"status": "SUSPENDED", "reason": "Compliance check"},
    )
    assert susp.status_code == 200
    assert anon_client.get(f"/api/v1/public/gyms/{gym_a_slug}").status_code == 404
    assert gym_a_client.get("/api/v1/gym/overview").status_code == 403
