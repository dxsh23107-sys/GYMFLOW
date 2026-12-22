import csv
import io
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import require_gym_admin
from app.core.security import decrypt_secret, encrypt_secret, mask_secret
from app.models import (
    Customer,
    CustomerMembership,
    CustomerStatus,
    FitnessGoal,
    Gym,
    GymWhatsAppConfig,
    MembershipPlan,
    MembershipStatus,
    Offer,
    Payment,
    PaymentMethod,
    PaymentStatus,
    RenewalReminder,
    User,
    WhatsAppLog,
)
from app.schemas.api import (
    CustomerMembershipOut,
    CustomerOut,
    CustomerUpdate,
    EnrollMembershipRequest,
    GymBrandingUpdate,
    GymProfileOut,
    GymProfileUpdate,
    MembershipPlanCreate,
    MembershipPlanOut,
    MembershipPlanUpdate,
    OfferCreate,
    OfferOut,
    OfferUpdate,
    PaymentCreate,
    PaymentOut,
    RenewalReminderOut,
    WhatsAppConfigOut,
    WhatsAppConfigUpdate,
    WhatsAppLogOut,
)
from app.services.audit import log_audit
from app.services.qr_service import generate_qr_png, generate_qr_svg
from app.services.reminder_service import run_renewal_reminders, today_in_app_tz
from app.services.storage_service import save_validated_image
from app.services.whatsapp_service import normalize_e164, send_admin_new_registration_alert

router = APIRouter(prefix="/gym", tags=["gym-admin"])


def _public_url(gym: Gym) -> str:
    base = get_settings().PUBLIC_GYM_BASE_URL.rstrip("/")
    return f"{base}/{gym.slug}"


def _serialize_gym_profile(gym: Gym) -> GymProfileOut:
    return GymProfileOut(
        id=gym.id,
        gym_code=gym.gym_code,
        slug=gym.slug,
        name=gym.name,
        description=gym.description,
        address=gym.address,
        city=gym.city,
        contact_number=gym.contact_number,
        contact_email=gym.contact_email,
        opening_hours=gym.opening_hours,
        social_links=gym.social_links,
        logo_url=gym.logo_url,
        cover_image_url=gym.cover_image_url,
        primary_color=gym.primary_color,
        secondary_color=gym.secondary_color,
        background_color=gym.background_color,
        page_theme=gym.page_theme,
        status=gym.status,
        is_verified=gym.is_verified,
        setup_completed=gym.setup_completed,
        timezone=gym.timezone,
        public_url=_public_url(gym),
    )


def _calc_final_price(original: Decimal, discount_percent: Decimal) -> Decimal:
    multiplier = (Decimal(100) - discount_percent) / Decimal(100)
    return (original * multiplier).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# --- Overview ---


