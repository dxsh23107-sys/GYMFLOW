from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.security import HEX_COLOR_RE, SLUG_RE
from app.models.enums import (
    AccessRequestStatus,
    ApprovedEmailStatus,
    BillingCycle,
    CustomerStatus,
    FitnessGoal,
    GymStatus,
    MembershipStatus,
    PaymentMethod,
    PaymentStatus,
    ReminderStatus,
    ReminderType,
    SubscriptionStatus,
    UserRole,
    WhatsAppDeliveryStatus,
    WhatsAppMessageType,
)


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth & Registration ---


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserSummary(ORMBase):
    id: str
    role: UserRole
    gym_id: str | None = None
    email: str
    full_name: str
    is_active: bool
    last_login_at: datetime | None = None


class AuthResponse(BaseModel):
    user: UserSummary
    gym_slug: str | None = None
    gym_name: str | None = None
    setup_completed: bool | None = None


class EmailCheckRequest(BaseModel):
    email: EmailStr


class EmailCheckResponse(BaseModel):
    email: str
    status: str  # APPROVED | PENDING | REGISTERED | NOT_FOUND | REVOKED
    message: str
    gym_name: str | None = None
    gym_code: str | None = None
    can_register: bool = False
    can_request_access: bool = False


class SendOtpRequest(BaseModel):
    email: EmailStr


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class VerifyOtpResponse(BaseModel):
    verification_token: str
    email: str
    gym_name: str
    gym_code: str


class CompleteGymSignupRequest(BaseModel):
    email: EmailStr
    verification_token: str = Field(min_length=16, max_length=256)
    owner_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    gym_name: str | None = Field(default=None, min_length=2, max_length=160)
    contact_number: str | None = Field(default=None, max_length=32)

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one letter and one number.")
        return v


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_password_strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one letter and one number.")
        return v


class AccessRequestCreate(BaseModel):
    gym_name: str = Field(min_length=2, max_length=160)
    owner_name: str = Field(min_length=2, max_length=160)
    business_email: EmailStr
    mobile_number: str = Field(min_length=7, max_length=20)
    address: str = Field(min_length=5, max_length=500)
    city: str = Field(min_length=2, max_length=120)
    additional_info: str | None = Field(default=None, max_length=1000)


class AccessRequestOut(ORMBase):
    id: str
    gym_name: str
    owner_name: str
    business_email: str
    mobile_number: str
    address: str
    city: str
    additional_info: str | None
    status: AccessRequestStatus
    review_notes: str | None
    reviewed_at: datetime | None
    approved_email_id: str | None
    created_at: datetime


class AccessRequestDecision(BaseModel):
    review_notes: str | None = Field(default=None, max_length=500)
    gym_code: str | None = Field(default=None, min_length=3, max_length=32)


# --- Super Admin ---


class ApprovedEmailCreate(BaseModel):
    gym_code: str | None = Field(default=None, min_length=3, max_length=32)
    gym_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    notes: str | None = Field(default=None, max_length=500)


class ApprovedEmailUpdate(BaseModel):
    gym_name: str | None = Field(default=None, min_length=2, max_length=160)
    status: ApprovedEmailStatus | None = None
    notes: str | None = Field(default=None, max_length=500)


class ApprovedEmailOut(ORMBase):
    id: str
    gym_code: str
    gym_name: str
    email: str
    status: ApprovedEmailStatus
    notes: str | None
    claimed_at: datetime | None
    created_at: datetime


class GymAdminViewOut(ORMBase):
    id: str
    gym_code: str
    slug: str
    name: str
    city: str | None
    contact_number: str | None
    contact_email: str | None
    status: GymStatus
    is_verified: bool
    setup_completed: bool
    customer_count: int = 0
    active_subscription_status: str | None = None
    subscription_ends_at: date | None = None
    created_at: datetime


class GymStatusUpdate(BaseModel):
    status: GymStatus
    is_verified: bool | None = None
    reason: str | None = Field(default=None, max_length=300)


class SubscriptionPlanCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = None
    price_inr: Decimal = Field(ge=0)
    billing_cycle: BillingCycle = BillingCycle.MONTHLY
    max_customers: int | None = Field(default=None, ge=1)
    features: dict[str, Any] | None = None
    is_active: bool = True


class SubscriptionPlanOut(ORMBase):
    id: str
    name: str
    description: str | None
    price_inr: Decimal
    billing_cycle: BillingCycle
    max_customers: int | None
    features: dict[str, Any] | None
    is_active: bool


class AssignSubscriptionRequest(BaseModel):
    plan_id: str
    status: SubscriptionStatus = SubscriptionStatus.ACTIVE
    starts_at: date
    ends_at: date
    amount_paid: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> "AssignSubscriptionRequest":
        if self.ends_at < self.starts_at:
            raise ValueError("End date must be on or after start date.")
        return self


