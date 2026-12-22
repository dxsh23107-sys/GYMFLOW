from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import get_client_ip, require_super_admin
from app.core.security import normalize_email, utc_now
from app.models import (
    AccessRequest,
    AccessRequestStatus,
    ApprovedEmailStatus,
    ApprovedGymEmail,
    AuditLog,
    Customer,
    Gym,
    GymStatus,
    GymSubscription,
    Payment,
    PaymentStatus,
    SubscriptionPlan,
    SubscriptionStatus,
    User,
)
from app.schemas.api import (
    AccessRequestDecision,
    AccessRequestOut,
    ApprovedEmailCreate,
    ApprovedEmailOut,
    ApprovedEmailUpdate,
    AssignSubscriptionRequest,
    AuditLogOut,
    GymAdminViewOut,
    GymStatusUpdate,
    GymSubscriptionOut,
    SubscriptionPlanCreate,
    SubscriptionPlanOut,
)
from app.services.audit import log_audit
from app.services.email_service import send_gym_approved_email

router = APIRouter(prefix="/super-admin", tags=["super-admin"])


def _next_gym_code(db: Session) -> str:
    existing_codes = [row[0] for row in db.query(ApprovedGymEmail.gym_code).all()]
    max_num = 0
    for code in existing_codes:
        if code and code.upper().startswith("GYM"):
            suffix = code[3:]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
    return f"GYM{max_num + 1:03d}"