@router.get("/overview")
def gym_overview(
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    today = today_in_app_tz()
    week_later = today + timedelta(days=7)

    total_customers = db.query(func.count(Customer.id)).filter(Customer.gym_id == gym.id).scalar() or 0
    new_enquiries = (
        db.query(func.count(Customer.id))
        .filter(Customer.gym_id == gym.id, Customer.status == CustomerStatus.NEW_ENQUIRY)
        .scalar()
        or 0
    )
    active_members = (
        db.query(func.count(CustomerMembership.id))
        .filter(
            CustomerMembership.gym_id == gym.id,
            CustomerMembership.status == MembershipStatus.ACTIVE,
            CustomerMembership.expiry_date >= today,
        )
        .scalar()
        or 0
    )
    expiring_soon = (
        db.query(func.count(CustomerMembership.id))
        .filter(
            CustomerMembership.gym_id == gym.id,
            CustomerMembership.status == MembershipStatus.ACTIVE,
            CustomerMembership.expiry_date >= today,
            CustomerMembership.expiry_date <= week_later,
        )
        .scalar()
        or 0
    )
    total_revenue = (
        db.query(func.coalesce(func.sum(Payment.amount), Decimal("0.00")))
        .filter(Payment.gym_id == gym.id, Payment.payment_status == PaymentStatus.PAID)
        .scalar()
        or Decimal("0.00")
    )
    active_plans = (
        db.query(func.count(MembershipPlan.id))
        .filter(MembershipPlan.gym_id == gym.id, MembershipPlan.is_active.is_(True))
        .scalar()
        or 0
    )
    active_offers = (
        db.query(func.count(Offer.id))
        .filter(
            Offer.gym_id == gym.id,
            Offer.is_active.is_(True),
            Offer.starts_at <= today,
            Offer.expires_at >= today,
        )
        .scalar()
        or 0
    )
    recent_customers = (
        db.query(Customer)
        .filter(Customer.gym_id == gym.id)
        .order_by(Customer.created_at.desc())
        .limit(6)
        .all()
    )

    return {
        "gym_name": gym.name,
        "gym_slug": gym.slug,
        "gym_code": gym.gym_code,
        "public_url": _public_url(gym),
        "setup_completed": gym.setup_completed,
        "total_customers": total_customers,
        "new_enquiries": new_enquiries,
        "active_members": active_members,
        "expiring_within_7_days": expiring_soon,
        "total_revenue_inr": float(total_revenue),
        "active_plans": active_plans,
        "active_offers": active_offers,
        "recent_customers": [
            {
                "id": c.id,
                "registration_code": c.registration_code,
                "full_name": c.full_name,
                "mobile_number": c.mobile_number,
                "fitness_goal": c.fitness_goal.value,
                "status": c.status.value,
                "created_at": c.created_at.isoformat(),
            }
            for c in recent_customers
        ],
    }


# --- Profile & Branding ---


@router.get("/profile", response_model=GymProfileOut)
def get_profile(ctx: tuple[User, Gym] = Depends(require_gym_admin)):
    _user, gym = ctx
    return _serialize_gym_profile(gym)


@router.patch("/profile", response_model=GymProfileOut)
def update_profile(
    payload: GymProfileUpdate,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    user, gym = ctx
    data = payload.model_dump(exclude_unset=True)
    if "slug" in data and data["slug"] and data["slug"] != gym.slug:
        taken = db.query(Gym).filter(Gym.slug == data["slug"], Gym.id != gym.id).first()
        if taken:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="That registration URL slug is already taken.",
            )
    for field, value in data.items():
        setattr(gym, field, value)

    log_audit(
        db,
        action="GYM_PROFILE_UPDATED",
        entity_type="gym",
        entity_id=gym.id,
        actor_user_id=user.id,
        gym_id=gym.id,
        metadata={"fields": list(data.keys())},
    )
    db.commit()
    db.refresh(gym)
    return _serialize_gym_profile(gym)


@router.patch("/branding", response_model=GymProfileOut)
def update_branding(
    payload: GymBrandingUpdate,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    user, gym = ctx
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(gym, field, value)
    log_audit(
        db,
        action="GYM_BRANDING_UPDATED",
        entity_type="gym",
        entity_id=gym.id,
        actor_user_id=user.id,
        gym_id=gym.id,
    )
    db.commit()
    db.refresh(gym)
    return _serialize_gym_profile(gym)


@router.post("/upload/logo", response_model=GymProfileOut)
async def upload_logo(
    file: UploadFile = File(...),
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    url = await save_validated_image(
        file, gym_id=gym.id, category="logo", max_bytes=get_settings().MAX_LOGO_BYTES
    )
    gym.logo_url = url
    db.commit()
    db.refresh(gym)
    return _serialize_gym_profile(gym)


@router.post("/upload/cover", response_model=GymProfileOut)
async def upload_cover(
    file: UploadFile = File(...),
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    url = await save_validated_image(
        file, gym_id=gym.id, category="cover", max_bytes=get_settings().MAX_BANNER_BYTES
    )
    gym.cover_image_url = url
    db.commit()
    db.refresh(gym)
    return _serialize_gym_profile(gym)


# --- Membership Plans ---


@router.get("/plans", response_model=list[MembershipPlanOut])
def list_plans(
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    return (
        db.query(MembershipPlan)
        .filter(MembershipPlan.gym_id == gym.id)
        .order_by(MembershipPlan.sort_order.asc(), MembershipPlan.price_inr.asc())
        .all()
    )


@router.post("/plans", response_model=MembershipPlanOut, status_code=status.HTTP_201_CREATED)
def create_plan(
    payload: MembershipPlanCreate,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    plan = MembershipPlan(gym_id=gym.id, **payload.model_dump())
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


@router.patch("/plans/{plan_id}", response_model=MembershipPlanOut)
def update_plan(
    plan_id: str,
    payload: MembershipPlanUpdate,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    plan = (
        db.query(MembershipPlan)
        .filter(MembershipPlan.id == plan_id, MembershipPlan.gym_id == gym.id)
        .first()
    )
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership plan not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(plan, field, value)
    db.commit()
    db.refresh(plan)
    return plan


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(
    plan_id: str,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    plan = (
        db.query(MembershipPlan)
        .filter(MembershipPlan.id == plan_id, MembershipPlan.gym_id == gym.id)
        .first()
    )
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership plan not found.")
    db.delete(plan)
    db.commit()


# --- Offers ---


@router.get("/offers", response_model=list[OfferOut])
def list_offers(
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    return db.query(Offer).filter(Offer.gym_id == gym.id).order_by(Offer.created_at.desc()).all()


@router.post("/offers", response_model=OfferOut, status_code=status.HTTP_201_CREATED)
def create_offer(
    payload: OfferCreate,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    if payload.plan_id:
        plan = (
            db.query(MembershipPlan)
            .filter(MembershipPlan.id == payload.plan_id, MembershipPlan.gym_id == gym.id)
            .first()
        )
        if not plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected membership plan not found.")

    final_price = _calc_final_price(payload.original_price, payload.discount_percent)
    offer = Offer(
        gym_id=gym.id,
        final_price=final_price,
        **payload.model_dump(),
    )
    db.add(offer)
    db.commit()
    db.refresh(offer)
    return offer


@router.patch("/offers/{offer_id}", response_model=OfferOut)
def update_offer(
    offer_id: str,
    payload: OfferUpdate,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    offer = db.query(Offer).filter(Offer.id == offer_id, Offer.gym_id == gym.id).first()
    if not offer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offer not found.")

    data = payload.model_dump(exclude_unset=True)
    if data.get("plan_id"):
        plan = (
            db.query(MembershipPlan)
            .filter(MembershipPlan.id == data["plan_id"], MembershipPlan.gym_id == gym.id)
            .first()
        )
        if not plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected membership plan not found.")

    for field, value in data.items():
        setattr(offer, field, value)

    if offer.expires_at < offer.starts_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Expiry date must be on or after start date.")
    offer.final_price = _calc_final_price(offer.original_price, offer.discount_percent)
    db.commit()
    db.refresh(offer)
    return offer


@router.delete("/offers/{offer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_offer(
    offer_id: str,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    offer = db.query(Offer).filter(Offer.id == offer_id, Offer.gym_id == gym.id).first()
    if not offer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offer not found.")
    db.delete(offer)
    db.commit()


# --- QR Code ---


@router.get("/qr")
def qr_metadata(ctx: tuple[User, Gym] = Depends(require_gym_admin)):
    _user, gym = ctx
    url = _public_url(gym)
    return {
        "gym_name": gym.name,
        "gym_code": gym.gym_code,
        "slug": gym.slug,
        "public_url": url,
        "png_endpoint": "/api/v1/gym/qr/png",
        "svg_endpoint": "/api/v1/gym/qr/svg",
    }


@router.get("/qr/png")
def qr_png(ctx: tuple[User, Gym] = Depends(require_gym_admin)):
    _user, gym = ctx
    data = generate_qr_png(_public_url(gym))
    return Response(
        content=data,
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="{gym.slug}-gymflow-qr.png"'},
    )


@router.get("/qr/svg")
def qr_svg(ctx: tuple[User, Gym] = Depends(require_gym_admin)):
    _user, gym = ctx
    data = generate_qr_svg(_public_url(gym))
    return Response(
        content=data,
        media_type="image/svg+xml",
        headers={"Content-Disposition": f'attachment; filename="{gym.slug}-gymflow-qr.svg"'},
    )


# --- Customers CRM ---


@router.get("/customers", response_model=list[CustomerOut])
def list_customers(
    search: str | None = Query(default=None),
    status_filter: CustomerStatus | None = Query(default=None, alias="status"),
    goal: FitnessGoal | None = Query(default=None),
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    q = db.query(Customer).filter(Customer.gym_id == gym.id)
    if status_filter:
        q = q.filter(Customer.status == status_filter)
    if goal:
        q = q.filter(Customer.fitness_goal == goal)
    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter(
            (Customer.full_name.ilike(pattern))
            | (Customer.mobile_number.ilike(pattern))
            | (Customer.registration_code.ilike(pattern))
        )
    customers = q.order_by(Customer.created_at.desc()).all()
    plan_map = {
        p.id: p.name for p in db.query(MembershipPlan).filter(MembershipPlan.gym_id == gym.id).all()
    }
    out: list[CustomerOut] = []
    for c in customers:
        item = CustomerOut.model_validate(c)
        item.preferred_plan_name = plan_map.get(c.preferred_plan_id) if c.preferred_plan_id else None
        out.append(item)
    return out


@router.get("/customers/{customer_id}", response_model=CustomerOut)
def get_customer(
    customer_id: str,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.gym_id == gym.id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    item = CustomerOut.model_validate(customer)
    if customer.preferred_plan_id:
        plan = (
            db.query(MembershipPlan)
            .filter(MembershipPlan.id == customer.preferred_plan_id, MembershipPlan.gym_id == gym.id)
            .first()
        )
        item.preferred_plan_name = plan.name if plan else None
    return item


@router.patch("/customers/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: str,
    payload: CustomerUpdate,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    user, gym = ctx
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.gym_id == gym.id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(customer, field, value)
    log_audit(
        db,
        action="CUSTOMER_UPDATED",
        entity_type="customer",
        entity_id=customer.id,
        actor_user_id=user.id,
        gym_id=gym.id,
        metadata={"fields": list(data.keys())},
    )
    db.commit()
    db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.delete("/customers/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_customer(
    customer_id: str,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    user, gym = ctx
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.gym_id == gym.id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    log_audit(
        db,
        action="CUSTOMER_DELETED",
        entity_type="customer",
        entity_id=customer.id,
        actor_user_id=user.id,
        gym_id=gym.id,
        metadata={"registration_code": customer.registration_code},
    )
    db.delete(customer)
    db.commit()


# --- Memberships & Payments ---


@router.get("/memberships", response_model=list[CustomerMembershipOut])
def list_memberships(
    status_filter: MembershipStatus | None = Query(default=None, alias="status"),
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    q = db.query(CustomerMembership).filter(CustomerMembership.gym_id == gym.id)
    if status_filter:
        q = q.filter(CustomerMembership.status == status_filter)
    rows = q.order_by(CustomerMembership.expiry_date.asc()).all()
    cust_map = {c.id: c.full_name for c in db.query(Customer).filter(Customer.gym_id == gym.id).all()}
    out: list[CustomerMembershipOut] = []
    for row in rows:
        item = CustomerMembershipOut.model_validate(row)
        item.customer_name = cust_map.get(row.customer_id)
        out.append(item)
    return out


@router.post("/memberships", response_model=CustomerMembershipOut, status_code=status.HTTP_201_CREATED)
def enroll_membership(
    payload: EnrollMembershipRequest,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    user, gym = ctx
    customer = (
        db.query(Customer)
        .filter(Customer.id == payload.customer_id, Customer.gym_id == gym.id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    plan = None
    if payload.plan_id:
        plan = (
            db.query(MembershipPlan)
            .filter(MembershipPlan.id == payload.plan_id, MembershipPlan.gym_id == gym.id)
            .first()
        )
        if not plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership plan not found.")

    offer = None
    if payload.offer_id:
        offer = db.query(Offer).filter(Offer.id == payload.offer_id, Offer.gym_id == gym.id).first()
        if not offer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offer not found.")

    expiry_date = payload.expiry_date
    if expiry_date is None:
        if not plan:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide either a plan or an expiry date.")
        expiry_date = payload.start_date + timedelta(days=plan.duration_days)
    if expiry_date < payload.start_date:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Expiry date must be after start date.")

    amount = payload.amount
    if amount is None:
        if offer:
            amount = offer.final_price
        elif plan:
            amount = plan.price_inr
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Membership amount is required.")

    plan_label = payload.plan_name_snapshot or (plan.name if plan else "Custom Plan")
    membership = CustomerMembership(
        gym_id=gym.id,
        customer_id=customer.id,
        plan_id=plan.id if plan else None,
        offer_id=offer.id if offer else None,
        plan_name_snapshot=plan_label,
        start_date=payload.start_date,
        expiry_date=expiry_date,
        amount=amount,
        status=MembershipStatus.ACTIVE,
    )
    db.add(membership)
    db.flush()

    db.add(
        Payment(
            gym_id=gym.id,
            customer_id=customer.id,
            customer_membership_id=membership.id,
            amount=amount,
            payment_status=payload.payment_status,
            payment_method=payload.payment_method,
            reference_no=payload.reference_no,
            paid_at=payload.start_date,
            recorded_by_user_id=user.id,
            notes=payload.notes,
        )
    )
    customer.status = CustomerStatus.MEMBERSHIP_PURCHASED

    log_audit(
        db,
        action="MEMBERSHIP_ENROLLED",
        entity_type="customer_membership",
        entity_id=membership.id,
        actor_user_id=user.id,
        gym_id=gym.id,
        metadata={"customer": customer.full_name, "plan": plan_label, "amount": float(amount)},
    )
    db.commit()
    db.refresh(membership)
    out = CustomerMembershipOut.model_validate(membership)
    out.customer_name = customer.full_name
    return out


@router.get("/payments", response_model=list[PaymentOut])
def list_payments(
    method: PaymentMethod | None = Query(default=None),
    status_filter: PaymentStatus | None = Query(default=None, alias="status"),
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    q = db.query(Payment).filter(Payment.gym_id == gym.id)
    if method:
        q = q.filter(Payment.payment_method == method)
    if status_filter:
        q = q.filter(Payment.payment_status == status_filter)
    rows = q.order_by(Payment.paid_at.desc(), Payment.created_at.desc()).all()
    cust_map = {c.id: c.full_name for c in db.query(Customer).filter(Customer.gym_id == gym.id).all()}
    out: list[PaymentOut] = []
    for row in rows:
        item = PaymentOut.model_validate(row)
        item.customer_name = cust_map.get(row.customer_id)
        out.append(item)
    return out


@router.post("/payments", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def record_payment(
    payload: PaymentCreate,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    user, gym = ctx
    customer = (
        db.query(Customer)
        .filter(Customer.id == payload.customer_id, Customer.gym_id == gym.id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    if payload.customer_membership_id:
        mem = (
            db.query(CustomerMembership)
            .filter(
                CustomerMembership.id == payload.customer_membership_id,
                CustomerMembership.gym_id == gym.id,
            )
            .first()
        )
        if not mem:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found.")

    payment = Payment(
        gym_id=gym.id,
        recorded_by_user_id=user.id,
        **payload.model_dump(),
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    out = PaymentOut.model_validate(payment)
    out.customer_name = customer.full_name
    return out


# --- WhatsApp Settings & Logs ---


@router.get("/whatsapp/config", response_model=WhatsAppConfigOut)
def get_whatsapp_config(
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    cfg = db.query(GymWhatsAppConfig).filter(GymWhatsAppConfig.gym_id == gym.id).first()
    if not cfg:
        cfg = GymWhatsAppConfig(gym_id=gym.id)
        db.add(cfg)
        db.commit()
        db.refresh(cfg)

    decrypted = decrypt_secret(cfg.encrypted_access_token) if cfg.encrypted_access_token else None
    return WhatsAppConfigOut(
        is_enabled=cfg.is_enabled,
        owner_phone_e164=cfg.owner_phone_e164,
        phone_number_id=cfg.phone_number_id,
        business_account_id=cfg.business_account_id,
        has_access_token=bool(cfg.encrypted_access_token),
        access_token_masked=mask_secret(decrypted),
        admin_alert_template_name=cfg.admin_alert_template_name,
        customer_welcome_template_name=cfg.customer_welcome_template_name,
        reminder_template_name=cfg.reminder_template_name,
        send_customer_confirmation=cfg.send_customer_confirmation,
        provider_mode=get_settings().WHATSAPP_PROVIDER,
    )


@router.put("/whatsapp/config", response_model=WhatsAppConfigOut)
def update_whatsapp_config(
    payload: WhatsAppConfigUpdate,
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    cfg = db.query(GymWhatsAppConfig).filter(GymWhatsAppConfig.gym_id == gym.id).first()
    if not cfg:
        cfg = GymWhatsAppConfig(gym_id=gym.id)
        db.add(cfg)

    cfg.is_enabled = payload.is_enabled
    cfg.owner_phone_e164 = normalize_e164(payload.owner_phone_e164) if payload.owner_phone_e164 else None
    cfg.phone_number_id = payload.phone_number_id
    cfg.business_account_id = payload.business_account_id
    if payload.access_token:
        cfg.encrypted_access_token = encrypt_secret(payload.access_token.strip())
    cfg.admin_alert_template_name = payload.admin_alert_template_name.strip()
    cfg.customer_welcome_template_name = payload.customer_welcome_template_name.strip()
    cfg.reminder_template_name = payload.reminder_template_name.strip()
    cfg.send_customer_confirmation = payload.send_customer_confirmation
    db.commit()
    db.refresh(cfg)

    decrypted = decrypt_secret(cfg.encrypted_access_token) if cfg.encrypted_access_token else None
    return WhatsAppConfigOut(
        is_enabled=cfg.is_enabled,
        owner_phone_e164=cfg.owner_phone_e164,
        phone_number_id=cfg.phone_number_id,
        business_account_id=cfg.business_account_id,
        has_access_token=bool(cfg.encrypted_access_token),
        access_token_masked=mask_secret(decrypted),
        admin_alert_template_name=cfg.admin_alert_template_name,
        customer_welcome_template_name=cfg.customer_welcome_template_name,
        reminder_template_name=cfg.reminder_template_name,
        send_customer_confirmation=cfg.send_customer_confirmation,
        provider_mode=get_settings().WHATSAPP_PROVIDER,
    )


@router.get("/whatsapp/logs", response_model=list[WhatsAppLogOut])
def list_whatsapp_logs(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    return (
        db.query(WhatsAppLog)
        .filter(WhatsAppLog.gym_id == gym.id)
        .order_by(WhatsAppLog.created_at.desc())
        .limit(limit)
        .all()
    )


@router.post("/whatsapp/test")
def test_whatsapp_alert(
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    dummy = Customer(
        id=None,
        gym_id=gym.id,
        registration_code="TEST-0001",
        full_name="Test Customer",
        mobile_number="9876543210",
        age=26,
        address="Sample Address",
        fitness_goal=FitnessGoal.MUSCLE_BUILDING,
        preferred_workout_time="Morning",
        preferred_start_date=date.today(),
        status=CustomerStatus.NEW_ENQUIRY,
    )
    log = send_admin_new_registration_alert(db, gym=gym, customer=dummy, plan_name="Quarterly")
    if not log:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enable WhatsApp notifications and save an owner phone number first.",
        )
    db.commit()
    db.refresh(log)
    return {"status": log.status.value, "provider_message_id": log.provider_message_id, "error": log.error_message}


# --- Reminders & Reports ---


@router.get("/reminders", response_model=list[RenewalReminderOut])
def list_reminders(
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    return (
        db.query(RenewalReminder)
        .filter(RenewalReminder.gym_id == gym.id)
        .order_by(RenewalReminder.created_at.desc())
        .limit(100)
        .all()
    )


@router.post("/reminders/run")
def trigger_gym_reminders(
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    return run_renewal_reminders(db, gym_id=gym.id)


@router.get("/reports")
def gym_reports(
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    status_rows = (
        db.query(Customer.status, func.count(Customer.id))
        .filter(Customer.gym_id == gym.id)
        .group_by(Customer.status)
        .all()
    )
    goal_rows = (
        db.query(Customer.fitness_goal, func.count(Customer.id))
        .filter(Customer.gym_id == gym.id)
        .group_by(Customer.fitness_goal)
        .all()
    )
    payment_rows = (
        db.query(Payment.payment_method, func.coalesce(func.sum(Payment.amount), Decimal("0.00")))
        .filter(Payment.gym_id == gym.id, Payment.payment_status == PaymentStatus.PAID)
        .group_by(Payment.payment_method)
        .all()
    )
    total_leads = sum(count for _, count in status_rows)
    converted = sum(count for s, count in status_rows if s == CustomerStatus.MEMBERSHIP_PURCHASED)
    conversion_rate = round((converted / total_leads) * 100, 1) if total_leads else 0.0
    total_revenue = sum(float(amount) for _, amount in payment_rows)

    return {
        "total_leads": total_leads,
        "converted_members": converted,
        "conversion_rate_percent": conversion_rate,
        "total_revenue_inr": total_revenue,
        "by_status": [{"status": s.value, "count": c} for s, c in status_rows],
        "by_goal": [{"goal": g.value, "count": c} for g, c in goal_rows],
        "revenue_by_method": [{"method": m.value, "amount": float(a)} for m, a in payment_rows],
    }


@router.get("/reports/customers.csv")
def export_customers_csv(
    ctx: tuple[User, Gym] = Depends(require_gym_admin),
    db: Session = Depends(get_db),
):
    _user, gym = ctx
    customers = (
        db.query(Customer)
        .filter(Customer.gym_id == gym.id)
        .order_by(Customer.created_at.desc())
        .all()
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Registration ID",
            "Full Name",
            "Mobile",
            "Age",
            "Gender",
            "Fitness Goal",
            "Preferred Time",
            "Start Date",
            "Status",
            "WhatsApp Opt-In",
            "Registered At",
        ]
    )
    for c in customers:
        writer.writerow(
            [
                c.registration_code,
                c.full_name,
                c.mobile_number,
                c.age,
                c.gender or "",
                c.fitness_goal.value,
                c.preferred_workout_time,
                c.preferred_start_date.isoformat(),
                c.status.value,
                "Yes" if c.whatsapp_opt_in else "No",
                c.created_at.isoformat(),
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{gym.slug}-customers.csv"'},
    )
