import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_client_ip
from app.core.rate_limit import rate_limiter
from app.core.security import utc_now
from app.models import (
    Customer,
    CustomerStatus,
    Gym,
    GymStatus,
    MembershipPlan,
    Offer,
)
from app.schemas.api import (
    MembershipPlanOut,
    OfferOut,
    PublicCustomerRegistrationRequest,
    PublicGymPageOut,
    PublicRegistrationSuccessOut,
)
from app.services.reminder_service import today_in_app_tz
from app.services.whatsapp_service import (
    send_admin_new_registration_alert,
    send_customer_confirmation,
)

router = APIRouter(prefix="/public", tags=["public"])


def _get_active_gym_by_slug(db: Session, slug: str) -> Gym:
    gym = db.query(Gym).filter(Gym.slug == slug.strip().lower()).first()
    if not gym or gym.status != GymStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This gym registration page is currently unavailable.",
        )
    return gym


def _generate_registration_code(db: Session, gym: Gym) -> str:
    prefix = "".join(ch for ch in gym.gym_code.upper() if ch.isalnum())[:6] or "GYM"
    year = today_in_app_tz().year
    for _ in range(10):
        suffix = secrets.token_hex(3).upper()
        code = f"GF-{prefix}-{year}-{suffix}"
        if not db.query(Customer).filter(Customer.registration_code == code).first():
            return code
    return f"GF-{prefix}-{year}-{secrets.token_hex(5).upper()}"


@router.get("/gyms/{slug}", response_model=PublicGymPageOut)
def get_public_gym_page(slug: str, db: Session = Depends(get_db)):
    gym = _get_active_gym_by_slug(db, slug)
    today = today_in_app_tz()

    plans = (
        db.query(MembershipPlan)
        .filter(MembershipPlan.gym_id == gym.id, MembershipPlan.is_active.is_(True))
        .order_by(MembershipPlan.sort_order.asc(), MembershipPlan.price_inr.asc())
        .all()
    )
    offers = (
        db.query(Offer)
        .filter(
            Offer.gym_id == gym.id,
            Offer.is_active.is_(True),
            Offer.starts_at <= today,
            Offer.expires_at >= today,
        )
        .order_by(Offer.expires_at.asc())
        .all()
    )

    return PublicGymPageOut(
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
        membership_plans=[MembershipPlanOut.model_validate(p) for p in plans],
        active_offers=[OfferOut.model_validate(o) for o in offers],
    )


@router.post("/gyms/{slug}/register", response_model=PublicRegistrationSuccessOut, status_code=status.HTTP_201_CREATED)
def register_customer(
    slug: str,
    payload: PublicCustomerRegistrationRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    rate_limiter.check(f"cust-reg:{slug}:{ip}", limit=15, window_seconds=300)

    gym = _get_active_gym_by_slug(db, slug)

    plan = None
    if payload.preferred_plan_id:
        plan = (
            db.query(MembershipPlan)
            .filter(
                MembershipPlan.id == payload.preferred_plan_id,
                MembershipPlan.gym_id == gym.id,
                MembershipPlan.is_active.is_(True),
            )
            .first()
        )
        if not plan:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected membership plan is no longer available.",
            )

    mobile = payload.mobile_number.strip()
    recent_cutoff = utc_now() - timedelta(hours=24)
    is_repeat = (
        db.query(Customer.id)
        .filter(
            Customer.gym_id == gym.id,
            Customer.mobile_number == mobile,
            Customer.created_at >= recent_cutoff,
        )
        .first()
        is not None
    )

    reg_code = _generate_registration_code(db, gym)
    customer = Customer(
        gym_id=gym.id,
        registration_code=reg_code,
        full_name=payload.full_name.strip(),
        mobile_number=mobile,
        age=payload.age,
        gender=payload.gender.strip() if payload.gender else None,
        address=payload.address.strip(),
        fitness_goal=payload.fitness_goal,
        previous_experience=payload.previous_experience.strip() if payload.previous_experience else None,
        preferred_workout_time=payload.preferred_workout_time.strip(),
        preferred_plan_id=plan.id if plan else None,
        preferred_start_date=payload.preferred_start_date,
        status=CustomerStatus.NEW_ENQUIRY,
        whatsapp_opt_in=payload.whatsapp_opt_in,
        is_repeat_enquiry=is_repeat,
    )
    db.add(customer)
    db.flush()

    plan_name = plan.name if plan else "Not selected"
    send_admin_new_registration_alert(db, gym=gym, customer=customer, plan_name=plan_name)
    send_customer_confirmation(db, gym=gym, customer=customer, plan_name=plan_name)
    db.commit()

    return PublicRegistrationSuccessOut(
        registration_code=reg_code,
        gym_name=gym.name,
        customer_name=customer.full_name,
        selected_plan_name=plan.name if plan else None,
        preferred_start_date=customer.preferred_start_date,
        is_repeat_enquiry=is_repeat,
        message=f"Thank you for registering with {gym.name}! Their team will contact you shortly.",
    )
