import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  BarChart3,
  Bell,
  Copy,
  CreditCard,
  Download,
  ExternalLink,
  LayoutDashboard,
  LogOut,
  MessageCircle,
  Palette,
  Plus,
  QrCode,
  Search,
  Sparkles,
  Tag,
  Trash2,
  Upload,
  Users,
} from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { apiRequest, formatDate, formatINR, humanizeEnum } from "../lib/api";
import type {
  Customer,
  CustomerMembership,
  CustomerStatus,
  GymProfile,
  MembershipPlan,
  Offer,
  Payment,
  PaymentMethod,
  WhatsAppConfig,
  WhatsAppLog,
} from "../lib/types";
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  EmptyState,
  Field,
  GymFlowLogo,
  Input,
  Modal,
  Select,
  Spinner,
  StatCard,
  Textarea,
  statusTone,
} from "../components/ui";

type Tab =
  | "overview"
  | "customers"
  | "payments"
  | "plans"
  | "offers"
  | "profile"
  | "qr"
  | "whatsapp"
  | "reports";

const CUSTOMER_STATUSES: CustomerStatus[] = [
  "NEW_ENQUIRY",
  "CONTACTED",
  "INTERESTED",
  "MEMBERSHIP_PURCHASED",
  "NOT_INTERESTED",
];