class GymSubscriptionOut(ORMBase):
    id: str
    gym_id: str
    gym_name: str | None = None
    plan_id: str
    plan_name: str | None = None
    status: SubscriptionStatus
    starts_at: date
    ends_at: date
    amount_paid: Decimal
    notes: str | None
    created_at: datetime


# --- Gym Profile, Branding, Plans, Offers ---


class GymProfileOut(ORMBase):
    id: str
    gym_code: str
    slug: str
    name: str
    description: str | None
    address: str | None
    city: str | None
    contact_number: str | None
    contact_email: str | None
    opening_hours: dict[str, Any] | None
    social_links: dict[str, Any] | None
    logo_url: str | None
    cover_image_url: str | None
    primary_color: str
    secondary_color: str
    background_color: str
    page_theme: dict[str, Any] | None
    status: GymStatus
    is_verified: bool
    setup_completed: bool
    timezone: str
    public_url: str = ""


class GymProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    slug: str | None = Field(default=None, min_length=3, max_length=80)
    description: str | None = Field(default=None, max_length=2000)
    address: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=120)
    contact_number: str | None = Field(default=None, max_length=32)
    contact_email: EmailStr | None = None
    opening_hours: dict[str, Any] | None = None
    social_links: dict[str, Any] | None = None
    setup_completed: bool | None = None

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v: str | None) -> str | None:
        if v is None:
            return v
        normalized = v.strip().lower()
        if not SLUG_RE.match(normalized):
            raise ValueError("Slug may contain only lowercase letters, numbers, and hyphens.")
        return normalized


class GymBrandingUpdate(BaseModel):
    primary_color: str | None = None
    secondary_color: str | None = None
    background_color: str | None = None
    page_theme: dict[str, Any] | None = None

    @field_validator("primary_color", "secondary_color", "background_color")
    @classmethod
    def validate_hex(cls, v: str | None) -> str | None:
        if v is not None and not HEX_COLOR_RE.match(v.strip()):
            raise ValueError("Color must be a valid 6-digit hex code like #0F172A.")
        return v.strip().upper() if v else v


class MembershipPlanCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=600)
    duration_days: int = Field(ge=1, le=3650)
    price_inr: Decimal = Field(ge=0)
    is_active: bool = True
    sort_order: int = 0


class MembershipPlanUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=600)
    duration_days: int | None = Field(default=None, ge=1, le=3650)
    price_inr: Decimal | None = Field(default=None, ge=0)
    is_active: bool | None = None
    sort_order: int | None = None


class MembershipPlanOut(ORMBase):
    id: str
    gym_id: str
    name: str
    description: str | None
    duration_days: int
    price_inr: Decimal
    is_active: bool
    sort_order: int
    created_at: datetime


class OfferCreate(BaseModel):
    plan_id: str | None = None
    name: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=600)
    original_price: Decimal = Field(gt=0)
    discount_percent: Decimal = Field(ge=0, le=95)
    starts_at: date
    expires_at: date
    is_active: bool = True

    @model_validator(mode="after")
    def validate_dates(self) -> "OfferCreate":
        if self.expires_at < self.starts_at:
            raise ValueError("Expiry date must be on or after start date.")
        return self


class OfferUpdate(BaseModel):
    plan_id: str | None = None
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=600)
    original_price: Decimal | None = Field(default=None, gt=0)
    discount_percent: Decimal | None = Field(default=None, ge=0, le=95)
    starts_at: date | None = None
    expires_at: date | None = None
    is_active: bool | None = None


class OfferOut(ORMBase):
    id: str
    gym_id: str
    plan_id: str | None
    name: str
    description: str | None
    original_price: Decimal
    discount_percent: Decimal
    final_price: Decimal
    starts_at: date
    expires_at: date
    is_active: bool
    created_at: datetime


# --- Public Registration ---


class PublicGymPageOut(BaseModel):
    slug: str
    name: str
    description: str | None
    address: str | None
    city: str | None
    contact_number: str | None
    contact_email: str | None
    opening_hours: dict[str, Any] | None
    social_links: dict[str, Any] | None
    logo_url: str | None
    cover_image_url: str | None
    primary_color: str
    secondary_color: str
    background_color: str
    page_theme: dict[str, Any] | None
    membership_plans: list[MembershipPlanOut]
    active_offers: list[OfferOut]


class PublicCustomerRegistrationRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    mobile_number: str = Field(min_length=8, max_length=20)
    age: int = Field(ge=10, le=100)
    gender: str | None = Field(default=None, max_length=32)
    address: str = Field(min_length=3, max_length=500)
    fitness_goal: FitnessGoal
    previous_experience: str | None = Field(default=None, max_length=120)
    preferred_workout_time: str = Field(min_length=2, max_length=64)
    preferred_plan_id: str | None = None
    preferred_start_date: date
    whatsapp_opt_in: bool = False


