import React from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  MessageCircle,
  Palette,
  QrCode,
  ShieldCheck,
  Users,
} from "lucide-react";
import { Button, GymFlowLogo } from "../components/ui";

const features = [
  {
    icon: ShieldCheck,
    title: "Verified Gym Onboarding",
    desc: "Only approved gym emails can activate accounts using OTP ownership verification and strict role isolation.",
  },
  {
    icon: Palette,
    title: "Custom Branded Pages",
    desc: "Every gym gets a live registration URL styled with its logo, banner, colors, plans, and active offers.",
  },
  {
    icon: QrCode,
    title: "Instant QR Codes",
    desc: "Download print-ready PNG and SVG QR codes for your front desk, standees, and social campaigns.",
  },
  {
    icon: MessageCircle,
    title: "Official WhatsApp Alerts",
    desc: "Deliver every new customer enquiry straight to the gym owner via WhatsApp Business Cloud API.",
  },
  {
    icon: Users,
    title: "Lead & Member CRM",
    desc: "Track enquiries from New to Membership Purchased, record Cash/UPI/Online payments, and prevent duplicates.",
  },
  {
    icon: BarChart3,
    title: "Renewals & Insights",
    desc: "Automated 7-day, 3-day, and expiry-day reminders paired with clean conversion and revenue reports.",
  },
];

export const LandingPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-white text-slate-900">
      <header className="sticky top-0 z-30 border-b border-slate-200/70 bg-white/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <Link to="/">
            <GymFlowLogo />
          </Link>
          <nav className="flex items-center gap-3">
            <Link to="/request-access" className="hidden text-sm font-medium text-slate-600 hover:text-slate-900 sm:inline">
              Request Access
            </Link>
            <Link to="/login">
              <Button variant="outline" size="sm">Log in</Button>
            </Link>
            <Link to="/register-gym">
              <Button size="sm">
                Register Your Gym <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </Link>
          </nav>
        </div>
      </header>

      <section className="relative overflow-hidden border-b border-slate-100 bg-gradient-to-b from-slate-50 to-white">
        <div className="mx-auto max-w-6xl px-6 py-20 lg:py-28">
          <div className="mx-auto max-w-3xl text-center">
            <span className="inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700">
              <span className="h-1.5 w-1.5 rounded-full bg-blue-600" />
              Built for modern independent gyms & studios
            </span>
            <h1 className="mt-6 text-4xl font-semibold tracking-tight text-slate-900 sm:text-5xl lg:text-6xl">
              Turn every walk-in QR scan into a paying gym member.
            </h1>
            <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
              GymFlow gives every gym its own branded registration page, unique QR code, CRM, payment
              tracker, and instant WhatsApp owner notifications—secured by isolated multi-tenant
              architecture.
            </p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
              <Link to="/register-gym">
                <Button size="lg">
                  Register Your Gym <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link to="/request-access">
                <Button variant="outline" size="lg">Request Platform Access</Button>
              </Link>
            </div>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-xs text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> Email-verified onboarding
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> Strict gym data isolation
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> Official WhatsApp Cloud API
              </span>
            </div>
          </div>

          <div className="mx-auto mt-16 max-w-5xl rounded-2xl border border-slate-200 bg-white p-2 shadow-soft">
            <div className="grid grid-cols-1 gap-4 rounded-xl bg-slate-950 p-6 text-white sm:grid-cols-3 sm:p-8">
              <div className="rounded-xl border border-white/10 bg-white/5 p-5">
                <p className="text-[11px] font-medium uppercase tracking-wider text-blue-300">Step 01</p>
                <h3 className="mt-2 text-base font-semibold">Super Admin approves gym</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
                  Owner verifies email via 6-digit OTP and unlocks their isolated dashboard.
                </p>
              </div>
              <div className="rounded-xl border border-white/10 bg-white/5 p-5">
                <p className="text-[11px] font-medium uppercase tracking-wider text-emerald-300">Step 02</p>
                <h3 className="mt-2 text-base font-semibold">Brand page & download QR</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
                  Configure logo, colors, membership plans, and offers at{" "}
                  <span className="font-mono text-white">/gym/your-gym</span>.
                </p>
              </div>
              <div className="rounded-xl border border-white/10 bg-white/5 p-5">
                <p className="text-[11px] font-medium uppercase tracking-wider text-amber-300">Step 03</p>
                <h3 className="mt-2 text-base font-semibold">Scan, capture & notify</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
                  Prospects submit their goals and the gym owner receives instant WhatsApp alerts.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-20">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
            Everything a growing gym needs, zero clutter.
          </h2>
          <p className="mt-2 text-sm text-slate-600">
            Designed with the clarity of modern SaaS tools so owners spend time coaching, not chasing spreadsheets.
          </p>
        </div>
        <div className="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((f) => {
            const Icon = f.icon;
            return (
              <div
                key={f.title}
                className="rounded-xl border border-slate-200 bg-white p-6 transition hover:border-slate-300 hover:shadow-card"
              >
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-100 text-slate-900">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="mt-4 text-sm font-semibold text-slate-900">{f.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      <footer className="border-t border-slate-200 bg-slate-50">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-6 py-8 sm:flex-row">
          <GymFlowLogo size="sm" />
          <p className="text-xs text-slate-500">
            © {new Date().getFullYear()} GymFlow Platform. Secure multi-gym SaaS.
          </p>
          <div className="flex gap-5 text-xs text-slate-600">
            <Link to="/login" className="hover:text-slate-900">Log in</Link>
            <Link to="/register-gym" className="hover:text-slate-900">Register Gym</Link>
            <Link to="/request-access" className="hover:text-slate-900">Request Access</Link>
          </div>
        </div>
      </footer>
    </div>
  );
};