export const GymAdminDashboard: React.FC = () => {
  const { session, logout } = useAuth();
  const [params, setParams] = useSearchParams();
  const initialTab = (params.get("tab") as Tab) || "overview";
  const [tab, setTab] = useState<Tab>(initialTab);
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState<{ tone: "success" | "error"; message: string } | null>(null);

  const [overview, setOverview] = useState<Record<string, unknown>>({});
  const [profile, setProfile] = useState<GymProfile | null>(null);
  const [plans, setPlans] = useState<MembershipPlan[]>([]);
  const [offers, setOffers] = useState<Offer[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [memberships, setMemberships] = useState<CustomerMembership[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [waConfig, setWaConfig] = useState<WhatsAppConfig | null>(null);
  const [waTokenInput, setWaTokenInput] = useState("");
  const [waLogs, setWaLogs] = useState<WhatsAppLog[]>([]);
  const [reports, setReports] = useState<{
    total_leads: number;
    converted_members: number;
    conversion_rate_percent: number;
    total_revenue_inr: number;
    by_status: { status: string; count: number }[];
    by_goal: { goal: string; count: number }[];
    revenue_by_method: { method: string; amount: number }[];
  } | null>(null);

  const [custSearch, setCustSearch] = useState("");
  const [custFilter, setCustFilter] = useState("");
  const [selectedCustomer, setSelectedCustomer] = useState<Customer | null>(null);

  // Modals
  const [planModal, setPlanModal] = useState(false);
  const [planForm, setPlanForm] = useState({ name: "", description: "", duration_days: "30", price_inr: "999", is_active: true });

  const [offerModal, setOfferModal] = useState(false);
  const [offerForm, setOfferForm] = useState({
    name: "",
    description: "",
    plan_id: "",
    original_price: "2499",
    discount_percent: "20",
    starts_at: new Date().toISOString().slice(0, 10),
    expires_at: new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 10),
    is_active: true,
  });

  const [enrollCustomer, setEnrollCustomer] = useState<Customer | null>(null);
  const [enrollForm, setEnrollForm] = useState({
    plan_id: "",
    start_date: new Date().toISOString().slice(0, 10),
    amount: "",
    payment_method: "UPI" as PaymentMethod,
    reference_no: "",
  });

  const notify = (tone: "success" | "error", message: string) => {
    setBanner({ tone, message });
    setTimeout(() => setBanner(null), 4000);
  };

  const changeTab = (next: Tab) => {
    setTab(next);
    setParams({ tab: next });
  };

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [ov, pr, pl, ofr, cu, mem, pay, wa, wlogs, rep] = await Promise.all([
        apiRequest<Record<string, unknown>>("/gym/overview"),
        apiRequest<GymProfile>("/gym/profile"),
        apiRequest<MembershipPlan[]>("/gym/plans"),
        apiRequest<Offer[]>("/gym/offers"),
        apiRequest<Customer[]>("/gym/customers"),
        apiRequest<CustomerMembership[]>("/gym/memberships"),
        apiRequest<Payment[]>("/gym/payments"),
        apiRequest<WhatsAppConfig>("/gym/whatsapp/config"),
        apiRequest<WhatsAppLog[]>("/gym/whatsapp/logs"),
        apiRequest<{
          total_leads: number;
          converted_members: number;
          conversion_rate_percent: number;
          total_revenue_inr: number;
          by_status: { status: string; count: number }[];
          by_goal: { goal: string; count: number }[];
          revenue_by_method: { method: string; amount: number }[];
        }>("/gym/reports"),
      ]);
      setOverview(ov);
      setProfile(pr);
      setPlans(pl);
      setOffers(ofr);
      setCustomers(cu);
      setMemberships(mem);
      setPayments(pay);
      setWaConfig(wa);
      setWaLogs(wlogs);
      setReports(rep);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Failed to load gym dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    try {
      const updated = await apiRequest<GymProfile>("/gym/profile", {
        method: "PATCH",
        body: JSON.stringify({
          name: profile.name,
          slug: profile.slug,
          description: profile.description,
          address: profile.address,
          city: profile.city,
          contact_number: profile.contact_number,
          contact_email: profile.contact_email,
          opening_hours: profile.opening_hours,
          social_links: profile.social_links,
          setup_completed: true,
        }),
      });
      await apiRequest<GymProfile>("/gym/branding", {
        method: "PATCH",
        body: JSON.stringify({
          primary_color: profile.primary_color,
          secondary_color: profile.secondary_color,
          background_color: profile.background_color,
        }),
      });
      setProfile(updated);
      notify("success", "Gym profile & branding saved.");
      loadAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Save failed.");
    }
  };

  const handleImageUpload = async (kind: "logo" | "cover", file: File | null) => {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const updated = await apiRequest<GymProfile>(`/gym/upload/${kind}`, {
        method: "POST",
        body: fd,
      });
      setProfile(updated);
      notify("success", `${kind === "logo" ? "Logo" : "Cover banner"} updated.`);
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Image upload failed.");
    }
  };

  const handleCreatePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/gym/plans", {
        method: "POST",
        body: JSON.stringify({
          name: planForm.name,
          description: planForm.description || null,
          duration_days: Number(planForm.duration_days),
          price_inr: Number(planForm.price_inr),
          is_active: planForm.is_active,
        }),
      });
      setPlanModal(false);
      setPlanForm({ name: "", description: "", duration_days: "30", price_inr: "999", is_active: true });
      notify("success", "Membership plan created.");
      loadAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Plan creation failed.");
    }
  };

  const handleTogglePlan = async (plan: MembershipPlan) => {
    await apiRequest(`/gym/plans/${plan.id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: !plan.is_active }),
    });
    loadAll();
  };

  const handleDeletePlan = async (id: string) => {
    if (!confirm("Delete this membership plan?")) return;
    await apiRequest(`/gym/plans/${id}`, { method: "DELETE" });
    loadAll();
  };

  const handleCreateOffer = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/gym/offers", {
        method: "POST",
        body: JSON.stringify({
          ...offerForm,
          plan_id: offerForm.plan_id || null,
          original_price: Number(offerForm.original_price),
          discount_percent: Number(offerForm.discount_percent),
        }),
      });
      setOfferModal(false);
      notify("success", "Promotional offer created.");
      loadAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Offer creation failed.");
    }
  };

  const handleDeleteOffer = async (id: string) => {
    if (!confirm("Delete this promotional offer?")) return;
    await apiRequest(`/gym/offers/${id}`, { method: "DELETE" });
    loadAll();
  };

  const handleCustomerStatus = async (customerId: string, status: CustomerStatus) => {
    try {
      await apiRequest(`/gym/customers/${customerId}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      notify("success", `Status updated to ${humanizeEnum(status)}.`);
      loadAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Update failed.");
    }
  };

  const handleDeleteCustomer = async (id: string) => {
    if (!confirm("Delete this customer record permanently?")) return;
    await apiRequest(`/gym/customers/${id}`, { method: "DELETE" });
    setSelectedCustomer(null);
    notify("success", "Customer record deleted.");
    loadAll();
  };

  const handleEnroll = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!enrollCustomer) return;
    try {
      const selectedPlan = plans.find((p) => p.id === enrollForm.plan_id);
      await apiRequest("/gym/memberships", {
        method: "POST",
        body: JSON.stringify({
          customer_id: enrollCustomer.id,
          plan_id: enrollForm.plan_id || null,
          start_date: enrollForm.start_date,
          amount: enrollForm.amount ? Number(enrollForm.amount) : selectedPlan?.price_inr,
          payment_method: enrollForm.payment_method,
          payment_status: "PAID",
          reference_no: enrollForm.reference_no || null,
        }),
      });
      setEnrollCustomer(null);
      notify("success", "Membership enrolled and payment recorded.");
      loadAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Enrollment failed.");
    }
  };

  const handleSaveWhatsApp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!waConfig) return;
    try {
      const updated = await apiRequest<WhatsAppConfig>("/gym/whatsapp/config", {
        method: "PUT",
        body: JSON.stringify({
          is_enabled: waConfig.is_enabled,
          owner_phone_e164: waConfig.owner_phone_e164,
          phone_number_id: waConfig.phone_number_id,
          business_account_id: waConfig.business_account_id,
          access_token: waTokenInput || undefined,
          admin_alert_template_name: waConfig.admin_alert_template_name,
          customer_welcome_template_name: waConfig.customer_welcome_template_name,
          reminder_template_name: waConfig.reminder_template_name,
          send_customer_confirmation: waConfig.send_customer_confirmation,
        }),
      });
      setWaConfig(updated);
      setWaTokenInput("");
      notify("success", "WhatsApp settings saved.");
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Save failed.");
    }
  };

  const handleTestWhatsApp = async () => {
    try {
      const res = await apiRequest<{ status: string; provider_message_id: string }>("/gym/whatsapp/test", {
        method: "POST",
      });
      notify("success", `Test alert ${res.status} (${res.provider_message_id || "logged"}).`);
      loadAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Test failed.");
    }
  };

  const handleRunReminders = async () => {
    try {
      const res = await apiRequest<{ sent: number; skipped: number; already_processed: number }>(
        "/gym/reminders/run",
        { method: "POST" }
      );
      notify(
        "success",
        `Reminders complete — Sent: ${res.sent}, Skipped (no opt-in): ${res.skipped}, Duplicates blocked: ${res.already_processed}.`
      );
      loadAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Reminder run failed.");
    }
  };

  const navItems: { id: Tab; label: string; icon: React.ReactNode }[] = [
    { id: "overview", label: "Overview", icon: <LayoutDashboard className="h-4 w-4" /> },
    { id: "customers", label: "Customers", icon: <Users className="h-4 w-4" /> },
    { id: "payments", label: "Memberships & Pay", icon: <CreditCard className="h-4 w-4" /> },
    { id: "plans", label: "Plans", icon: <Tag className="h-4 w-4" /> },
    { id: "offers", label: "Offers", icon: <Sparkles className="h-4 w-4" /> },
    { id: "profile", label: "Profile & Brand", icon: <Palette className="h-4 w-4" /> },
    { id: "qr", label: "QR Code", icon: <QrCode className="h-4 w-4" /> },
    { id: "whatsapp", label: "WhatsApp", icon: <MessageCircle className="h-4 w-4" /> },
    { id: "reports", label: "Reports", icon: <BarChart3 className="h-4 w-4" /> },
  ];

  const filteredCustomers = customers.filter((c) => {
    const matchesStatus = !custFilter || c.status === custFilter;
    const q = custSearch.trim().toLowerCase();
    const matchesSearch =
      !q ||
      c.full_name.toLowerCase().includes(q) ||
      c.mobile_number.toLowerCase().includes(q) ||
      c.registration_code.toLowerCase().includes(q);
    return matchesStatus && matchesSearch;
  });

  const publicUrl = profile?.public_url || `${window.location.origin}/gym/${profile?.slug || ""}`;

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-white lg:flex">
        <div className="flex h-16 items-center border-b border-slate-100 px-5">
          <GymFlowLogo size="sm" />
        </div>
        <div className="border-b border-slate-100 px-5 py-3">
          <p className="truncate text-sm font-semibold text-slate-900">{profile?.name || session?.gym_name}</p>
          <p className="font-mono text-[11px] text-slate-400">{profile?.gym_code}</p>
        </div>
        <nav className="flex-1 space-y-1 p-3">
          {navItems.map((item) => (
            <button
              key={item.id}
              onClick={() => changeTab(item.id)}
              className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition ${
                tab === item.id
                  ? "bg-slate-900 text-white shadow-sm"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              {item.icon}
              {item.label}
            </button>
          ))}
        </nav>
        <div className="border-t border-slate-100 p-4">
          <Button variant="outline" size="sm" className="w-full" onClick={logout}>
            <LogOut className="h-3.5 w-3.5" /> Sign out
          </Button>
        </div>
      </aside>

      <main className="flex-1 overflow-x-hidden">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/90 px-6 backdrop-blur">
          <div>
            <h1 className="text-base font-semibold text-slate-900">
              {navItems.find((n) => n.id === tab)?.label}
            </h1>
            <p className="text-[11px] text-slate-500">Gym Admin Dashboard</p>
          </div>
          {profile && (
            <div className="flex items-center gap-2">
              <a href={`/gym/${profile.slug}`} target="_blank" rel="noreferrer">
                <Button variant="outline" size="sm">
                  <ExternalLink className="h-3.5 w-3.5" /> Open Registration Page
                </Button>
              </a>
            </div>
          )}
        </header>

        <div className="flex gap-2 overflow-x-auto border-b border-slate-200 bg-white px-4 py-2 lg:hidden">
          {navItems.map((item) => (
            <button
              key={item.id}
              onClick={() => changeTab(item.id)}
              className={`shrink-0 rounded-lg px-3 py-1.5 text-xs font-medium ${
                tab === item.id ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-600"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="mx-auto max-w-6xl space-y-6 p-6">
          {banner && <AlertBanner tone={banner.tone} message={banner.message} />}

          {loading ? (
            <Spinner label="Loading your gym workspace..." />
          ) : tab === "overview" ? (
            <>
              {profile && !profile.setup_completed && (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-blue-200 bg-blue-50 p-4">
                  <div>
                    <p className="text-sm font-semibold text-blue-900">Finish setting up your gym</p>
                    <p className="text-xs text-blue-700">Add your logo, branding colors, plans, and WhatsApp alert number to go live.</p>
                  </div>
                  <Button size="sm" variant="secondary" onClick={() => changeTab("profile")}>Complete Setup</Button>
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard label="Total Enquiries" value={Number(overview.total_customers || 0)} sublabel={`${Number(overview.new_enquiries || 0)} new`} icon={<Users className="h-4 w-4" />} accent="bg-blue-50 text-blue-600" />
                <StatCard label="Active Members" value={Number(overview.active_members || 0)} sublabel={`${Number(overview.expiring_within_7_days || 0)} expiring in 7d`} icon={<Bell className="h-4 w-4" />} accent="bg-emerald-50 text-emerald-600" />
                <StatCard label="Collected Revenue" value={formatINR(Number(overview.total_revenue_inr || 0))} sublabel="Recorded paid payments" icon={<CreditCard className="h-4 w-4" />} accent="bg-violet-50 text-violet-600" />
                <StatCard label="Live Plans & Offers" value={`${Number(overview.active_plans || 0)} / ${Number(overview.active_offers || 0)}`} sublabel="Shown on your gym page" icon={<Sparkles className="h-4 w-4" />} accent="bg-amber-50 text-amber-600" />
              </div>

              <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
                <Card className="p-5 lg:col-span-2">
                  <div className="mb-4 flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-slate-900">Recent Registrations</h2>
                    <button onClick={() => changeTab("customers")} className="text-xs font-medium text-blue-600 hover:underline">Manage CRM</button>
                  </div>
                  {customers.length === 0 ? (
                    <EmptyState
                      icon={<Users className="h-5 w-5" />}
                      title="No registrations yet"
                      description="Share your unique QR code or gym link to start capturing leads automatically."
                      action={<Button size="sm" onClick={() => changeTab("qr")}>View QR Code</Button>}
                    />
                  ) : (
                    <div className="divide-y divide-slate-100">
                      {customers.slice(0, 5).map((c) => (
                        <div key={c.id} className="flex items-center justify-between py-3">
                          <div>
                            <p className="text-sm font-medium text-slate-900">{c.full_name}</p>
                            <p className="text-xs text-slate-500">{c.mobile_number} · {humanizeEnum(c.fitness_goal)}</p>
                          </div>
                          <Badge tone={statusTone(c.status)}>{humanizeEnum(c.status)}</Badge>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                <Card className="p-5 space-y-4">
                  <h2 className="text-sm font-semibold text-slate-900">Your Public Link</h2>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 font-mono text-xs text-slate-700 break-all">
                    {publicUrl}
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <Button size="sm" variant="outline" onClick={() => { navigator.clipboard.writeText(publicUrl); notify("success", "Registration link copied!"); }}>
                      <Copy className="h-3.5 w-3.5" /> Copy
                    </Button>
                    <Button size="sm" onClick={() => changeTab("qr")}>
                      <QrCode className="h-3.5 w-3.5" /> QR Code
                    </Button>
                  </div>
                </Card>
              </div>
            </>
          ) : tab === "customers" ? (
            <Card className="overflow-hidden">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-4">
                <div className="relative w-full max-w-xs">
                  <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <Input className="pl-9" placeholder="Search name, phone, or ID..." value={custSearch} onChange={(e) => setCustSearch(e.target.value)} />
                </div>
                <Select className="w-48" value={custFilter} onChange={(e) => setCustFilter(e.target.value)}>
                  <option value="">All statuses</option>
                  {CUSTOMER_STATUSES.map((s) => (
                    <option key={s} value={s}>{humanizeEnum(s)}</option>
                  ))}
                </Select>
              </div>
              {filteredCustomers.length === 0 ? (
                <div className="p-8">
                  <EmptyState icon={<Users className="h-5 w-5" />} title="No matching customers" description="Share your QR code to bring in customer enquiries." />
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-100 bg-slate-50 text-[11px] uppercase text-slate-500">
                      <tr>
                        <th className="px-4 py-3">Customer</th>
                        <th className="px-4 py-3">Goal & Timing</th>
                        <th className="px-4 py-3">Plan</th>
                        <th className="px-4 py-3">Status</th>
                        <th className="px-4 py-3 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {filteredCustomers.map((c) => (
                        <tr key={c.id} className="hover:bg-slate-50/70">
                          <td className="px-4 py-3">
                            <p className="font-medium text-slate-900">
                              {c.full_name}{" "}
                              {c.is_repeat_enquiry && <Badge tone="amber">Repeat</Badge>}
                            </p>
                            <p className="text-xs text-slate-500">{c.mobile_number} · <span className="font-mono">{c.registration_code}</span></p>
                          </td>
                          <td className="px-4 py-3 text-xs text-slate-600">
                            <p>{humanizeEnum(c.fitness_goal)}</p>
                            <p className="text-slate-400">{c.preferred_workout_time}</p>
                          </td>
                          <td className="px-4 py-3 text-xs text-slate-600">{c.preferred_plan_name || "—"}</td>
                          <td className="px-4 py-3">
                            <Select
                              className="w-44 py-1 text-xs"
                              value={c.status}
                              onChange={(e) => handleCustomerStatus(c.id, e.target.value as CustomerStatus)}
                            >
                              {CUSTOMER_STATUSES.map((s) => (
                                <option key={s} value={s}>{humanizeEnum(s)}</option>
                              ))}
                            </Select>
                          </td>
                          <td className="px-4 py-3 text-right whitespace-nowrap space-x-1">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => {
                                setEnrollCustomer(c);
                                const defPlan = plans.find((p) => p.id === c.preferred_plan_id) || plans[0];
                                setEnrollForm({
                                  plan_id: defPlan?.id || "",
                                  start_date: c.preferred_start_date,
                                  amount: defPlan ? String(defPlan.price_inr) : "",
                                  payment_method: "UPI",
                                  reference_no: "",
                                });
                              }}
                            >
                              Enroll
                            </Button>
                            <Button size="sm" variant="ghost" onClick={() => setSelectedCustomer(c)}>View</Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          ) : tab === "payments" ? (
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-xs text-slate-500">Track active memberships, expiry dates, and Cash / UPI / Online payments.</p>
                <Button size="sm" variant="outline" onClick={handleRunReminders}>
                  <Bell className="h-3.5 w-3.5" /> Run Renewal Reminders (7d / 3d / 0d)
                </Button>
              </div>
              <Card className="overflow-hidden">
                <div className="border-b border-slate-100 px-5 py-3 text-sm font-semibold text-slate-900">Active & Recent Memberships</div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-100 bg-slate-50 text-[11px] uppercase text-slate-500">
                      <tr>
                        <th className="px-4 py-3">Member</th>
                        <th className="px-4 py-3">Plan</th>
                        <th className="px-4 py-3">Start</th>
                        <th className="px-4 py-3">Expiry</th>
                        <th className="px-4 py-3">Amount</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {memberships.length === 0 ? (
                        <tr><td colSpan={6} className="px-4 py-8 text-center text-xs text-slate-500">No memberships enrolled yet. Click "Enroll" on a customer in the CRM.</td></tr>
                      ) : memberships.map((m) => (
                        <tr key={m.id}>
                          <td className="px-4 py-3 font-medium text-slate-900">{m.customer_name}</td>
                          <td className="px-4 py-3 text-xs text-slate-600">{m.plan_name_snapshot}</td>
                          <td className="px-4 py-3 text-xs text-slate-500">{formatDate(m.start_date)}</td>
                          <td className="px-4 py-3 text-xs font-medium text-slate-800">{formatDate(m.expiry_date)}</td>
                          <td className="px-4 py-3 text-xs font-semibold tabular-nums">{formatINR(m.amount)}</td>
                          <td className="px-4 py-3"><Badge tone={statusTone(m.status)}>{m.status}</Badge></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>

              <Card className="overflow-hidden">
                <div className="border-b border-slate-100 px-5 py-3 text-sm font-semibold text-slate-900">Payment Ledger</div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-100 bg-slate-50 text-[11px] uppercase text-slate-500">
                      <tr>
                        <th className="px-4 py-3">Date</th>
                        <th className="px-4 py-3">Customer</th>
                        <th className="px-4 py-3">Method</th>
                        <th className="px-4 py-3">Ref</th>
                        <th className="px-4 py-3">Amount</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {payments.length === 0 ? (
                        <tr><td colSpan={6} className="px-4 py-8 text-center text-xs text-slate-500">No payments recorded yet.</td></tr>
                      ) : payments.map((p) => (
                        <tr key={p.id}>
                          <td className="px-4 py-3 text-xs text-slate-500">{formatDate(p.paid_at)}</td>
                          <td className="px-4 py-3 font-medium text-slate-900">{p.customer_name}</td>
                          <td className="px-4 py-3"><Badge tone="blue">{p.payment_method}</Badge></td>
                          <td className="px-4 py-3 font-mono text-xs text-slate-500">{p.reference_no || "—"}</td>
                          <td className="px-4 py-3 text-xs font-semibold tabular-nums">{formatINR(p.amount)}</td>
                          <td className="px-4 py-3"><Badge tone={statusTone(p.payment_status)}>{p.payment_status}</Badge></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </div>
          ) : tab === "plans" ? (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <p className="text-xs text-slate-500">Active plans appear immediately on your public registration page.</p>
                <Button size="sm" onClick={() => setPlanModal(true)}><Plus className="h-3.5 w-3.5" /> Add Plan</Button>
              </div>
              {plans.length === 0 ? (
                <EmptyState icon={<Tag className="h-5 w-5" />} title="No membership plans yet" description="Create plans like Monthly, Quarterly, Half-Yearly, or Yearly." action={<Button size="sm" onClick={() => setPlanModal(true)}>Create Plan</Button>} />
              ) : (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {plans.map((p) => (
                    <Card key={p.id} className="p-5 flex flex-col justify-between gap-4">
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <h3 className="text-sm font-semibold text-slate-900">{p.name}</h3>
                          <Badge tone={p.is_active ? "green" : "slate"}>{p.is_active ? "Active" : "Inactive"}</Badge>
                        </div>
                        <p className="mt-2 text-2xl font-semibold text-slate-900 tabular-nums">{formatINR(p.price_inr)}</p>
                        <p className="text-xs text-slate-500">{p.duration_days} days</p>
                        {p.description && <p className="mt-2 text-xs text-slate-600">{p.description}</p>}
                      </div>
                      <div className="flex items-center justify-between border-t border-slate-100 pt-3">
                        <Button size="sm" variant="outline" onClick={() => handleTogglePlan(p)}>
                          {p.is_active ? "Deactivate" : "Activate"}
                        </Button>
                        <button onClick={() => handleDeletePlan(p.id)} className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600">
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </Card>
                  ))}
                </div>
              )}
            </div>
          ) : tab === "offers" ? (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <p className="text-xs text-slate-500">Active offers within their date window automatically appear on your registration page.</p>
                <Button size="sm" onClick={() => setOfferModal(true)}><Plus className="h-3.5 w-3.5" /> Create Offer</Button>
              </div>
              {offers.length === 0 ? (
                <EmptyState icon={<Sparkles className="h-5 w-5" />} title="No promotional offers yet" description="Run festive discounts or early-bird specials to lift QR conversions." action={<Button size="sm" onClick={() => setOfferModal(true)}>Create Offer</Button>} />
              ) : (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {offers.map((o) => (
                    <Card key={o.id} className="p-5">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <h3 className="text-sm font-semibold text-slate-900">{o.name}</h3>
                          <p className="mt-0.5 text-xs text-slate-500">{formatDate(o.starts_at)} — {formatDate(o.expires_at)}</p>
                        </div>
                        <Badge tone={o.is_active ? "green" : "slate"}>{Number(o.discount_percent)}% OFF</Badge>
                      </div>
                      <div className="mt-3 flex items-baseline gap-2">
                        <span className="text-xl font-semibold text-slate-900 tabular-nums">{formatINR(o.final_price)}</span>
                        <span className="text-xs text-slate-400 line-through tabular-nums">{formatINR(o.original_price)}</span>
                      </div>
                      <div className="mt-4 flex justify-end border-t border-slate-100 pt-3">
                        <button onClick={() => handleDeleteOffer(o.id)} className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600">
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </Card>
                  ))}
                </div>
              )}
            </div>
          ) : tab === "profile" && profile ? (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <form onSubmit={handleSaveProfile} className="space-y-6 lg:col-span-7">
                <Card className="p-6 space-y-4">
                  <h2 className="text-sm font-semibold text-slate-900">Gym Profile</h2>
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <Field label="Gym name" required>
                      <Input value={profile.name} onChange={(e) => setProfile({ ...profile, name: e.target.value })} required />
                    </Field>
                    <Field label="Public URL slug" required hint={`/gym/${profile.slug}`}>
                      <Input value={profile.slug} onChange={(e) => setProfile({ ...profile, slug: e.target.value })} required />
                    </Field>
                    <Field label="Contact number">
                      <Input value={profile.contact_number || ""} onChange={(e) => setProfile({ ...profile, contact_number: e.target.value })} />
                    </Field>
                    <Field label="City">
                      <Input value={profile.city || ""} onChange={(e) => setProfile({ ...profile, city: e.target.value })} />
                    </Field>
                  </div>
                  <Field label="Address">
                    <Input value={profile.address || ""} onChange={(e) => setProfile({ ...profile, address: e.target.value })} />
                  </Field>
                  <Field label="Description">
                    <Textarea value={profile.description || ""} onChange={(e) => setProfile({ ...profile, description: e.target.value })} placeholder="Tell prospects what makes your gym stand out..." />
                  </Field>
                  <Field label="Opening hours">
                    <Input
                      value={profile.opening_hours?.daily || ""}
                      onChange={(e) => setProfile({ ...profile, opening_hours: { ...(profile.opening_hours || {}), daily: e.target.value } })}
                      placeholder="Mon–Sat: 5:30 AM – 10:30 PM"
                    />
                  </Field>
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <Field label="Instagram URL">
                      <Input
                        value={profile.social_links?.instagram || ""}
                        onChange={(e) => setProfile({ ...profile, social_links: { ...(profile.social_links || {}), instagram: e.target.value } })}
                        placeholder="https://instagram.com/..."
                      />
                    </Field>
                    <Field label="Website URL">
                      <Input
                        value={profile.social_links?.website || ""}
                        onChange={(e) => setProfile({ ...profile, social_links: { ...(profile.social_links || {}), website: e.target.value } })}
                        placeholder="https://..."
                      />
                    </Field>
                  </div>
                </Card>

                <Card className="p-6 space-y-4">
                  <h2 className="text-sm font-semibold text-slate-900">Branding & Colors</h2>
                  <div className="grid grid-cols-3 gap-4">
                    <Field label="Primary">
                      <div className="flex gap-2">
                        <input type="color" className="h-9 w-10 rounded border border-slate-200" value={profile.primary_color} onChange={(e) => setProfile({ ...profile, primary_color: e.target.value })} />
                        <Input value={profile.primary_color} onChange={(e) => setProfile({ ...profile, primary_color: e.target.value })} className="font-mono text-xs" />
                      </div>
                    </Field>
                    <Field label="Accent">
                      <div className="flex gap-2">
                        <input type="color" className="h-9 w-10 rounded border border-slate-200" value={profile.secondary_color} onChange={(e) => setProfile({ ...profile, secondary_color: e.target.value })} />
                        <Input value={profile.secondary_color} onChange={(e) => setProfile({ ...profile, secondary_color: e.target.value })} className="font-mono text-xs" />
                      </div>
                    </Field>
                    <Field label="Background">
                      <div className="flex gap-2">
                        <input type="color" className="h-9 w-10 rounded border border-slate-200" value={profile.background_color} onChange={(e) => setProfile({ ...profile, background_color: e.target.value })} />
                        <Input value={profile.background_color} onChange={(e) => setProfile({ ...profile, background_color: e.target.value })} className="font-mono text-xs" />
                      </div>
                    </Field>
                  </div>
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-4 py-3 text-xs font-medium text-slate-600 hover:bg-slate-100">
                      <Upload className="h-4 w-4" /> Upload Logo (PNG/JPG/WebP)
                      <input type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => handleImageUpload("logo", e.target.files?.[0] || null)} />
                    </label>
                    <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-4 py-3 text-xs font-medium text-slate-600 hover:bg-slate-100">
                      <Upload className="h-4 w-4" /> Upload Cover Banner
                      <input type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => handleImageUpload("cover", e.target.files?.[0] || null)} />
                    </label>
                  </div>
                  <Button type="submit">Save Profile & Branding</Button>
                </Card>
              </form>

              <div className="lg:col-span-5">
                <Card className="sticky top-24 overflow-hidden">
                  <div className="border-b border-slate-100 px-4 py-2.5 text-[11px] font-medium uppercase tracking-wide text-slate-500">
                    Live Registration Page Preview
                  </div>
                  <div style={{ backgroundColor: profile.background_color }} className="p-4">
                    <div className="overflow-hidden rounded-xl shadow-md">
                      <div style={{ backgroundColor: profile.primary_color }} className="relative p-5 text-white">
                        {profile.cover_image_url && (
                          <img src={profile.cover_image_url} alt="" className="absolute inset-0 h-full w-full object-cover opacity-30" />
                        )}
                        <div className="relative flex items-center gap-3">
                          {profile.logo_url ? (
                            <img src={profile.logo_url} alt="" className="h-12 w-12 rounded-xl bg-white object-cover" />
                          ) : (
                            <div style={{ backgroundColor: profile.secondary_color }} className="flex h-12 w-12 items-center justify-center rounded-xl text-sm font-bold">
                              {profile.name.slice(0, 2).toUpperCase()}
                            </div>
                          )}
                          <div>
                            <p className="font-semibold">{profile.name}</p>
                            <p className="text-[11px] text-white/80">{profile.city || "Your City"}</p>
                          </div>
                        </div>
                      </div>
                      <div className="bg-white p-4 space-y-2">
                        <p className="text-xs text-slate-600 line-clamp-2">{profile.description || "Your gym description appears here."}</p>
                        <div style={{ backgroundColor: profile.secondary_color }} className="rounded-lg py-2 text-center text-xs font-semibold text-white">
                          Complete Registration
                        </div>
                      </div>
                    </div>
                  </div>
                </Card>
              </div>
            </div>
          ) : tab === "qr" ? (
            <Card className="mx-auto max-w-xl p-8 text-center space-y-5">
              <div>
                <h2 className="text-lg font-semibold text-slate-900">{profile?.name} Registration QR Code</h2>
                <p className="mt-1 text-xs text-slate-500">Print and place at your reception desk, banners, and flyers.</p>
              </div>
              <div className="mx-auto inline-flex rounded-2xl border border-slate-200 bg-white p-5 shadow-card">
                <img src="/api/v1/gym/qr/png" alt="Gym QR Code" className="h-56 w-56 object-contain" />
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono text-xs text-slate-700 break-all">
                {publicUrl}
              </div>
              <div className="flex flex-wrap items-center justify-center gap-3">
                <a href="/api/v1/gym/qr/png" download>
                  <Button><Download className="h-4 w-4" /> Download PNG</Button>
                </a>
                <a href="/api/v1/gym/qr/svg" download>
                  <Button variant="outline"><Download className="h-4 w-4" /> Download SVG (Print)</Button>
                </a>
                <Button variant="ghost" onClick={() => { navigator.clipboard.writeText(publicUrl); notify("success", "Link copied!"); }}>
                  <Copy className="h-4 w-4" /> Copy URL
                </Button>
              </div>
            </Card>
          ) : tab === "whatsapp" && waConfig ? (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <form onSubmit={handleSaveWhatsApp} className="lg:col-span-6">
                <Card className="p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-slate-900">WhatsApp Business Cloud API</h2>
                    <Badge tone={waConfig.provider_mode === "mock" ? "amber" : "green"}>
                      {waConfig.provider_mode === "mock" ? "Sandbox / Mock Mode" : "Live Cloud API"}
                    </Badge>
                  </div>
                  <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                    <input type="checkbox" checked={waConfig.is_enabled} onChange={(e) => setWaConfig({ ...waConfig, is_enabled: e.target.checked })} />
                    Enable WhatsApp notifications for new registrations
                  </label>
                  <Field label="Gym owner WhatsApp number" hint="10-digit Indian mobile or E.164 (e.g., +919876543210)">
                    <Input value={waConfig.owner_phone_e164 || ""} onChange={(e) => setWaConfig({ ...waConfig, owner_phone_e164: e.target.value })} />
                  </Field>
                  <Field label="Meta Phone Number ID (optional override)">
                    <Input value={waConfig.phone_number_id || ""} onChange={(e) => setWaConfig({ ...waConfig, phone_number_id: e.target.value })} />
                  </Field>
                  <Field label="Meta Access Token (encrypted at rest)" hint={waConfig.has_access_token ? `Saved: ${waConfig.access_token_masked}` : "Leave blank to use platform default."}>
                    <Input type="password" value={waTokenInput} onChange={(e) => setWaTokenInput(e.target.value)} placeholder="EAAG..." />
                  </Field>
                  <Field label="Admin alert template name">
                    <Input value={waConfig.admin_alert_template_name} onChange={(e) => setWaConfig({ ...waConfig, admin_alert_template_name: e.target.value })} />
                  </Field>
                  <label className="flex items-center gap-2 text-xs text-slate-600">
                    <input type="checkbox" checked={waConfig.send_customer_confirmation} onChange={(e) => setWaConfig({ ...waConfig, send_customer_confirmation: e.target.checked })} />
                    Send confirmation to opted-in customers
                  </label>
                  <div className="flex gap-2 pt-2">
                    <Button type="submit">Save Settings</Button>
                    <Button type="button" variant="outline" onClick={handleTestWhatsApp}>Send Test Alert</Button>
                  </div>
                </Card>
              </form>

              <Card className="p-6 lg:col-span-6 space-y-3">
                <h2 className="text-sm font-semibold text-slate-900">Recent Delivery Logs</h2>
                {waLogs.length === 0 ? (
                  <p className="py-8 text-center text-xs text-slate-500">No WhatsApp messages logged yet.</p>
                ) : (
                  <div className="space-y-2.5 max-h-[480px] overflow-y-auto">
                    {waLogs.map((log) => (
                      <div key={log.id} className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium text-slate-900">{humanizeEnum(log.message_type)}</span>
                          <Badge tone={statusTone(log.status)}>{log.status}</Badge>
                        </div>
                        <p className="mt-1 text-slate-500">To: {log.recipient_e164} · {new Date(log.created_at).toLocaleString("en-IN")}</p>
                        {log.error_message && <p className="mt-1 text-rose-600">{log.error_message}</p>}
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          ) : tab === "reports" && reports ? (
            <div className="space-y-6">
              <div className="flex justify-end">
                <a href="/api/v1/gym/reports/customers.csv" download>
                  <Button variant="outline" size="sm"><Download className="h-3.5 w-3.5" /> Export Customers CSV</Button>
                </a>
              </div>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <StatCard label="Total Leads" value={reports.total_leads} icon={<Users className="h-4 w-4" />} accent="bg-blue-50 text-blue-600" />
                <StatCard label="Conversion Rate" value={`${reports.conversion_rate_percent}%`} sublabel={`${reports.converted_members} members joined`} icon={<BarChart3 className="h-4 w-4" />} accent="bg-emerald-50 text-emerald-600" />
                <StatCard label="Total Paid Revenue" value={formatINR(reports.total_revenue_inr)} icon={<CreditCard className="h-4 w-4" />} accent="bg-violet-50 text-violet-600" />
              </div>
              <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                <Card className="p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-slate-900">Leads by Status</h3>
                  {reports.by_status.length === 0 ? <p className="text-xs text-slate-400">No data yet.</p> : reports.by_status.map((row) => (
                    <div key={row.status} className="space-y-1">
                      <div className="flex justify-between text-xs">
                        <span className="text-slate-600">{humanizeEnum(row.status)}</span>
                        <span className="font-semibold text-slate-900 tabular-nums">{row.count}</span>
                      </div>
                      <div className="h-2 rounded-full bg-slate-100">
                        <div className="h-2 rounded-full bg-blue-600" style={{ width: `${reports.total_leads ? Math.round((row.count / reports.total_leads) * 100) : 0}%` }} />
                      </div>
                    </div>
                  ))}
                </Card>
                <Card className="p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-slate-900">Revenue by Payment Method</h3>
                  {reports.revenue_by_method.length === 0 ? <p className="text-xs text-slate-400">No payments recorded yet.</p> : reports.revenue_by_method.map((row) => (
                    <div key={row.method} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs">
                      <span className="font-medium text-slate-700">{row.method}</span>
                      <span className="font-semibold text-slate-900 tabular-nums">{formatINR(row.amount)}</span>
                    </div>
                  ))}
                </Card>
              </div>
            </div>
          ) : null}
        </div>
      </main>

      {/* Modals */}
      <Modal open={planModal} onClose={() => setPlanModal(false)} title="Create Membership Plan">
        <form onSubmit={handleCreatePlan} className="space-y-4">
          <Field label="Plan name" required><Input value={planForm.name} onChange={(e) => setPlanForm({ ...planForm, name: e.target.value })} placeholder="Quarterly" required /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Price (INR)" required><Input type="number" min={0} value={planForm.price_inr} onChange={(e) => setPlanForm({ ...planForm, price_inr: e.target.value })} required /></Field>
            <Field label="Duration (days)" required><Input type="number" min={1} value={planForm.duration_days} onChange={(e) => setPlanForm({ ...planForm, duration_days: e.target.value })} required /></Field>
          </div>
          <Field label="Description"><Textarea value={planForm.description} onChange={(e) => setPlanForm({ ...planForm, description: e.target.value })} placeholder="Includes cardio + strength floor" /></Field>
          <div className="flex justify-end gap-2"><Button type="button" variant="outline" onClick={() => setPlanModal(false)}>Cancel</Button><Button type="submit">Create Plan</Button></div>
        </form>
      </Modal>

      <Modal open={offerModal} onClose={() => setOfferModal(false)} title="Create Promotional Offer">
        <form onSubmit={handleCreateOffer} className="space-y-4">
          <Field label="Offer name" required><Input value={offerForm.name} onChange={(e) => setOfferForm({ ...offerForm, name: e.target.value })} placeholder="Summer Transformation Offer" required /></Field>
          <Field label="Linked plan (optional)">
            <Select value={offerForm.plan_id} onChange={(e) => setOfferForm({ ...offerForm, plan_id: e.target.value })}>
              <option value="">General gym-wide offer</option>
              {plans.map((p) => <option key={p.id} value={p.id}>{p.name} ({formatINR(p.price_inr)})</option>)}
            </Select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Original price (INR)" required><Input type="number" min={1} value={offerForm.original_price} onChange={(e) => setOfferForm({ ...offerForm, original_price: e.target.value })} required /></Field>
            <Field label="Discount (%)" required><Input type="number" min={0} max={95} value={offerForm.discount_percent} onChange={(e) => setOfferForm({ ...offerForm, discount_percent: e.target.value })} required /></Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Start date" required><Input type="date" value={offerForm.starts_at} onChange={(e) => setOfferForm({ ...offerForm, starts_at: e.target.value })} required /></Field>
            <Field label="Expiry date" required><Input type="date" value={offerForm.expires_at} onChange={(e) => setOfferForm({ ...offerForm, expires_at: e.target.value })} required /></Field>
          </div>
          <Field label="Description"><Textarea value={offerForm.description} onChange={(e) => setOfferForm({ ...offerForm, description: e.target.value })} /></Field>
          <div className="flex justify-end gap-2"><Button type="button" variant="outline" onClick={() => setOfferModal(false)}>Cancel</Button><Button type="submit">Publish Offer</Button></div>
        </form>
      </Modal>

      <Modal open={Boolean(enrollCustomer)} onClose={() => setEnrollCustomer(null)} title={`Enroll Member — ${enrollCustomer?.full_name || ""}`}>
        <form onSubmit={handleEnroll} className="space-y-4">
          <Field label="Membership plan" required>
            <Select
              value={enrollForm.plan_id}
              onChange={(e) => {
                const p = plans.find((x) => x.id === e.target.value);
                setEnrollForm({ ...enrollForm, plan_id: e.target.value, amount: p ? String(p.price_inr) : enrollForm.amount });
              }}
              required
            >
              <option value="">Select plan</option>
              {plans.map((p) => <option key={p.id} value={p.id}>{p.name} — {formatINR(p.price_inr)} ({p.duration_days}d)</option>)}
            </Select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Start date" required><Input type="date" value={enrollForm.start_date} onChange={(e) => setEnrollForm({ ...enrollForm, start_date: e.target.value })} required /></Field>
            <Field label="Amount (INR)" required><Input type="number" min={0} value={enrollForm.amount} onChange={(e) => setEnrollForm({ ...enrollForm, amount: e.target.value })} required /></Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Payment method">
              <Select value={enrollForm.payment_method} onChange={(e) => setEnrollForm({ ...enrollForm, payment_method: e.target.value as PaymentMethod })}>
                <option value="CASH">Cash</option>
                <option value="UPI">UPI</option>
                <option value="ONLINE">Online Payment</option>
              </Select>
            </Field>
            <Field label="Reference No. (optional)"><Input value={enrollForm.reference_no} onChange={(e) => setEnrollForm({ ...enrollForm, reference_no: e.target.value })} placeholder="UPI txn ID" /></Field>
          </div>
          <div className="flex justify-end gap-2"><Button type="button" variant="outline" onClick={() => setEnrollCustomer(null)}>Cancel</Button><Button type="submit">Enroll & Record Payment</Button></div>
        </form>
      </Modal>

      <Modal open={Boolean(selectedCustomer)} onClose={() => setSelectedCustomer(null)} title={selectedCustomer?.full_name || "Customer Details"}>
        {selectedCustomer && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 rounded-lg bg-slate-50 p-4">
              <div><span className="text-slate-400">Registration ID</span><p className="font-mono font-semibold text-slate-900">{selectedCustomer.registration_code}</p></div>
              <div><span className="text-slate-400">Mobile</span><p className="font-medium text-slate-900">{selectedCustomer.mobile_number}</p></div>
              <div><span className="text-slate-400">Age / Gender</span><p className="text-slate-900">{selectedCustomer.age} / {selectedCustomer.gender || "—"}</p></div>
              <div><span className="text-slate-400">Goal</span><p className="text-slate-900">{humanizeEnum(selectedCustomer.fitness_goal)}</p></div>
              <div><span className="text-slate-400">Workout Time</span><p className="text-slate-900">{selectedCustomer.preferred_workout_time}</p></div>
              <div><span className="text-slate-400">WhatsApp Opt-In</span><p className="text-slate-900">{selectedCustomer.whatsapp_opt_in ? "Yes" : "No"}</p></div>
              <div className="col-span-2"><span className="text-slate-400">Address</span><p className="text-slate-900">{selectedCustomer.address}</p></div>
            </div>
            <div className="flex justify-between">
              <Button size="sm" variant="danger" onClick={() => handleDeleteCustomer(selectedCustomer.id)}>
                <Trash2 className="h-3.5 w-3.5" /> Delete Record
              </Button>
              <Button size="sm" variant="outline" onClick={() => setSelectedCustomer(null)}>Close</Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};
