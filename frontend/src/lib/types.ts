export type UserRole = "SUPER_ADMIN" | "GYM_ADMIN";

export interface UserSummary {
  id: string;
  role: UserRole;
  gym_id: string | null;
  email: string;
  full_name: string;
  is_active: boolean;
  last_login_at: string | null;
}

export interface AuthResponse {
  user: UserSummary;
  gym_slug: string | null;
  gym_name: string | null;
  setup_completed: boolean | null;
}

export interface EmailCheckResponse {
  email: string;
  status: "APPROVED" | "PENDING" | "REGISTERED" | "NOT_FOUND" | "REVOKED";
  message: string;
  gym_name: string | null;
  gym_code: string | null;
  can_register: boolean;
  can_request_access: boolean;
}

export interface ApprovedEmail {
  id: string;
  gym_code: string;
  gym_name: string;
  email: string;
  status: "APPROVED" | "PENDING" | "REGISTERED" | "REVOKED";
  notes: string | null;
  claimed_at: string | null;
  created_at: string;
}

export interface AccessRequest {
  id: string;
  gym_name: string;
  owner_name: string;
  business_email: string;
  mobile_number: string;
  address: string;
  city: string;
  additional_info: string | null;
  status: "PENDING" | "APPROVED" | "REJECTED";
  review_notes: string | null;
  reviewed_at: string | null;
  approved_email_id: string | null;
  created_at: string;
}

export interface SuperAdminGym {
  id: string;
  gym_code: string;
  slug: string;
  name: string;
  city: string | null;
  contact_number: string | null;
  contact_email: string | null;
  status: "ACTIVE" | "INACTIVE" | "SUSPENDED";
  is_verified: boolean;
  setup_completed: boolean;
  customer_count: number;
  active_subscription_status: string | null;
  subscription_ends_at: string | null;
  created_at: string;
}

export interface SubscriptionPlan {
  id: string;
  name: string;
  description: string | null;
  price_inr: number;
  billing_cycle: "MONTHLY" | "QUARTERLY" | "YEARLY";
  max_customers: number | null;
  is_active: boolean;
}

export interface GymSubscription {
  id: string;
  gym_id: string;
  gym_name: string | null;
  plan_id: string;
  plan_name: string | null;
  status: "TRIAL" | "ACTIVE" | "PAST_DUE" | "CANCELLED";
  starts_at: string;
  ends_at: string;
  amount_paid: number;
  notes: string | null;
  created_at: string;
}

export interface AuditLog {
  id: string;
  actor_user_id: string | null;
  gym_id: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  metadata_json: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export interface GymProfile {
  id: string;
  gym_code: string;
  slug: string;
  name: string;
  description: string | null;
  address: string | null;
  city: string | null;
  contact_number: string | null;
  contact_email: string | null;
  opening_hours: Record<string, string> | null;
  social_links: Record<string, string> | null;
  logo_url: string | null;
  cover_image_url: string | null;
  primary_color: string;
  secondary_color: string;
  background_color: string;
  page_theme: Record<string, unknown> | null;
  status: "ACTIVE" | "INACTIVE" | "SUSPENDED";
  is_verified: boolean;
  setup_completed: boolean;
  timezone: string;
  public_url: string;
}

export interface MembershipPlan {
  id: string;
  gym_id: string;
  name: string;
  description: string | null;
  duration_days: number;
  price_inr: number;
  is_active: boolean;
  sort_order: number;
  created_at: string;
}

export interface Offer {
  id: string;
  gym_id: string;
  plan_id: string | null;
  name: string;
  description: string | null;
  original_price: number;
  discount_percent: number;
  final_price: number;
  starts_at: string;
  expires_at: string;
  is_active: boolean;
  created_at: string;
}

export type FitnessGoal =
  | "WEIGHT_LOSS"
  | "MUSCLE_BUILDING"
  | "GENERAL_FITNESS"
  | "WEIGHT_GAIN"
  | "BODY_TRANSFORMATION";

export type CustomerStatus =
  | "NEW_ENQUIRY"
  | "CONTACTED"
  | "INTERESTED"
  | "MEMBERSHIP_PURCHASED"
  | "NOT_INTERESTED";

export interface Customer {
  id: string;
  gym_id: string;
  registration_code: string;
  full_name: string;
  mobile_number: string;
  age: number;
  gender: string | null;
  address: string;
  fitness_goal: FitnessGoal;
  previous_experience: string | null;
  preferred_workout_time: string;
  preferred_plan_id: string | null;
  preferred_plan_name: string | null;
  preferred_start_date: string;
  status: CustomerStatus;
  whatsapp_opt_in: boolean;
  notes: string | null;
  is_repeat_enquiry: boolean;
  created_at: string;
}

export interface CustomerMembership {
  id: string;
  gym_id: string;
  customer_id: string;
  customer_name: string | null;
  plan_id: string | null;
  offer_id: string | null;
  plan_name_snapshot: string;
  start_date: string;
  expiry_date: string;
  amount: number;
  status: "ACTIVE" | "EXPIRED" | "CANCELLED";
  created_at: string;
}

export interface Payment {
  id: string;
  gym_id: string;
  customer_id: string;
  customer_name: string | null;
  customer_membership_id: string | null;
  amount: number;
  payment_status: "PENDING" | "PARTIAL" | "PAID" | "REFUNDED";
  payment_method: "CASH" | "UPI" | "ONLINE";
  reference_no: string | null;
  paid_at: string;
  notes: string | null;
  created_at: string;
}

export interface WhatsAppConfig {
  is_enabled: boolean;
  owner_phone_e164: string | null;
  phone_number_id: string | null;
  business_account_id: string | null;
  has_access_token: boolean;
  access_token_masked: string | null;
  admin_alert_template_name: string;
  customer_welcome_template_name: string;
  reminder_template_name: string;
  send_customer_confirmation: boolean;
  provider_mode: string;
}

export interface WhatsAppLog {
  id: string;
  customer_id: string | null;
  message_type: string;
  recipient_e164: string;
  template_name: string | null;
  provider_message_id: string | null;
  status: string;
  error_message: string | null;
  payload_json: Record<string, unknown> | null;
  created_at: string;
}

export interface PublicGymPage {
  slug: string;
  name: string;
  description: string | null;
  address: string | null;
  city: string | null;
  contact_number: string | null;
  contact_email: string | null;
  opening_hours: Record<string, string> | null;
  social_links: Record<string, string> | null;
  logo_url: string | null;
  cover_image_url: string | null;
  primary_color: string;
  secondary_color: string;
  background_color: string;
  page_theme: Record<string, unknown> | null;
  membership_plans: MembershipPlan[];
  active_offers: Offer[];
}
