from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import get_client_ip, get_current_user
from app.core.rate_limit import rate_limiter
from app.core.security import (
    ACCESS_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    create_access_token,
    generate_otp,
    generate_secure_token,
    hash_password,
    hash_refresh_token,
    hash_secret_value,
    normalize_email,
    slugify,
    utc_now,
    verify_password,
    verify_secret_value,
)
from app.models import (
    AccessRequest,
    AccessRequestStatus,
    ApprovedEmailStatus,
    ApprovedGymEmail,
    EmailVerification,
    Gym,
    GymStatus,
    GymWhatsAppConfig,
    RefreshSession,
    User,
    UserRole,
    VerificationPurpose,
)
from app.schemas.api import (
    AccessRequestCreate,
    AuthResponse,
    CompleteGymSignupRequest,
    EmailCheckRequest,
    EmailCheckResponse,
    ForgotPasswordRequest,
    LoginRequest,
    ResetPasswordRequest,
    SendOtpRequest,
    UserSummary,
    VerifyOtpRequest,
    VerifyOtpResponse,
)
from app.services.audit import log_audit
from app.services.email_service import send_gym_otp_email, send_password_reset_email

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/api/v1/auth")


def _issue_session(db: Session, response: Response, request: Request, user: User) -> AuthResponse:
    settings = get_settings()
    access_token = create_access_token(user.id, user.role.value, user.gym_id)
    raw_refresh = generate_secure_token(48)
    db.add(
        RefreshSession(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_refresh),
            user_agent=(request.headers.get("User-Agent") or "")[:500],
            ip_address=get_client_ip(request),
            expires_at=utc_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    user.last_login_at = utc_now()
    db.commit()
    _set_auth_cookies(response, access_token, raw_refresh)

    gym = db.query(Gym).filter(Gym.id == user.gym_id).first() if user.gym_id else None
    return AuthResponse(
        user=UserSummary.model_validate(user),
        gym_slug=gym.slug if gym else None,
        gym_name=gym.name if gym else None,
        setup_completed=gym.setup_completed if gym else None,
    )


def _ensure_unique_slug(db: Session, base_name: str) -> str:
    base = slugify(base_name)[:90]
    candidate = base
    counter = 2
    while db.query(Gym).filter(Gym.slug == candidate).first():
        candidate = f"{base}-{counter}"
        counter += 1
    return candidate


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    email = normalize_email(payload.email)
    rate_limiter.check(f"login:ip:{ip}", limit=25, window_seconds=300)
    rate_limiter.check(f"login:email:{email}", limit=10, window_seconds=300)

    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact GymFlow support.",
        )
    if user.role == UserRole.GYM_ADMIN and user.gym_id:
        gym = db.query(Gym).filter(Gym.id == user.gym_id).first()
        if gym and gym.status == GymStatus.SUSPENDED:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This gym account is suspended. Contact GymFlow support.",
            )

    log_audit(
        db,
        action="USER_LOGIN",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        gym_id=user.gym_id,
        ip_address=ip,
    )
    return _issue_session(db, response, request, user)


@router.post("/refresh", response_model=AuthResponse)
def refresh_session(request: Request, response: Response, db: Session = Depends(get_db)):
    raw_token = request.cookies.get(REFRESH_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing.")

    token_hash = hash_refresh_token(raw_token)
    session = db.query(RefreshSession).filter(RefreshSession.token_hash == token_hash).first()
    now = utc_now()
    if not session or session.revoked_at is not None:
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session invalid or revoked.")

    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        from datetime import UTC
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        session.revoked_at = now
        db.commit()
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired.")

    user = db.query(User).filter(User.id == session.user_id).first()
    if not user or not user.is_active:
        session.revoked_at = now
        db.commit()
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive.")

    session.revoked_at = now
    return _issue_session(db, response, request, user)


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    raw_token = request.cookies.get(REFRESH_COOKIE_NAME)
    if raw_token:
        session = (
            db.query(RefreshSession)
            .filter(RefreshSession.token_hash == hash_refresh_token(raw_token))
            .first()
        )
        if session and session.revoked_at is None:
            session.revoked_at = utc_now()
            db.commit()
    _clear_auth_cookies(response)
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=AuthResponse)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    gym = db.query(Gym).filter(Gym.id == user.gym_id).first() if user.gym_id else None
    return AuthResponse(
        user=UserSummary.model_validate(user),
        gym_slug=gym.slug if gym else None,
        gym_name=gym.name if gym else None,
        setup_completed=gym.setup_completed if gym else None,
    )


