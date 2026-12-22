from enum import StrEnum


class UserRole(StrEnum):
    SUPER_ADMIN = "SUPER_ADMIN"
    GYM_ADMIN = "GYM_ADMIN"


class ApprovedEmailStatus(StrEnum):
    APPROVED = "APPROVED"
    PENDING = "PENDING"
    REGISTERED = "REGISTERED"
    REVOKED = "REVOKED"


class AccessRequestStatus(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class VerificationPurpose(StrEnum):
    GYM_SIGNUP_OTP = "GYM_SIGNUP_OTP"
    GYM_INVITE_LINK = "GYM_INVITE_LINK"
    PASSWORD_RESET = "PASSWORD_RESET"


class GymStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"


class BillingCycle(StrEnum):
    MONTHLY = "MONTHLY"
    QUARTERLY = "QUARTERLY"
    YEARLY = "YEARLY"


class SubscriptionStatus(StrEnum):
    TRIAL = "TRIAL"
    ACTIVE = "ACTIVE"
    PAST_DUE = "PAST_DUE"
    CANCELLED = "CANCELLED"


class FitnessGoal(StrEnum):
    WEIGHT_LOSS = "WEIGHT_LOSS"
    MUSCLE_BUILDING = "MUSCLE_BUILDING"
    GENERAL_FITNESS = "GENERAL_FITNESS"
    WEIGHT_GAIN = "WEIGHT_GAIN"
    BODY_TRANSFORMATION = "BODY_TRANSFORMATION"


class CustomerStatus(StrEnum):
    NEW_ENQUIRY = "NEW_ENQUIRY"
    CONTACTED = "CONTACTED"
    INTERESTED = "INTERESTED"
    MEMBERSHIP_PURCHASED = "MEMBERSHIP_PURCHASED"
    NOT_INTERESTED = "NOT_INTERESTED"


class MembershipStatus(StrEnum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class PaymentStatus(StrEnum):
    PENDING = "PENDING"
    PARTIAL = "PARTIAL"
    PAID = "PAID"
    REFUNDED = "REFUNDED"


class PaymentMethod(StrEnum):
    CASH = "CASH"
    UPI = "UPI"
    ONLINE = "ONLINE"


class WhatsAppMessageType(StrEnum):
    ADMIN_NEW_REG = "ADMIN_NEW_REG"
    CUSTOMER_CONFIRMATION = "CUSTOMER_CONFIRMATION"
    RENEWAL_REMINDER = "RENEWAL_REMINDER"


class WhatsAppDeliveryStatus(StrEnum):
    QUEUED = "QUEUED"
    SENT = "SENT"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    SKIPPED_NO_CONSENT = "SKIPPED_NO_CONSENT"


class ReminderType(StrEnum):
    DAYS_7 = "DAYS_7"
    DAYS_3 = "DAYS_3"
    ON_EXPIRY = "ON_EXPIRY"


class ReminderStatus(StrEnum):
    SENT = "SENT"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