class PublicRegistrationSuccessOut(BaseModel):
    registration_code: str
    gym_name: str
    customer_name: str
    selected_plan_name: str | None
    preferred_start_date: date
    is_repeat_enquiry: bool
    message: str


# --- Customers, Memberships, Payments ---


class CustomerOut(ORMBase):
    id: str
    gym_id: str
    registration_code: str
    full_name: str
    mobile_number: str
    age: int
    gender: str | None
    address: str
    fitness_goal: FitnessGoal
    previous_experience: str | None
    preferred_workout_time: str
    preferred_plan_id: str | None
    preferred_plan_name: str | None = None
    preferred_start_date: date
    status: CustomerStatus
    whatsapp_opt_in: bool
    notes: str | None
    is_repeat_enquiry: bool
    created_at: datetime


class CustomerUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    mobile_number: str | None = Field(default=None, min_length=8, max_length=20)
    age: int | None = Field(default=None, ge=10, le=100)
    gender: str | None = Field(default=None, max_length=32)
    address: str | None = Field(default=None, max_length=500)
    fitness_goal: FitnessGoal | None = None
    previous_experience: str | None = Field(default=None, max_length=120)
    preferred_workout_time: str | None = Field(default=None, max_length=64)
    preferred_start_date: date | None = None
    status: CustomerStatus | None = None
    whatsapp_opt_in: bool | None = None
    notes: str | None = Field(default=None, max_length=1000)


class EnrollMembershipRequest(BaseModel):
    customer_id: str
    plan_id: str | None = None
    offer_id: str | None = None
    plan_name_snapshot: str | None = Field(default=None, max_length=120)
    start_date: date
    expiry_date: date | None = None
    amount: Decimal | None = Field(default=None, ge=0)
    payment_status: PaymentStatus = PaymentStatus.PAID
    payment_method: PaymentMethod = PaymentMethod.UPI
    reference_no: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=500)


class CustomerMembershipOut(ORMBase):
    id: str
    gym_id: str
    customer_id: str
    customer_name: str | None = None
    plan_id: str | None
    offer_id: str | None
    plan_name_snapshot: str
    start_date: date
    expiry_date: date
    amount: Decimal
    status: MembershipStatus
    created_at: datetime


class PaymentCreate(BaseModel):
    customer_id: str
    customer_membership_id: str | None = None
    amount: Decimal = Field(gt=0)
    payment_status: PaymentStatus = PaymentStatus.PAID
    payment_method: PaymentMethod
    reference_no: str | None = Field(default=None, max_length=120)
    paid_at: date
    notes: str | None = Field(default=None, max_length=500)


class PaymentOut(ORMBase):
    id: str
    gym_id: str
    customer_id: str
    customer_name: str | None = None
    customer_membership_id: str | None
    amount: Decimal
    payment_status: PaymentStatus
    payment_method: PaymentMethod
    reference_no: str | None
    paid_at: date
    notes: str | None
    created_at: datetime


# --- WhatsApp & Reminders ---


class WhatsAppConfigUpdate(BaseModel):
    is_enabled: bool = False
    owner_phone_e164: str | None = Field(default=None, max_length=32)
    phone_number_id: str | None = Field(default=None, max_length=120)
    business_account_id: str | None = Field(default=None, max_length=120)
    access_token: str | None = Field(default=None, max_length=1000)
    admin_alert_template_name: str = Field(default="gymflow_new_registration", max_length=120)
    customer_welcome_template_name: str = Field(default="gymflow_customer_welcome", max_length=120)
    reminder_template_name: str = Field(default="gymflow_membership_reminder", max_length=120)
    send_customer_confirmation: bool = False


class WhatsAppConfigOut(BaseModel):
    is_enabled: bool
    owner_phone_e164: str | None
    phone_number_id: str | None
    business_account_id: str | None
    has_access_token: bool
    access_token_masked: str | None
    admin_alert_template_name: str
    customer_welcome_template_name: str
    reminder_template_name: str
    send_customer_confirmation: bool
    provider_mode: str


class WhatsAppLogOut(ORMBase):
    id: str
    customer_id: str | None
    message_type: WhatsAppMessageType
    recipient_e164: str
    template_name: str | None
    provider_message_id: str | None
    status: WhatsAppDeliveryStatus
    error_message: str | None
    payload_json: dict[str, Any] | None
    created_at: datetime


class RenewalReminderOut(ORMBase):
    id: str
    customer_membership_id: str
    reminder_type: ReminderType
    scheduled_for: date
    sent_at: datetime | None
    status: ReminderStatus
    created_at: datetime


class AuditLogOut(ORMBase):
    id: str
    actor_user_id: str | None
    gym_id: str | None
    action: str
    entity_type: str
    entity_id: str | None
    metadata_json: dict[str, Any] | None
    ip_address: str | None
    created_at: datetime