@router.get("/stats")
def platform_stats(
    _admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    total_gyms = db.query(func.count(Gym.id)).scalar() or 0
    active_gyms = db.query(func.count(Gym.id)).filter(Gym.status == GymStatus.ACTIVE).scalar() or 0
    suspended_gyms = db.query(func.count(Gym.id)).filter(Gym.status == GymStatus.SUSPENDED).scalar() or 0
    approved_emails = db.query(func.count(ApprovedGymEmail.id)).scalar() or 0
    pending_requests = (
        db.query(func.count(AccessRequest.id))
        .filter(AccessRequest.status == AccessRequestStatus.PENDING)
        .scalar()
        or 0
    )
    total_customers = db.query(func.count(Customer.id)).scalar() or 0
    active_subscriptions = (
        db.query(func.count(GymSubscription.id))
        .filter(GymSubscription.status.in_([SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIAL]))
        .scalar()
        or 0
    )
    platform_revenue = (
        db.query(func.coalesce(func.sum(GymSubscription.amount_paid), Decimal("0.00"))).scalar()
        or Decimal("0.00")
    )
    gmv = (
        db.query(func.coalesce(func.sum(Payment.amount), Decimal("0.00")))
        .filter(Payment.payment_status == PaymentStatus.PAID)
        .scalar()
        or Decimal("0.00")
    )
    return {
        "total_gyms": total_gyms,
        "active_gyms": active_gyms,
        "suspended_gyms": suspended_gyms,
        "approved_emails": approved_emails,
        "pending_access_requests": pending_requests,
        "total_customers": total_customers,
        "active_subscriptions": active_subscriptions,
        "platform_revenue_inr": float(platform_revenue),
        "total_gym_payments_inr": float(gmv),
    }


@router.get("/approved-emails", response_model=list[ApprovedEmailOut])
def list_approved_emails(
    status_filter: ApprovedEmailStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    _admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    q = db.query(ApprovedGymEmail)
    if status_filter:
        q = q.filter(ApprovedGymEmail.status == status_filter)
    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter(
            (ApprovedGymEmail.gym_name.ilike(pattern))
            | (ApprovedGymEmail.email.ilike(pattern))
            | (ApprovedGymEmail.gym_code.ilike(pattern))
        )
    return q.order_by(ApprovedGymEmail.created_at.desc()).all()


@router.post("/approved-emails", response_model=ApprovedEmailOut, status_code=status.HTTP_201_CREATED)
def add_approved_email(
    payload: ApprovedEmailCreate,
    request: Request,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    email = normalize_email(payload.email)
    if db.query(ApprovedGymEmail).filter(ApprovedGymEmail.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That email is already in the approved gym database.",
        )

    gym_code = (payload.gym_code.strip().upper() if payload.gym_code else _next_gym_code(db))
    if db.query(ApprovedGymEmail).filter(ApprovedGymEmail.gym_code == gym_code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Gym ID {gym_code} is already in use.")

    record = ApprovedGymEmail(
        gym_code=gym_code,
        gym_name=payload.gym_name.strip(),
        email=email,
        status=ApprovedEmailStatus.APPROVED,
        notes=payload.notes,
        added_by_user_id=admin.id,
    )
    db.add(record)
    db.flush()

    log_audit(
        db,
        action="APPROVED_EMAIL_ADDED",
        entity_type="approved_gym_email",
        entity_id=record.id,
        actor_user_id=admin.id,
        metadata={"gym_code": gym_code, "email": email, "gym_name": record.gym_name},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(record)
    return record


@router.patch("/approved-emails/{record_id}", response_model=ApprovedEmailOut)
def update_approved_email(
    record_id: str,
    payload: ApprovedEmailUpdate,
    request: Request,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    record = db.query(ApprovedGymEmail).filter(ApprovedGymEmail.id == record_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approved email record not found.")

    if payload.gym_name is not None:
        record.gym_name = payload.gym_name.strip()
    if payload.status is not None:
        record.status = payload.status
    if payload.notes is not None:
        record.notes = payload.notes

    log_audit(
        db,
        action="APPROVED_EMAIL_UPDATED",
        entity_type="approved_gym_email",
        entity_id=record.id,
        actor_user_id=admin.id,
        metadata={"status": record.status.value},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(record)
    return record


@router.delete("/approved-emails/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_approved_email(
    record_id: str,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    record = db.query(ApprovedGymEmail).filter(ApprovedGymEmail.id == record_id).first()
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approved email record not found.")
    if record.claimed_at is not None or record.status == ApprovedEmailStatus.REGISTERED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete an approved email that has already registered a gym. Suspend the gym instead.",
        )
    db.delete(record)
    log_audit(
        db,
        action="APPROVED_EMAIL_DELETED",
        entity_type="approved_gym_email",
        entity_id=record_id,
        actor_user_id=admin.id,
        metadata={"email": record.email, "gym_code": record.gym_code},
    )
    db.commit()


@router.get("/access-requests", response_model=list[AccessRequestOut])
def list_access_requests(
    status_filter: AccessRequestStatus | None = Query(default=None, alias="status"),
    _admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    q = db.query(AccessRequest)
    if status_filter:
        q = q.filter(AccessRequest.status == status_filter)
    return q.order_by(AccessRequest.created_at.desc()).all()


@router.post("/access-requests/{request_id}/approve", response_model=AccessRequestOut)
def approve_access_request(
    request_id: str,
    payload: AccessRequestDecision,
    request: Request,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    req = db.query(AccessRequest).filter(AccessRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Access request not found.")
    if req.status != AccessRequestStatus.PENDING:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Request has already been reviewed.")

    email = normalize_email(req.business_email)
    approved = db.query(ApprovedGymEmail).filter(ApprovedGymEmail.email == email).first()
    if not approved:
        gym_code = (payload.gym_code.strip().upper() if payload.gym_code else _next_gym_code(db))
        if db.query(ApprovedGymEmail).filter(ApprovedGymEmail.gym_code == gym_code).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Gym ID {gym_code} is already in use.")
        approved = ApprovedGymEmail(
            gym_code=gym_code,
            gym_name=req.gym_name,
            email=email,
            status=ApprovedEmailStatus.APPROVED,
            notes=f"Approved from access request ({req.city}, {req.mobile_number})",
            added_by_user_id=admin.id,
        )
        db.add(approved)
        db.flush()
    elif approved.status == ApprovedEmailStatus.PENDING:
        approved.status = ApprovedEmailStatus.APPROVED

    req.status = AccessRequestStatus.APPROVED
    req.reviewed_by_user_id = admin.id
    req.reviewed_at = utc_now()
    req.review_notes = payload.review_notes
    req.approved_email_id = approved.id

    log_audit(
        db,
        action="ACCESS_REQUEST_APPROVED",
        entity_type="access_request",
        entity_id=req.id,
        actor_user_id=admin.id,
        metadata={"gym_code": approved.gym_code, "email": email},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(req)

    settings = get_settings()
    register_url = f"{settings.FRONTEND_URL.rstrip('/')}/register-gym?email={email}"
    send_gym_approved_email(email, req.gym_name, approved.gym_code, register_url)
    return req


@router.post("/access-requests/{request_id}/reject", response_model=AccessRequestOut)
def reject_access_request(
    request_id: str,
    payload: AccessRequestDecision,
    request: Request,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    req = db.query(AccessRequest).filter(AccessRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Access request not found.")
    if req.status != AccessRequestStatus.PENDING:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Request has already been reviewed.")

    req.status = AccessRequestStatus.REJECTED
    req.reviewed_by_user_id = admin.id
    req.reviewed_at = utc_now()
    req.review_notes = payload.review_notes

    log_audit(
        db,
        action="ACCESS_REQUEST_REJECTED",
        entity_type="access_request",
        entity_id=req.id,
        actor_user_id=admin.id,
        metadata={"email": req.business_email, "notes": payload.review_notes},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(req)
    return req


@router.get("/gyms", response_model=list[GymAdminViewOut])
def list_gyms(
    status_filter: GymStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    _admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Gym)
    if status_filter:
        q = q.filter(Gym.status == status_filter)
    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter(
            (Gym.name.ilike(pattern))
            | (Gym.gym_code.ilike(pattern))
            | (Gym.city.ilike(pattern))
            | (Gym.slug.ilike(pattern))
        )
    gyms = q.order_by(Gym.created_at.desc()).all()

    results: list[GymAdminViewOut] = []
    for gym in gyms:
        customer_count = db.query(func.count(Customer.id)).filter(Customer.gym_id == gym.id).scalar() or 0
        latest_sub = (
            db.query(GymSubscription)
            .filter(GymSubscription.gym_id == gym.id)
            .order_by(GymSubscription.ends_at.desc())
            .first()
        )
        results.append(
            GymAdminViewOut(
                id=gym.id,
                gym_code=gym.gym_code,
                slug=gym.slug,
                name=gym.name,
                city=gym.city,
                contact_number=gym.contact_number,
                contact_email=gym.contact_email,
                status=gym.status,
                is_verified=gym.is_verified,
                setup_completed=gym.setup_completed,
                customer_count=customer_count,
                active_subscription_status=latest_sub.status.value if latest_sub else None,
                subscription_ends_at=latest_sub.ends_at if latest_sub else None,
                created_at=gym.created_at,
            )
        )
    return results


@router.patch("/gyms/{gym_id}/status", response_model=GymAdminViewOut)
def update_gym_status(
    gym_id: str,
    payload: GymStatusUpdate,
    request: Request,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    gym = db.query(Gym).filter(Gym.id == gym_id).first()
    if not gym:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gym not found.")

    prev_status = gym.status.value
    gym.status = payload.status
    if payload.is_verified is not None:
        gym.is_verified = payload.is_verified

    log_audit(
        db,
        action=f"GYM_STATUS_{payload.status.value}",
        entity_type="gym",
        entity_id=gym.id,
        actor_user_id=admin.id,
        gym_id=gym.id,
        metadata={"previous": prev_status, "new": payload.status.value, "reason": payload.reason},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(gym)
    customer_count = db.query(func.count(Customer.id)).filter(Customer.gym_id == gym.id).scalar() or 0
    return GymAdminViewOut(
        id=gym.id,
        gym_code=gym.gym_code,
        slug=gym.slug,
        name=gym.name,
        city=gym.city,
        contact_number=gym.contact_number,
        contact_email=gym.contact_email,
        status=gym.status,
        is_verified=gym.is_verified,
        setup_completed=gym.setup_completed,
        customer_count=customer_count,
        created_at=gym.created_at,
    )


@router.get("/subscription-plans", response_model=list[SubscriptionPlanOut])
def list_subscription_plans(
    _admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    return db.query(SubscriptionPlan).order_by(SubscriptionPlan.price_inr.asc()).all()


@router.post("/subscription-plans", response_model=SubscriptionPlanOut, status_code=status.HTTP_201_CREATED)
def create_subscription_plan(
    payload: SubscriptionPlanCreate,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    if db.query(SubscriptionPlan).filter(SubscriptionPlan.name == payload.name.strip()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Plan with this name already exists.")
    plan = SubscriptionPlan(**payload.model_dump())
    db.add(plan)
    db.flush()
    log_audit(
        db,
        action="SUBSCRIPTION_PLAN_CREATED",
        entity_type="subscription_plan",
        entity_id=plan.id,
        actor_user_id=admin.id,
    )
    db.commit()
    db.refresh(plan)
    return plan


@router.get("/subscriptions", response_model=list[GymSubscriptionOut])
def list_gym_subscriptions(
    _admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    subs = db.query(GymSubscription).order_by(GymSubscription.created_at.desc()).all()
    out: list[GymSubscriptionOut] = []
    for sub in subs:
        out.append(
            GymSubscriptionOut(
                id=sub.id,
                gym_id=sub.gym_id,
                gym_name=sub.gym.name if sub.gym else None,
                plan_id=sub.plan_id,
                plan_name=sub.plan.name if sub.plan else None,
                status=sub.status,
                starts_at=sub.starts_at,
                ends_at=sub.ends_at,
                amount_paid=sub.amount_paid,
                notes=sub.notes,
                created_at=sub.created_at,
            )
        )
    return out


@router.post("/gyms/{gym_id}/subscriptions", response_model=GymSubscriptionOut, status_code=status.HTTP_201_CREATED)
def assign_subscription(
    gym_id: str,
    payload: AssignSubscriptionRequest,
    admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    gym = db.query(Gym).filter(Gym.id == gym_id).first()
    if not gym:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gym not found.")
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.id == payload.plan_id).first()
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription plan not found.")

    sub = GymSubscription(
        gym_id=gym.id,
        plan_id=plan.id,
        status=payload.status,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        amount_paid=payload.amount_paid,
        notes=payload.notes,
    )
    db.add(sub)
    db.flush()
    log_audit(
        db,
        action="GYM_SUBSCRIPTION_ASSIGNED",
        entity_type="gym_subscription",
        entity_id=sub.id,
        actor_user_id=admin.id,
        gym_id=gym.id,
        metadata={"plan": plan.name, "status": sub.status.value, "amount": float(sub.amount_paid)},
    )
    db.commit()
    db.refresh(sub)
    return GymSubscriptionOut(
        id=sub.id,
        gym_id=sub.gym_id,
        gym_name=gym.name,
        plan_id=sub.plan_id,
        plan_name=plan.name,
        status=sub.status,
        starts_at=sub.starts_at,
        ends_at=sub.ends_at,
        amount_paid=sub.amount_paid,
        notes=sub.notes,
        created_at=sub.created_at,
    )


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
