import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.core.security import utc_now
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
    VerificationPurpose,
    WhatsAppDeliveryStatus,
    WhatsAppMessageType,
)


def _uuid() -> str:
    return str(uuid.uuid4())


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "(role = 'SUPER_ADMIN' AND gym_id IS NULL) OR (role = 'GYM_ADMIN' AND gym_id IS NOT NULL)",
            name="ck_users_role_gym_scope",
        ),
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    role: Mapped[UserRole] = mapped_column(SAEnum(UserRole, name="user_role", native_enum=False), nullable=False)
    gym_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("gyms.id", ondelete="CASCADE"), nullable=True, index=True
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    gym: Mapped["Gym | None"] = relationship("Gym", back_populates="users", foreign_keys=[gym_id])
    refresh_sessions: Mapped[list["RefreshSession"]] = relationship(
        "RefreshSession", back_populates="user", cascade="all, delete-orphan"
    )


class RefreshSession(Base):
    __tablename__ = "refresh_sessions"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    user_agent: Mapped[str | None] = mapped_column(String(500), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="refresh_sessions")


class ApprovedGymEmail(Base, TimestampMixin):
    __tablename__ = "approved_gym_emails"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    gym_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    gym_name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    status: Mapped[ApprovedEmailStatus] = mapped_column(
        SAEnum(ApprovedEmailStatus, name="approved_email_status", native_enum=False),
        default=ApprovedEmailStatus.APPROVED,
        nullable=False,
        index=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    added_by_user_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("users.id", ondelete="SET NULL", use_alter=True, name="fk_approved_email_added_by_user"),
        nullable=True,
    )
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    gym: Mapped["Gym | None"] = relationship("Gym", back_populates="approved_email", uselist=False)


class AccessRequest(Base, TimestampMixin):
    __tablename__ = "access_requests"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    gym_name: Mapped[str] = mapped_column(String(160), nullable=False)
    owner_name: Mapped[str] = mapped_column(String(160), nullable=False)
    business_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    mobile_number: Mapped[str] = mapped_column(String(32), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    additional_info: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[AccessRequestStatus] = mapped_column(
        SAEnum(AccessRequestStatus, name="access_request_status", native_enum=False),
        default=AccessRequestStatus.PENDING,
        nullable=False,
        index=True,
    )
    reviewed_by_user_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_email_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("approved_gym_emails.id", ondelete="SET NULL"), nullable=True
    )