@router.post("/check-email", response_model=EmailCheckResponse)
def check_gym_email(payload: EmailCheckRequest, request: Request, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    rate_limiter.check(f"check-email:{ip}", limit=30, window_seconds=300)

    email = normalize_email(payload.email)
    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        return EmailCheckResponse(
            email=email,
            status="REGISTERED",
            message="This gym email already has an account. Please log in.",
        )

    approved = db.query(ApprovedGymEmail).filter(ApprovedGymEmail.email == email).first()
    if approved:
        if approved.status == ApprovedEmailStatus.REGISTERED or approved.claimed_at is not None:
            return EmailCheckResponse(
                email=email,
                status="REGISTERED",
                message="This gym email already has an account. Please log in.",
                gym_name=approved.gym_name,
                gym_code=approved.gym_code,
            )
        if approved.status == ApprovedEmailStatus.PENDING:
            return EmailCheckResponse(
                email=email,
                status="PENDING",
                message="Your registration request is currently under review.",
                gym_name=approved.gym_name,
                gym_code=approved.gym_code,
            )
        if approved.status == ApprovedEmailStatus.REVOKED:
            return EmailCheckResponse(
                email=email,
                status="REVOKED",
                message="This gym email is no longer eligible for registration. Please contact GymFlow support.",
            )
        return EmailCheckResponse(
            email=email,
            status="APPROVED",
            message="Your gym email is approved! We'll send a verification code to confirm ownership.",
            gym_name=approved.gym_name,
            gym_code=approved.gym_code,
            can_register=True,
        )

    pending_request = (
        db.query(AccessRequest)
        .filter(
            AccessRequest.business_email == email,
            AccessRequest.status == AccessRequestStatus.PENDING,
        )
        .first()
    )
    if pending_request:
        return EmailCheckResponse(
            email=email,
            status="PENDING",
            message="Your registration request is currently under review.",
            gym_name=pending_request.gym_name,
        )

    return EmailCheckResponse(
        email=email,
        status="NOT_FOUND",
        message="Your gym email is not currently registered with GymFlow. You can request access from our team.",
        can_request_access=True,
    )


@router.post("/send-otp")
def send_signup_otp(payload: SendOtpRequest, request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    ip = get_client_ip(request)
    email = normalize_email(payload.email)

    rate_limiter.check(f"otp:ip:{ip}", limit=15, window_seconds=3600)
    rate_limiter.check(
        f"otp:cooldown:{email}",
        limit=1,
        window_seconds=settings.OTP_RESEND_COOLDOWN_SECONDS,
        detail=f"Please wait {settings.OTP_RESEND_COOLDOWN_SECONDS} seconds before requesting another code.",
    )
    rate_limiter.check(
        f"otp:hour:{email}",
        limit=settings.OTP_MAX_PER_HOUR,
        window_seconds=3600,
        detail="Maximum verification code requests reached for this hour. Try again later.",
    )

    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This gym email already has an account. Please log in.",
        )

    approved = db.query(ApprovedGymEmail).filter(ApprovedGymEmail.email == email).first()
    if not approved:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Your gym email is not currently registered with GymFlow. You can request access from our team.",
        )
    if approved.status == ApprovedEmailStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your registration request is currently under review.",
        )
    if approved.status == ApprovedEmailStatus.REGISTERED or approved.claimed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This gym email already has an account. Please log in.",
        )
    if approved.status != ApprovedEmailStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This gym email is not eligible for registration.",
        )

    now = utc_now()
    # Invalidate older active OTPs for this email.
    db.query(EmailVerification).filter(
        EmailVerification.email == email,
        EmailVerification.purpose == VerificationPurpose.GYM_SIGNUP_OTP,
        EmailVerification.consumed_at.is_(None),
    ).update({"consumed_at": now})

    otp = generate_otp(6)
    db.add(
        EmailVerification(
            email=email,
            purpose=VerificationPurpose.GYM_SIGNUP_OTP,
            code_hash=hash_secret_value(otp, salt=f"otp:{email}"),
            max_attempts=settings.OTP_MAX_ATTEMPTS,
            expires_at=now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
            request_ip=ip,
        )
    )
    db.commit()

    send_gym_otp_email(email, approved.gym_name, otp, settings.OTP_EXPIRE_MINUTES)
    return {
        "message": f"Verification code sent to {email}.",
        "expires_in_minutes": settings.OTP_EXPIRE_MINUTES,
        "provider_mode": settings.EMAIL_PROVIDER,
    }


