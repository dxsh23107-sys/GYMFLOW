import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import {
  CheckCircle2,
  Clock,
  Dumbbell,
  MapPin,
  Phone,
  Sparkles,
  Tag,
} from "lucide-react";
import { apiRequest, formatDate, formatINR } from "../lib/api";
import type { FitnessGoal, PublicGymPage as PublicGymData } from "../lib/types";
import { AlertBanner, Badge, Button, Card, Field, Input, Select, Spinner, Textarea } from "../components/ui";

const FITNESS_GOALS: { value: FitnessGoal; label: string }[] = [
  { value: "WEIGHT_LOSS", label: "Weight Loss" },
  { value: "MUSCLE_BUILDING", label: "Muscle Building" },
  { value: "GENERAL_FITNESS", label: "General Fitness" },
  { value: "WEIGHT_GAIN", label: "Weight Gain" },
  { value: "BODY_TRANSFORMATION", label: "Body Transformation" },
];

export const PublicGymPage: React.FC = () => {
  const { slug } = useParams<{ slug: string }>();
  const [gym, setGym] = useState<PublicGymData | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [form, setForm] = useState({
    full_name: "",
    mobile_number: "",
    age: "24",
    gender: "",
    address: "",
    fitness_goal: "GENERAL_FITNESS" as FitnessGoal,
    previous_experience: "Beginner",
    preferred_workout_time: "Morning (6 AM - 10 AM)",
    preferred_plan_id: "",
    preferred_start_date: new Date().toISOString().slice(0, 10),
    whatsapp_opt_in: true,
  });
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [success, setSuccess] = useState<{
    registration_code: string;
    gym_name: string;
    customer_name: string;
    selected_plan_name: string | null;
    preferred_start_date: string;
    message: string;
  } | null>(null);

  useEffect(() => {
    if (!slug) return;
    setLoading(true);
    apiRequest<PublicGymData>(`/public/gyms/${slug}`)
      .then((data) => {
        setGym(data);
        if (data.membership_plans.length > 0) {
          setForm((prev) => ({ ...prev, preferred_plan_id: data.membership_plans[0].id }));
        }
      })
      .catch((err) => setLoadError(err instanceof Error ? err.message : "Gym page not found."))
      .finally(() => setLoading(false));
  }, [slug]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!slug) return;
    setSubmitError(null);
    setSubmitting(true);
    try {
      const res = await apiRequest<{
        registration_code: string;
        gym_name: string;
        customer_name: string;
        selected_plan_name: string | null;
        preferred_start_date: string;
        message: string;
      }>(`/public/gyms/${slug}/register`, {
        method: "POST",
        body: JSON.stringify({
          ...form,
          age: Number(form.age),
          gender: form.gender || null,
          preferred_plan_id: form.preferred_plan_id || null,
        }),
      });
      setSuccess(res);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Registration failed. Please check your details.");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <Spinner label="Loading gym registration page..." />
      </div>
    );
  }

  if (loadError || !gym) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
        <Card className="max-w-md p-8 text-center">
          <Dumbbell className="mx-auto h-10 w-10 text-slate-400" />
          <h1 className="mt-4 text-lg font-semibold text-slate-900">Gym Page Unavailable</h1>
          <p className="mt-2 text-xs text-slate-500">
            {loadError || "This gym registration link is inactive or does not exist."}
          </p>
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen" style={{ backgroundColor: gym.background_color }}>
      {/* Hero Banner */}
      <div
        className="relative overflow-hidden text-white"
        style={{ backgroundColor: gym.primary_color }}
      >
        {gym.cover_image_url && (
          <img
            src={gym.cover_image_url}
            alt={gym.name}
            className="absolute inset-0 h-full w-full object-cover opacity-30"
          />
        )}
        <div className="relative mx-auto max-w-5xl px-6 py-12 sm:py-16">
          <div className="flex flex-col items-start gap-5 sm:flex-row sm:items-center">
            {gym.logo_url ? (
              <img
                src={gym.logo_url}
                alt={gym.name}
                className="h-20 w-20 rounded-2xl border-2 border-white/25 bg-white object-cover shadow-lg"
              />
            ) : (
              <div
                className="flex h-20 w-20 items-center justify-center rounded-2xl text-white shadow-lg ring-2 ring-white/25"
                style={{ backgroundColor: gym.secondary_color }}
              >
                <Dumbbell className="h-9 w-9" />
              </div>
            )}
            <div className="flex-1">
              <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">{gym.name}</h1>
              {gym.description && (
                <p className="mt-2 max-w-2xl text-sm text-white/85">{gym.description}</p>
              )}
              <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-xs text-white/80">
                {(gym.address || gym.city) && (
                  <span className="inline-flex items-center gap-1.5">
                    <MapPin className="h-3.5 w-3.5" />
                    {[gym.address, gym.city].filter(Boolean).join(", ")}
                  </span>
                )}
                {gym.contact_number && (
                  <span className="inline-flex items-center gap-1.5">
                    <Phone className="h-3.5 w-3.5" /> {gym.contact_number}
                  </span>
                )}
                {gym.opening_hours?.daily && (
                  <span className="inline-flex items-center gap-1.5">
                    <Clock className="h-3.5 w-3.5" /> {gym.opening_hours.daily}
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="mx-auto grid max-w-5xl grid-cols-1 gap-8 px-6 py-10 lg:grid-cols-12">
        {/* Plans & Offers */}
        <div className="space-y-6 lg:col-span-5">
          {gym.active_offers.length > 0 && (
            <div className="space-y-3">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <Sparkles className="h-4 w-4" style={{ color: gym.secondary_color }} />
                Active Promotional Offers
              </h2>
              {gym.active_offers.map((offer) => (
                <Card key={offer.id} className="overflow-hidden border-l-4 p-4" >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-semibold text-slate-900">{offer.name}</p>
                      {offer.description && (
                        <p className="mt-0.5 text-xs text-slate-500">{offer.description}</p>
                      )}
                    </div>
                    <Badge tone="green">{Number(offer.discount_percent)}% OFF</Badge>
                  </div>
                  <div className="mt-3 flex items-baseline gap-2">
                    <span className="text-lg font-semibold text-slate-900 tabular-nums">
                      {formatINR(offer.final_price)}
                    </span>
                    <span className="text-xs text-slate-400 line-through tabular-nums">
                      {formatINR(offer.original_price)}
                    </span>
                    <span className="ml-auto inline-flex items-center gap-1 text-[11px] text-slate-500">
                      <Tag className="h-3 w-3" /> Ends {formatDate(offer.expires_at)}
                    </span>
                  </div>
                </Card>
              ))}
            </div>
          )}

          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">Membership Plans</h2>
            {gym.membership_plans.length === 0 ? (
              <Card className="p-5 text-xs text-slate-500">
                Plans will be shared by the gym team upon enquiry.
              </Card>
            ) : (
              gym.membership_plans.map((plan) => {
                const selected = form.preferred_plan_id === plan.id;
                return (
                  <button
                    key={plan.id}
                    type="button"
                    onClick={() => setForm({ ...form, preferred_plan_id: plan.id })}
                    className={`w-full rounded-xl border bg-white p-4 text-left transition ${
                      selected
                        ? "border-2 shadow-card"
                        : "border-slate-200 hover:border-slate-300"
                    }`}
                    style={selected ? { borderColor: gym.secondary_color } : undefined}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-slate-900">{plan.name}</p>
                        <p className="text-xs text-slate-500">{plan.duration_days} days</p>
                      </div>
                      <span className="text-base font-semibold text-slate-900 tabular-nums">
                        {formatINR(plan.price_inr)}
                      </span>
                    </div>
                    {plan.description && (
                      <p className="mt-1.5 text-xs text-slate-600">{plan.description}</p>
                    )}
                  </button>
                );
              })
            )}
          </div>
        </div>

        {/* Registration Form / Success */}
        <div className="lg:col-span-7">
          <Card className="p-6 sm:p-8 shadow-soft">
            {success ? (
              <div className="space-y-5 py-6 text-center">
                <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
                  <CheckCircle2 className="h-8 w-8" />
                </div>
                <div>
                  <h2 className="text-2xl font-semibold text-slate-900">Registration Successful!</h2>
                  <p className="mt-1.5 text-sm text-slate-600">{success.message}</p>
                </div>
                <div className="mx-auto max-w-sm rounded-xl border border-slate-200 bg-slate-50 p-4 text-left text-xs space-y-2">
                  <div className="flex justify-between">
                    <span className="text-slate-500">Registration ID</span>
                    <span className="font-mono font-semibold text-slate-900">
                      {success.registration_code}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Name</span>
                    <span className="font-medium text-slate-900">{success.customer_name}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Selected Plan</span>
                    <span className="font-medium text-slate-900">
                      {success.selected_plan_name || "To be decided"}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500">Preferred Start</span>
                    <span className="font-medium text-slate-900">
                      {formatDate(success.preferred_start_date)}
                    </span>
                  </div>
                </div>
                <Button variant="outline" onClick={() => setSuccess(null)}>
                  Submit another registration
                </Button>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="space-y-5">
                <div>
                  <h2 className="text-lg font-semibold text-slate-900">Join {gym.name}</h2>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Fill in your details below and the gym team will reach out right away.
                  </p>
                </div>

                {submitError && <AlertBanner tone="error" message={submitError} />}

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <Field label="Full name" required>
                    <Input
                      value={form.full_name}
                      onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                      placeholder="Rahul Patel"
                      required
                    />
                  </Field>
                  <Field label="Mobile number" required>
                    <Input
                      value={form.mobile_number}
                      onChange={(e) => setForm({ ...form, mobile_number: e.target.value })}
                      placeholder="9876543210"
                      required
                    />
                  </Field>
                  <Field label="Age" required>
                    <Input
                      type="number"
                      min={10}
                      max={100}
                      value={form.age}
                      onChange={(e) => setForm({ ...form, age: e.target.value })}
                      required
                    />
                  </Field>
                  <Field label="Gender (optional)">
                    <Select
                      value={form.gender}
                      onChange={(e) => setForm({ ...form, gender: e.target.value })}
                    >
                      <option value="">Prefer not to say</option>
                      <option value="Male">Male</option>
                      <option value="Female">Female</option>
                      <option value="Other">Other</option>
                    </Select>
                  </Field>
                </div>

                <Field label="Address" required>
                  <Textarea
                    value={form.address}
                    onChange={(e) => setForm({ ...form, address: e.target.value })}
                    placeholder="Your area / street address"
                    required
                  />
                </Field>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <Field label="Fitness goal" required>
                    <Select
                      value={form.fitness_goal}
                      onChange={(e) =>
                        setForm({ ...form, fitness_goal: e.target.value as FitnessGoal })
                      }
                    >
                      {FITNESS_GOALS.map((g) => (
                        <option key={g.value} value={g.value}>
                          {g.label}
                        </option>
                      ))}
                    </Select>
                  </Field>
                  <Field label="Previous gym experience">
                    <Select
                      value={form.previous_experience}
                      onChange={(e) => setForm({ ...form, previous_experience: e.target.value })}
                    >
                      <option value="Beginner">Beginner (First time)</option>
                      <option value="Intermediate">Intermediate (6+ months)</option>
                      <option value="Experienced">Experienced (2+ years)</option>
                    </Select>
                  </Field>
                  <Field label="Preferred workout time" required>
                    <Select
                      value={form.preferred_workout_time}
                      onChange={(e) => setForm({ ...form, preferred_workout_time: e.target.value })}
                    >
                      <option value="Morning (6 AM - 10 AM)">Morning (6 AM - 10 AM)</option>
                      <option value="Late Morning (10 AM - 1 PM)">Late Morning (10 AM - 1 PM)</option>
                      <option value="Afternoon (1 PM - 5 PM)">Afternoon (1 PM - 5 PM)</option>
                      <option value="Evening (5 PM - 10 PM)">Evening (5 PM - 10 PM)</option>
                    </Select>
                  </Field>
                  <Field label="Preferred start date" required>
                    <Input
                      type="date"
                      value={form.preferred_start_date}
                      onChange={(e) => setForm({ ...form, preferred_start_date: e.target.value })}
                      required
                    />
                  </Field>
                </div>

                {gym.membership_plans.length > 0 && (
                  <Field label="Selected membership plan">
                    <Select
                      value={form.preferred_plan_id}
                      onChange={(e) => setForm({ ...form, preferred_plan_id: e.target.value })}
                    >
                      <option value="">Decide later</option>
                      {gym.membership_plans.map((plan) => (
                        <option key={plan.id} value={plan.id}>
                          {plan.name} — {formatINR(plan.price_inr)} ({plan.duration_days} days)
                        </option>
                      ))}
                    </Select>
                  </Field>
                )}

                <label className="flex items-start gap-2.5 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
                  <input
                    type="checkbox"
                    checked={form.whatsapp_opt_in}
                    onChange={(e) => setForm({ ...form, whatsapp_opt_in: e.target.checked })}
                    className="mt-0.5 rounded border-slate-300 text-blue-600"
                  />
                  <span>
                    I consent to receive registration confirmations and membership renewal reminders
                    from <strong>{gym.name}</strong> on WhatsApp.
                  </span>
                </label>

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full rounded-xl py-3 text-sm font-semibold text-white shadow-sm transition hover:opacity-95 disabled:opacity-60"
                  style={{ backgroundColor: gym.secondary_color }}
                >
                  {submitting ? "Submitting registration..." : "Complete Registration"}
                </button>
              </form>
            )}
          </Card>
          <p className="mt-4 text-center text-[11px] text-slate-400">
            Powered by <span className="font-semibold text-slate-600">GymFlow</span>
          </p>
        </div>
      </div>
    </div>
  );
};