class EmailVerification(Base):
    __tablename__ = "email_verifications"
    __table_args__ = (
        Index("ix_email_verifications_lookup", "email", "purpose", "created_at"),
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    purpose: Mapped[VerificationPurpose] = mapped_column(
        SAEnum(VerificationPurpose, name="verification_purpose", native_enum=False), nullable=False
    )
    code_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    request_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Gym(Base, TimestampMixin):
    __tablename__ = "gyms"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    approved_email_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("approved_gym_emails.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    gym_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    contact_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    opening_hours: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    social_links: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cover_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    primary_color: Mapped[str] = mapped_column(String(16), default="#0F172A", nullable=False)
    secondary_color: Mapped[str] = mapped_column(String(16), default="#2563EB", nullable=False)
    background_color: Mapped[str] = mapped_column(String(16), default="#F8FAFC", nullable=False)
    page_theme: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[GymStatus] = mapped_column(
        SAEnum(GymStatus, name="gym_status", native_enum=False),
        default=GymStatus.ACTIVE,
        nullable=False,
        index=True,
    )
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    setup_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)

    approved_email: Mapped["ApprovedGymEmail"] = relationship("ApprovedGymEmail", back_populates="gym")
    users: Mapped[list["User"]] = relationship("User", back_populates="gym", foreign_keys="User.gym_id")
    whatsapp_config: Mapped["GymWhatsAppConfig | None"] = relationship(
        "GymWhatsAppConfig", back_populates="gym", uselist=False, cascade="all, delete-orphan"
    )
    membership_plans: Mapped[list["MembershipPlan"]] = relationship(
        "MembershipPlan", back_populates="gym", cascade="all, delete-orphan"
    )
    offers: Mapped[list["Offer"]] = relationship("Offer", back_populates="gym", cascade="all, delete-orphan")
    customers: Mapped[list["Customer"]] = relationship("Customer", back_populates="gym", cascade="all, delete-orphan")
    subscriptions: Mapped[list["GymSubscription"]] = relationship(
        "GymSubscription", back_populates="gym", cascade="all, delete-orphan"
    )


class SubscriptionPlan(Base, TimestampMixin):
    __tablename__ = "subscription_plans"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    billing_cycle: Mapped[BillingCycle] = mapped_column(
        SAEnum(BillingCycle, name="billing_cycle", native_enum=False),
        default=BillingCycle.MONTHLY,
        nullable=False,
    )
    max_customers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    features: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class GymSubscription(Base, TimestampMixin):
    __tablename__ = "gym_subscriptions"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    gym_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("gyms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("subscription_plans.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[SubscriptionStatus] = mapped_column(
        SAEnum(SubscriptionStatus, name="subscription_status", native_enum=False),
        default=SubscriptionStatus.TRIAL,
        nullable=False,
        index=True,
    )
    starts_at: Mapped[date] = mapped_column(Date, nullable=False)
    ends_at: Mapped[date] = mapped_column(Date, nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    gym: Mapped["Gym"] = relationship("Gym", back_populates="subscriptions")
    plan: Mapped["SubscriptionPlan"] = relationship("SubscriptionPlan")


class MembershipPlan(Base, TimestampMixin):
    __tablename__ = "membership_plans"
    __table_args__ = (
        Index("ix_membership_plans_gym_active", "gym_id", "is_active", "sort_order"),
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    gym_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("gyms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    price_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    gym: Mapped["Gym"] = relationship("Gym", back_populates="membership_plans")


class Offer(Base, TimestampMixin):
    __tablename__ = "offers"
    __table_args__ = (
        Index("ix_offers_gym_active_dates", "gym_id", "is_active", "starts_at", "expires_at"),
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    gym_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("gyms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("membership_plans.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    final_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    starts_at: Mapped[date] = mapped_column(Date, nullable=False)
    expires_at: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    gym: Mapped["Gym"] = relationship("Gym", back_populates="offers")
    plan: Mapped["MembershipPlan | None"] = relationship("MembershipPlan")


class Customer(Base, TimestampMixin):
    __tablename__ = "customers"
    __table_args__ = (
        Index("ix_customers_gym_status_created", "gym_id", "status", "created_at"),
        Index("ix_customers_gym_mobile", "gym_id", "mobile_number"),
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    gym_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("gyms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    registration_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(32), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    gender: Mapped[str | None] = mapped_column(String(32), nullable=True)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    fitness_goal: Mapped[FitnessGoal] = mapped_column(
        SAEnum(FitnessGoal, name="fitness_goal", native_enum=False), nullable=False
    )
    previous_experience: Mapped[str | None] = mapped_column(String(120), nullable=True)
    preferred_workout_time: Mapped[str] = mapped_column(String(64), nullable=False)
    preferred_plan_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("membership_plans.id", ondelete="SET NULL"), nullable=True
    )
    preferred_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[CustomerStatus] = mapped_column(
        SAEnum(CustomerStatus, name="customer_status", native_enum=False),
        default=CustomerStatus.NEW_ENQUIRY,
        nullable=False,
    )
    whatsapp_opt_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_repeat_enquiry: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    gym: Mapped["Gym"] = relationship("Gym", back_populates="customers")
    preferred_plan: Mapped["MembershipPlan | None"] = relationship("MembershipPlan")
    memberships: Mapped[list["CustomerMembership"]] = relationship(
        "CustomerMembership", back_populates="customer", cascade="all, delete-orphan"
    )
    payments: Mapped[list["Payment"]] = relationship(
        "Payment", back_populates="customer", cascade="all, delete-orphan"
    )


class CustomerMembership(Base, TimestampMixin):
    __tablename__ = "customer_memberships"
    __table_args__ = (
        Index("ix_customer_memberships_gym_expiry", "gym_id", "expiry_date", "status"),
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    gym_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("gyms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("membership_plans.id", ondelete="SET NULL"), nullable=True
    )
    offer_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("offers.id", ondelete="SET NULL"), nullable=True
    )
    plan_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[MembershipStatus] = mapped_column(
        SAEnum(MembershipStatus, name="membership_status", native_enum=False),
        default=MembershipStatus.ACTIVE,
        nullable=False,
    )

    customer: Mapped["Customer"] = relationship("Customer", back_populates="memberships")
    plan: Mapped["MembershipPlan | None"] = relationship("MembershipPlan")
    offer: Mapped["Offer | None"] = relationship("Offer")
    payments: Mapped[list["Payment"]] = relationship("Payment", back_populates="customer_membership")


class Payment(Base, TimestampMixin):
    __tablename__ = "payments"
    __table_args__ = (
        Index("ix_payments_gym_status_paid", "gym_id", "payment_status", "paid_at"),
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    gym_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("gyms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_membership_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("customer_memberships.id", ondelete="SET NULL"), nullable=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    payment_status: Mapped[PaymentStatus] = mapped_column(
        SAEnum(PaymentStatus, name="payment_status", native_enum=False),
        default=PaymentStatus.PAID,
        nullable=False,
    )
    payment_method: Mapped[PaymentMethod] = mapped_column(
        SAEnum(PaymentMethod, name="payment_method", native_enum=False),
        nullable=False,
    )
    reference_no: Mapped[str | None] = mapped_column(String(120), nullable=True)
    paid_at: Mapped[date] = mapped_column(Date, nullable=False)
    recorded_by_user_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="payments")
    customer_membership: Mapped["CustomerMembership | None"] = relationship(
        "CustomerMembership", back_populates="payments"
    )


class GymWhatsAppConfig(Base, TimestampMixin):
    __tablename__ = "gym_whatsapp_configs"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    gym_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("gyms.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    owner_phone_e164: Mapped[str | None] = mapped_column(String(32), nullable=True)
    phone_number_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    business_account_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    encrypted_access_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    admin_alert_template_name: Mapped[str] = mapped_column(
        String(120), default="gymflow_new_registration", nullable=False
    )
    customer_welcome_template_name: Mapped[str] = mapped_column(
        String(120), default="gymflow_customer_welcome", nullable=False
    )
    reminder_template_name: Mapped[str] = mapped_column(
        String(120), default="gymflow_membership_reminder", nullable=False
    )
    send_customer_confirmation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    gym: Mapped["Gym"] = relationship("Gym", back_populates="whatsapp_config")


class WhatsAppLog(Base):
    __tablename__ = "whatsapp_logs"
    __table_args__ = (
        Index("ix_whatsapp_logs_gym_created", "gym_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    gym_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("gyms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    direction: Mapped[str] = mapped_column(String(16), default="OUTBOUND", nullable=False)
    message_type: Mapped[WhatsAppMessageType] = mapped_column(
        SAEnum(WhatsAppMessageType, name="whatsapp_message_type", native_enum=False), nullable=False
    )
    recipient_e164: Mapped[str] = mapped_column(String(32), nullable=False)
    template_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    status: Mapped[WhatsAppDeliveryStatus] = mapped_column(
        SAEnum(WhatsAppDeliveryStatus, name="whatsapp_delivery_status", native_enum=False),
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RenewalReminder(Base):
    __tablename__ = "renewal_reminders"
    __table_args__ = (
        UniqueConstraint(
            "customer_membership_id", "reminder_type", name="uq_renewal_reminder_membership_type"
        ),
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    gym_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("gyms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_membership_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("customer_memberships.id", ondelete="CASCADE"), nullable=False
    )
    reminder_type: Mapped[ReminderType] = mapped_column(
        SAEnum(ReminderType, name="reminder_type", native_enum=False), nullable=False
    )
    scheduled_for: Mapped[date] = mapped_column(Date, nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[ReminderStatus] = mapped_column(
        SAEnum(ReminderStatus, name="reminder_status", native_enum=False), nullable=False
    )
    whatsapp_log_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("whatsapp_logs.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_created", "created_at"),
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    actor_user_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    gym_id: Mapped[str | None] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("gyms.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