@router.post("/verify-otp", response_model=VerifyOtpResponse)
def verify_signup_otp(payload: VerifyOtpRequest, request: Request, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    email = normalize_email(payload.email)
    rate_limiter.check(f"verify-otp:ip:{ip}", limit=25, window_seconds=600)

    approved = db.query(ApprovedGymEmail).filter(ApprovedGymEmail.email == email).first()
    if not approved or approved.status != ApprovedEmailStatus.APPROVED or approved.claimed_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email is not available for verification.")

    record = (
        db.query(EmailVerification)
        .filter(
            EmailVerification.email == email,
            EmailVerification.purpose == VerificationPurpose.GYM_SIGNUP_OTP,
            EmailVerification.consumed_at.is_(None),
        )
        .order_by(EmailVerification.created_at.desc())
        .first()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No active verification code found. Please request a new code.")

    now = utc_now()
    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        from datetime import UTC
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        record.consumed_at = now
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification code has expired. Please request a new one.")

    if record.attempts >= record.max_attempts:
        record.consumed_at = now
        db.commit()
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many failed attempts. Please request a new code.")

    if not verify_secret_value(payload.otp, record.code_hash, salt=f"otp:{email}"):
        record.attempts += 1
        db.commit()
        remaining = max(0, record.max_attempts - record.attempts)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid verification code. {remaining} attempt(s) remaining.",
        )

    record.consumed_at = now
    raw_token = generate_secure_token(32)
    db.add(
        EmailVerification(
            email=email,
            purpose=VerificationPurpose.GYM_INVITE_LINK,
            code_hash=hash_secret_value(raw_token, salt=f"signup:{email}"),
            max_attempts=1,
            expires_at=now + timedelta(minutes=20),
            request_ip=ip,
        )
    )
    db.commit()

    return VerifyOtpResponse(
        verification_token=raw_token,
        email=email,
        gym_name=approved.gym_name,
        gym_code=approved.gym_code,
    )


@router.post("/complete-gym-signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def complete_gym_signup(
    payload: CompleteGymSignupRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    email = normalize_email(payload.email)

    token_record = (
        db.query(EmailVerification)
        .filter(
            EmailVerification.email == email,
            EmailVerification.purpose == VerificationPurpose.GYM_INVITE_LINK,
            EmailVerification.consumed_at.is_(None),
        )
        .order_by(EmailVerification.created_at.desc())
        .first()
    )
    if not token_record:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification session.")

    now = utc_now()
    expires_at = token_record.expires_at
    if expires_at.tzinfo is None:
        from datetime import UTC
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now or not verify_secret_value(
        payload.verification_token, token_record.code_hash, salt=f"signup:{email}"
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification session.")

    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This gym email already has an account.")

    approved = db.query(ApprovedGymEmail).filter(ApprovedGymEmail.email == email).first()
    if not approved or approved.status != ApprovedEmailStatus.APPROVED or approved.claimed_at is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This gym has already been claimed or revoked.")

    gym_name = (payload.gym_name or approved.gym_name).strip()
    gym = Gym(
        approved_email_id=approved.id,
        gym_code=approved.gym_code,
        slug=_ensure_unique_slug(db, gym_name),
        name=gym_name,
        contact_email=email,
        contact_number=payload.contact_number,
        status=GymStatus.ACTIVE,
        is_verified=True,
        setup_completed=False,
    )
    db.add(gym)
    db.flush()

    db.add(GymWhatsAppConfig(gym_id=gym.id, owner_phone_e164=payload.contact_number))

    # Role is strictly hardcoded to GYM_ADMIN — Super Admin can NEVER be created via public signup.
    user = User(
        role=UserRole.GYM_ADMIN,
        gym_id=gym.id,
        email=email,
        full_name=payload.owner_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        email_verified_at=now,
    )
    db.add(user)
    db.flush()

    approved.status = ApprovedEmailStatus.REGISTERED
    approved.claimed_at = now
    token_record.consumed_at = now

    log_audit(
        db,
        action="GYM_ACCOUNT_CREATED",
        entity_type="gym",
        entity_id=gym.id,
        actor_user_id=user.id,
        gym_id=gym.id,
        metadata={"gym_code": gym.gym_code, "email": email},
        ip_address=ip,
    )
    return _issue_session(db, response, request, user)


@router.post("/request-access", status_code=status.HTTP_201_CREATED)
def submit_access_request(payload: AccessRequestCreate, request: Request, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    rate_limiter.check(f"access-req:ip:{ip}", limit=10, window_seconds=3600)

    email = normalize_email(payload.business_email)
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This gym email already has an account. Please log in.",
        )

    existing_pending = (
        db.query(AccessRequest)
        .filter(
            AccessRequest.business_email == email,
            AccessRequest.status == AccessRequestStatus.PENDING,
        )
        .first()
    )
    if existing_pending:
        return {
            "id": existing_pending.id,
            "status": existing_pending.status.value,
            "message": "Your registration request is currently under review.",
        }

    req = AccessRequest(
        gym_name=payload.gym_name.strip(),
        owner_name=payload.owner_name.strip(),
        business_email=email,
        mobile_number=payload.mobile_number.strip(),
        address=payload.address.strip(),
        city=payload.city.strip(),
        additional_info=payload.additional_info.strip() if payload.additional_info else None,
        status=AccessRequestStatus.PENDING,
    )
    db.add(req)
    db.flush()
    log_audit(
        db,
        action="ACCESS_REQUEST_SUBMITTED",
        entity_type="access_request",
        entity_id=req.id,
        metadata={"gym_name": req.gym_name, "email": email, "city": req.city},
        ip_address=ip,
    )
    db.commit()
    return {
        "id": req.id,
        "status": req.status.value,
        "message": "Access request submitted! Our team will review your gym and email you once approved.",
    }


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    ip = get_client_ip(request)
    email = normalize_email(payload.email)
    rate_limiter.check(f"forgot:ip:{ip}", limit=10, window_seconds=3600)
    rate_limiter.check(f"forgot:email:{email}", limit=4, window_seconds=3600)

    user = db.query(User).filter(User.email == email, User.is_active.is_(True)).first()
    if user:
        now = utc_now()
        db.query(EmailVerification).filter(
            EmailVerification.email == email,
            EmailVerification.purpose == VerificationPurpose.PASSWORD_RESET,
            EmailVerification.consumed_at.is_(None),
        ).update({"consumed_at": now})

        raw_token = generate_secure_token(32)
        db.add(
            EmailVerification(
                email=email,
                purpose=VerificationPurpose.PASSWORD_RESET,
                code_hash=hash_secret_value(raw_token, salt=f"reset:{email}"),
                max_attempts=1,
                expires_at=now + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
                request_ip=ip,
            )
        )
        db.commit()
        reset_url = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?email={email}&token={raw_token}"
        send_password_reset_email(email, reset_url, settings.PASSWORD_RESET_EXPIRE_MINUTES)

    # Always return generic message to avoid account enumeration.
    return {"message": "If an account exists for that email, a password reset link has been sent."}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    email = normalize_email(payload.email)
    rate_limiter.check(f"reset:ip:{ip}", limit=15, window_seconds=900)

    record = (
        db.query(EmailVerification)
        .filter(
            EmailVerification.email == email,
            EmailVerification.purpose == VerificationPurpose.PASSWORD_RESET,
            EmailVerification.consumed_at.is_(None),
        )
        .order_by(EmailVerification.created_at.desc())
        .first()
    )
    now = utc_now()
    if not record:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired password reset link.")

    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        from datetime import UTC
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now or not verify_secret_value(payload.token, record.code_hash, salt=f"reset:{email}"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired password reset link.")

    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired password reset link.")

    user.password_hash = hash_password(payload.new_password)
    record.consumed_at = now
    # Revoke all active refresh sessions so stolen sessions cannot persist after a reset.
    db.query(RefreshSession).filter(
        RefreshSession.user_id == user.id,
        RefreshSession.revoked_at.is_(None),
    ).update({"revoked_at": now})

    log_audit(
        db,
        action="PASSWORD_RESET_COMPLETED",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        gym_id=user.gym_id,
        ip_address=ip,
    )
    db.commit()
    return {"message": "Password updated successfully. Please log in with your new password."}
