import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Building2,
  CheckCircle2,
  CreditCard,
  Inbox,
  LayoutDashboard,
  LogOut,
  MailPlus,
  Plus,
  Search,
  ShieldAlert,
  Trash2,
  Users,
  XCircle,
} from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { apiRequest, formatDate, formatINR, humanizeEnum } from "../lib/api";
import type {
  AccessRequest,
  ApprovedEmail,
  AuditLog,
  GymSubscription,
  SubscriptionPlan,
  SuperAdminGym,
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
  statusTone,
} from "../components/ui";

type Tab = "overview" | "approved" | "requests" | "gyms" | "subscriptions" | "audit";

export const SuperAdminDashboard: React.FC = () => {
  const { session, logout } = useAuth();
  const [tab, setTab] = useState<Tab>("overview");
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState<{ tone: "success" | "error"; message: string } | null>(null);

  const [stats, setStats] = useState<Record<string, number>>({});
  const [approvedEmails, setApprovedEmails] = useState<ApprovedEmail[]>([]);
  const [requests, setRequests] = useState<AccessRequest[]>([]);
  const [gyms, setGyms] = useState<SuperAdminGym[]>([]);
  const [plans, setPlans] = useState<SubscriptionPlan[]>([]);
  const [subs, setSubs] = useState<GymSubscription[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [search, setSearch] = useState("");

  // Modals
  const [addEmailOpen, setAddEmailOpen] = useState(false);
  const [newEmail, setNewEmail] = useState({ gym_name: "", email: "", gym_code: "", notes: "" });
  const [assignSubGym, setAssignSubGym] = useState<SuperAdminGym | null>(null);
  const [subForm, setSubForm] = useState({
    plan_id: "",
    status: "ACTIVE",
    starts_at: new Date().toISOString().slice(0, 10),
    ends_at: new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10),
    amount_paid: "999",
    notes: "",
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [st, em, rq, gy, pl, sb, au] = await Promise.all([
        apiRequest<Record<string, number>>("/super-admin/stats"),
        apiRequest<ApprovedEmail[]>("/super-admin/approved-emails"),
        apiRequest<AccessRequest[]>("/super-admin/access-requests"),
        apiRequest<SuperAdminGym[]>("/super-admin/gyms"),
        apiRequest<SubscriptionPlan[]>("/super-admin/subscription-plans"),
        apiRequest<GymSubscription[]>("/super-admin/subscriptions"),
        apiRequest<AuditLog[]>("/super-admin/audit-logs?limit=60"),
      ]);
      setStats(st);
      setApprovedEmails(em);
      setRequests(rq);
      setGyms(gy);
      setPlans(pl);
      setSubs(sb);
      setAuditLogs(au);
      if (pl.length > 0 && !subForm.plan_id) {
        setSubForm((prev) => ({ ...prev, plan_id: pl[0].id, amount_paid: String(pl[0].price_inr) }));
      }
    } catch (err) {
      setBanner({ tone: "error", message: err instanceof Error ? err.message : "Failed to load console data." });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const notify = (tone: "success" | "error", message: string) => {
    setBanner({ tone, message });
    setTimeout(() => setBanner(null), 4000);
  };

  const handleAddApprovedEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/super-admin/approved-emails", {
        method: "POST",
        body: JSON.stringify({
          gym_name: newEmail.gym_name,
          email: newEmail.email,
          gym_code: newEmail.gym_code || undefined,
          notes: newEmail.notes || undefined,
        }),
      });
      setAddEmailOpen(false);
      setNewEmail({ gym_name: "", email: "", gym_code: "", notes: "" });
      notify("success", "Approved gym email added to database.");
      loadAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Failed to add approved email.");
    }
  };

  const handleDeleteApprovedEmail = async (id: string) => {
    if (!confirm("Remove this approved gym email?")) return;
    try {
      await apiRequest(`/super-admin/approved-emails/${id}`, { method: "DELETE" });
      notify("success", "Approved email removed.");
      loadAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Delete failed.");
    }
  };

  const handleDecision = async (id: string, action: "approve" | "reject") => {
    try {
      await apiRequest(`/super-admin/access-requests/${id}/${action}`, {
        method: "POST",
        body: JSON.stringify({ review_notes: action === "approve" ? "Approved by Super Admin" : "Not eligible" }),
      });
      notify(
        "success",
        action === "approve"
          ? "Request approved and onboarding email queued."
          : "Access request rejected."
      );
      loadAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Action failed.");
    }
  };

  const handleGymStatus = async (gym: SuperAdminGym, status: "ACTIVE" | "INACTIVE" | "SUSPENDED") => {
    try {
      await apiRequest(`/super-admin/gyms/${gym.id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      notify("success", `${gym.name} marked ${status}.`);
      loadAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Status update failed.");
    }
  };

  const handleAssignSubscription = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignSubGym) return;
    try {
      await apiRequest(`/super-admin/gyms/${assignSubGym.id}/subscriptions`, {
        method: "POST",
        body: JSON.stringify({
          ...subForm,
          amount_paid: Number(subForm.amount_paid),
        }),
      });
      setAssignSubGym(null);
      notify("success", `Subscription assigned to ${assignSubGym.name}.`);
      loadAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Could not assign subscription.");
    }
  };

  const navItems: { id: Tab; label: string; icon: React.ReactNode; badge?: number }[] = [
    { id: "overview", label: "Overview", icon: <LayoutDashboard className="h-4 w-4" /> },
    { id: "approved", label: "Approved Emails", icon: <MailPlus className="h-4 w-4" /> },
    {
      id: "requests",
      label: "Access Requests",
      icon: <Inbox className="h-4 w-4" />,
      badge: stats.pending_access_requests || undefined,
    },
    { id: "gyms", label: "Gyms", icon: <Building2 className="h-4 w-4" /> },
    { id: "subscriptions", label: "Subscriptions", icon: <CreditCard className="h-4 w-4" /> },
    { id: "audit", label: "Audit Logs", icon: <Activity className="h-4 w-4" /> },
  ];

  const q = search.trim().toLowerCase();

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-white lg:flex">
        <div className="flex h-16 items-center border-b border-slate-100 px-5">
          <GymFlowLogo size="sm" />
          <span className="ml-2 rounded bg-slate-900 px-1.5 py-0.5 text-[10px] font-medium text-white">
            OWNER
          </span>
        </div>
        <nav className="flex-1 space-y-1 p-3">
          {navItems.map((item) => (
            <button
              key={item.id}
              onClick={() => setTab(item.id)}
              className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition ${
                tab === item.id
                  ? "bg-slate-900 text-white shadow-sm"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <span className="flex items-center gap-2.5">
                {item.icon}
                {item.label}
              </span>
              {item.badge ? (
                <span className="rounded-full bg-amber-400 px-2 py-0.5 text-[10px] font-semibold text-slate-950">
                  {item.badge}
                </span>
              ) : null}
            </button>
          ))}
        </nav>
        <div className="border-t border-slate-100 p-4">
          <div className="mb-3 truncate text-xs">
            <p className="font-semibold text-slate-900">{session?.user.full_name}</p>
            <p className="truncate text-slate-500">{session?.user.email}</p>
          </div>
          <Button variant="outline" size="sm" className="w-full" onClick={logout}>
            <LogOut className="h-3.5 w-3.5" /> Sign out
          </Button>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-x-hidden">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/90 px-6 backdrop-blur">
          <div>
            <h1 className="text-base font-semibold text-slate-900">
              {navItems.find((n) => n.id === tab)?.label}
            </h1>
            <p className="text-[11px] text-slate-500">Super Admin Platform Console</p>
          </div>
          <div className="flex items-center gap-2">
            <Button size="sm" onClick={() => setAddEmailOpen(true)}>
              <Plus className="h-3.5 w-3.5" /> Add Approved Gym
            </Button>
          </div>
        </header>

        {/* Mobile nav */}
        <div className="flex gap-2 overflow-x-auto border-b border-slate-200 bg-white px-4 py-2 lg:hidden">
          {navItems.map((item) => (
            <button
              key={item.id}
              onClick={() => setTab(item.id)}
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
            <Spinner label="Loading platform console..." />
          ) : tab === "overview" ? (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard
                  label="Registered Gyms"
                  value={stats.total_gyms || 0}
                  sublabel={`${stats.active_gyms || 0} active · ${stats.suspended_gyms || 0} suspended`}
                  icon={<Building2 className="h-4 w-4" />}
                  accent="bg-blue-50 text-blue-600"
                />
                <StatCard
                  label="Pending Requests"
                  value={stats.pending_access_requests || 0}
                  sublabel="Awaiting review"
                  icon={<Inbox className="h-4 w-4" />}
                  accent="bg-amber-50 text-amber-600"
                />
                <StatCard
                  label="Total Leads & Members"
                  value={stats.total_customers || 0}
                  sublabel="Across all gyms"
                  icon={<Users className="h-4 w-4" />}
                  accent="bg-emerald-50 text-emerald-600"
                />
                <StatCard
                  label="Platform Revenue"
                  value={formatINR(stats.platform_revenue_inr || 0)}
                  sublabel={`${stats.active_subscriptions || 0} active subscriptions`}
                  icon={<CreditCard className="h-4 w-4" />}
                  accent="bg-violet-50 text-violet-600"
                />
              </div>

              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <Card className="p-5">
                  <div className="mb-4 flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-slate-900">Pending Access Requests</h2>
                    <button onClick={() => setTab("requests")} className="text-xs font-medium text-blue-600 hover:underline">
                      View all
                    </button>
                  </div>
                  {requests.filter((r) => r.status === "PENDING").length === 0 ? (
                    <p className="py-6 text-center text-xs text-slate-500">All requests reviewed.</p>
                  ) : (
                    <div className="space-y-3">
                      {requests
                        .filter((r) => r.status === "PENDING")
                        .slice(0, 4)
                        .map((req) => (
                          <div key={req.id} className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 p-3">
                            <div>
                              <p className="text-sm font-medium text-slate-900">{req.gym_name}</p>
                              <p className="text-xs text-slate-500">{req.business_email} · {req.city}</p>
                            </div>
                            <div className="flex gap-1.5">
                              <Button size="sm" variant="secondary" onClick={() => handleDecision(req.id, "approve")}>
                                Approve
                              </Button>
                            </div>
                          </div>
                        ))}
                    </div>
                  )}
                </Card>

                <Card className="p-5">
                  <div className="mb-4 flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-slate-900">Recent Gyms</h2>
                    <button onClick={() => setTab("gyms")} className="text-xs font-medium text-blue-600 hover:underline">
                      Manage
                    </button>
                  </div>
                  {gyms.length === 0 ? (
                    <p className="py-6 text-center text-xs text-slate-500">No gyms registered yet.</p>
                  ) : (
                    <div className="space-y-3">
                      {gyms.slice(0, 4).map((g) => (
                        <div key={g.id} className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 p-3">
                          <div>
                            <p className="text-sm font-medium text-slate-900">
                              {g.name} <span className="font-mono text-[11px] text-slate-400">{g.gym_code}</span>
                            </p>
                            <p className="text-xs text-slate-500">{g.customer_count} customers · /gym/{g.slug}</p>
                          </div>
                          <Badge tone={statusTone(g.status)}>{g.status}</Badge>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>
              </div>
            </>
          ) : tab === "approved" ? (
            <Card className="overflow-hidden">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-4">
                <div className="relative w-full max-w-xs">
                  <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <Input
                    className="pl-9"
                    placeholder="Search gym name, ID, or email..."
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </div>
                <Button size="sm" onClick={() => setAddEmailOpen(true)}>
                  <Plus className="h-3.5 w-3.5" /> Add Email
                </Button>
              </div>
              {approvedEmails.length === 0 ? (
                <div className="p-8">
                  <EmptyState
                    icon={<MailPlus className="h-5 w-5" />}
                    title="No approved gym emails yet"
                    description="Add verified gym email addresses to let owners register securely with OTP verification."
                    action={<Button size="sm" onClick={() => setAddEmailOpen(true)}>Add first gym email</Button>}
                  />
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-100 bg-slate-50 text-[11px] font-medium uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-4 py-3">Gym ID</th>
                        <th className="px-4 py-3">Gym Name</th>
                        <th className="px-4 py-3">Email</th>
                        <th className="px-4 py-3">Status</th>
                        <th className="px-4 py-3">Added</th>
                        <th className="px-4 py-3 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {approvedEmails
                        .filter(
                          (item) =>
                            !q ||
                            item.gym_name.toLowerCase().includes(q) ||
                            item.email.toLowerCase().includes(q) ||
                            item.gym_code.toLowerCase().includes(q)
                        )
                        .map((item) => (
                          <tr key={item.id} className="hover:bg-slate-50/70">
                            <td className="px-4 py-3 font-mono text-xs font-medium text-slate-700">{item.gym_code}</td>
                            <td className="px-4 py-3 font-medium text-slate-900">{item.gym_name}</td>
                            <td className="px-4 py-3 text-xs text-slate-600">{item.email}</td>
                            <td className="px-4 py-3">
                              <Badge tone={statusTone(item.status)}>{item.status}</Badge>
                            </td>
                            <td className="px-4 py-3 text-xs text-slate-500">{formatDate(item.created_at)}</td>
                            <td className="px-4 py-3 text-right">
                              {item.status !== "REGISTERED" && (
                                <button
                                  onClick={() => handleDeleteApprovedEmail(item.id)}
                                  className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                                  title="Delete"
                                >
                                  <Trash2 className="h-4 w-4" />
                                </button>
                              )}
                            </td>
                          </tr>
                        ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          ) : tab === "requests" ? (
            <div className="space-y-3">
              {requests.length === 0 ? (
                <EmptyState
                  icon={<Inbox className="h-5 w-5" />}
                  title="No access requests"
                  description="When unapproved gym owners submit the Request Access form, they will appear here."
                />
              ) : (
                requests.map((req) => (
                  <Card key={req.id} className="p-5">
                    <div className="flex flex-wrap items-start justify-between gap-4">
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <h3 className="text-sm font-semibold text-slate-900">{req.gym_name}</h3>
                          <Badge tone={statusTone(req.status)}>{req.status}</Badge>
                        </div>
                        <p className="text-xs text-slate-600">
                          Owner: <strong>{req.owner_name}</strong> · {req.business_email} · {req.mobile_number}
                        </p>
                        <p className="text-xs text-slate-500">
                          {req.address}, {req.city} · Submitted {formatDate(req.created_at)}
                        </p>
                        {req.additional_info && (
                          <p className="mt-1 rounded bg-slate-50 px-2.5 py-1.5 text-xs text-slate-600">
                            {req.additional_info}
                          </p>
                        )}
                      </div>
                      {req.status === "PENDING" && (
                        <div className="flex gap-2">
                          <Button size="sm" variant="outline" onClick={() => handleDecision(req.id, "reject")}>
                            <XCircle className="h-3.5 w-3.5" /> Reject
                          </Button>
                          <Button size="sm" variant="secondary" onClick={() => handleDecision(req.id, "approve")}>
                            <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                          </Button>
                        </div>
                      )}
                    </div>
                  </Card>
                ))
              )}
            </div>
          ) : tab === "gyms" ? (
            <Card className="overflow-hidden">
              {gyms.length === 0 ? (
                <div className="p-8">
                  <EmptyState
                    icon={<Building2 className="h-5 w-5" />}
                    title="No gyms onboarded yet"
                    description="Once an approved gym verifies its email and completes signup, it appears here."
                  />
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-100 bg-slate-50 text-[11px] font-medium uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-4 py-3">Gym</th>
                        <th className="px-4 py-3">Public URL</th>
                        <th className="px-4 py-3">Customers</th>
                        <th className="px-4 py-3">Subscription</th>
                        <th className="px-4 py-3">Status</th>
                        <th className="px-4 py-3 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {gyms.map((g) => (
                        <tr key={g.id} className="hover:bg-slate-50/70">
                          <td className="px-4 py-3">
                            <p className="font-medium text-slate-900">{g.name}</p>
                            <p className="font-mono text-[11px] text-slate-500">{g.gym_code} · {g.contact_email}</p>
                          </td>
                          <td className="px-4 py-3">
                            <a
                              href={`/gym/${g.slug}`}
                              target="_blank"
                              rel="noreferrer"
                              className="font-mono text-xs text-blue-600 hover:underline"
                            >
                              /gym/{g.slug}
                            </a>
                          </td>
                          <td className="px-4 py-3 tabular-nums text-xs font-medium text-slate-700">{g.customer_count}</td>
                          <td className="px-4 py-3 text-xs text-slate-600">
                            {g.active_subscription_status ? (
                              <>
                                <Badge tone={statusTone(g.active_subscription_status)}>
                                  {g.active_subscription_status}
                                </Badge>
                                <span className="ml-1.5 text-[11px] text-slate-400">
                                  till {formatDate(g.subscription_ends_at)}
                                </span>
                              </>
                            ) : (
                              <span className="text-slate-400">None</span>
                            )}
                          </td>
                          <td className="px-4 py-3">
                            <Badge tone={statusTone(g.status)}>{g.status}</Badge>
                          </td>
                          <td className="px-4 py-3 text-right space-x-1.5 whitespace-nowrap">
                            <Button size="sm" variant="outline" onClick={() => setAssignSubGym(g)}>
                              Plan
                            </Button>
                            {g.status === "ACTIVE" ? (
                              <Button size="sm" variant="danger" onClick={() => handleGymStatus(g, "SUSPENDED")}>
                                <ShieldAlert className="h-3.5 w-3.5" /> Suspend
                              </Button>
                            ) : (
                              <Button size="sm" variant="secondary" onClick={() => handleGymStatus(g, "ACTIVE")}>
                                Activate
                              </Button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          ) : tab === "subscriptions" ? (
            <div className="space-y-6">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                {plans.map((p) => (
                  <Card key={p.id} className="p-5">
                    <div className="flex items-start justify-between">
                      <h3 className="text-sm font-semibold text-slate-900">{p.name}</h3>
                      <Badge tone="blue">{p.billing_cycle}</Badge>
                    </div>
                    <p className="mt-2 text-2xl font-semibold text-slate-900 tabular-nums">{formatINR(p.price_inr)}</p>
                    <p className="mt-1 text-xs text-slate-500">{p.description}</p>
                    <p className="mt-3 text-[11px] text-slate-400">
                      Customer limit: {p.max_customers ? p.max_customers : "Unlimited"}
                    </p>
                  </Card>
                ))}
              </div>
              <Card className="overflow-hidden">
                <div className="border-b border-slate-100 px-5 py-3 text-sm font-semibold text-slate-900">
                  Assigned Gym Subscriptions
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-100 bg-slate-50 text-[11px] uppercase text-slate-500">
                      <tr>
                        <th className="px-4 py-3">Gym</th>
                        <th className="px-4 py-3">Plan</th>
                        <th className="px-4 py-3">Period</th>
                        <th className="px-4 py-3">Paid</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {subs.map((s) => (
                        <tr key={s.id}>
                          <td className="px-4 py-3 font-medium text-slate-900">{s.gym_name}</td>
                          <td className="px-4 py-3 text-xs text-slate-600">{s.plan_name}</td>
                          <td className="px-4 py-3 text-xs text-slate-500">
                            {formatDate(s.starts_at)} — {formatDate(s.ends_at)}
                          </td>
                          <td className="px-4 py-3 text-xs font-medium tabular-nums">{formatINR(s.amount_paid)}</td>
                          <td className="px-4 py-3"><Badge tone={statusTone(s.status)}>{s.status}</Badge></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </div>
          ) : (
            <Card className="overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-100 bg-slate-50 uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Time</th>
                      <th className="px-4 py-3">Action</th>
                      <th className="px-4 py-3">Entity</th>
                      <th className="px-4 py-3">IP</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {auditLogs.map((log) => (
                      <tr key={log.id}>
                        <td className="px-4 py-2.5 text-slate-500">{new Date(log.created_at).toLocaleString("en-IN")}</td>
                        <td className="px-4 py-2.5 font-mono font-medium text-slate-800">{humanizeEnum(log.action)}</td>
                        <td className="px-4 py-2.5 text-slate-600">{log.entity_type}</td>
                        <td className="px-4 py-2.5 font-mono text-slate-400">{log.ip_address || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </div>
      </main>

      {/* Add Approved Email Modal */}
      <Modal
        open={addEmailOpen}
        onClose={() => setAddEmailOpen(false)}
        title="Add Approved Gym Email"
        description="The gym owner will receive approval to verify this email via OTP and claim their dashboard."
      >
        <form onSubmit={handleAddApprovedEmail} className="space-y-4">
          <Field label="Gym name" required>
            <Input value={newEmail.gym_name} onChange={(e) => setNewEmail({ ...newEmail, gym_name: e.target.value })} placeholder="Fitness Pro" required />
          </Field>
          <Field label="Owner business email" required>
            <Input type="email" value={newEmail.email} onChange={(e) => setNewEmail({ ...newEmail, email: e.target.value })} placeholder="fitnesspro@gmail.com" required />
          </Field>
          <Field label="Gym ID (optional)" hint="Leave blank to auto-generate (e.g., GYM001).">
            <Input value={newEmail.gym_code} onChange={(e) => setNewEmail({ ...newEmail, gym_code: e.target.value })} placeholder="GYM001" />
          </Field>
          <Field label="Notes">
            <Input value={newEmail.notes} onChange={(e) => setNewEmail({ ...newEmail, notes: e.target.value })} placeholder="Verified phone call" />
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setAddEmailOpen(false)}>Cancel</Button>
            <Button type="submit">Add to Approved List</Button>
          </div>
        </form>
      </Modal>

      {/* Assign Subscription Modal */}
      <Modal
        open={Boolean(assignSubGym)}
        onClose={() => setAssignSubGym(null)}
        title={`Assign Subscription — ${assignSubGym?.name || ""}`}
      >
        <form onSubmit={handleAssignSubscription} className="space-y-4">
          <Field label="Platform plan" required>
            <Select
              value={subForm.plan_id}
              onChange={(e) => {
                const chosen = plans.find((p) => p.id === e.target.value);
                setSubForm({ ...subForm, plan_id: e.target.value, amount_paid: chosen ? String(chosen.price_inr) : subForm.amount_paid });
              }}
            >
              {plans.map((p) => (
                <option key={p.id} value={p.id}>{p.name} — {formatINR(p.price_inr)} ({p.billing_cycle})</option>
              ))}
            </Select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Start date" required>
              <Input type="date" value={subForm.starts_at} onChange={(e) => setSubForm({ ...subForm, starts_at: e.target.value })} required />
            </Field>
            <Field label="End date" required>
              <Input type="date" value={subForm.ends_at} onChange={(e) => setSubForm({ ...subForm, ends_at: e.target.value })} required />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Status">
              <Select value={subForm.status} onChange={(e) => setSubForm({ ...subForm, status: e.target.value })}>
                <option value="TRIAL">TRIAL</option>
                <option value="ACTIVE">ACTIVE</option>
                <option value="PAST_DUE">PAST_DUE</option>
                <option value="CANCELLED">CANCELLED</option>
              </Select>
            </Field>
            <Field label="Amount paid (INR)">
              <Input type="number" min={0} value={subForm.amount_paid} onChange={(e) => setSubForm({ ...subForm, amount_paid: e.target.value })} />
            </Field>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setAssignSubGym(null)}>Cancel</Button>
            <Button type="submit">Save Subscription</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
