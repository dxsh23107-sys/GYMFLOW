import React from "react";
import { Dumbbell, Loader2, X } from "lucide-react";

export const GymFlowLogo: React.FC<{ size?: "sm" | "md"; light?: boolean }> = ({
  size = "md",
  light = false,
}) => (
  <div className="inline-flex items-center gap-2.5">
    <div
      className={`flex items-center justify-center rounded-lg ${
        size === "sm" ? "h-7 w-7" : "h-8 w-8"
      } ${light ? "bg-white text-slate-900" : "bg-slate-900 text-white"} shadow-sm`}
    >
      <Dumbbell className={size === "sm" ? "h-4 w-4" : "h-4 w-4"} strokeWidth={2.2} />
    </div>
    <span
      className={`font-semibold tracking-tight ${
        size === "sm" ? "text-base" : "text-lg"
      } ${light ? "text-white" : "text-slate-900"}`}
    >
      Gym<span className={light ? "text-blue-300" : "text-blue-600"}>Flow</span>
    </span>
  </div>
);

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "outline" | "danger" | "ghost";
  size?: "sm" | "md" | "lg";
  loading?: boolean;
}

export const Button: React.FC<ButtonProps> = ({
  variant = "primary",
  size = "md",
  loading = false,
  className = "",
  children,
  disabled,
  ...props
}) => {
  const base =
    "inline-flex items-center justify-center gap-2 font-medium rounded-lg transition-all focus:outline-none focus:ring-2 focus:ring-offset-1 disabled:opacity-50 disabled:cursor-not-allowed";
  const variants = {
    primary: "bg-slate-900 text-white hover:bg-slate-800 focus:ring-slate-900 shadow-sm",
    secondary: "bg-blue-600 text-white hover:bg-blue-700 focus:ring-blue-600 shadow-sm",
    outline:
      "bg-white text-slate-700 border border-slate-200 hover:bg-slate-50 hover:border-slate-300 focus:ring-slate-400",
    danger: "bg-rose-600 text-white hover:bg-rose-700 focus:ring-rose-600 shadow-sm",
    ghost: "text-slate-600 hover:text-slate-900 hover:bg-slate-100 focus:ring-slate-300",
  };
  const sizes = {
    sm: "text-xs px-3 py-1.5",
    md: "text-sm px-4 py-2",
    lg: "text-sm px-5 py-2.5",
  };
  return (
    <button
      className={`${base} ${variants[variant]} ${sizes[size]} ${className}`}
      disabled={disabled || loading}
      {...props}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}
      {children}
    </button>
  );
};

export const Field: React.FC<{
  label: string;
  hint?: string;
  required?: boolean;
  children: React.ReactNode;
}> = ({ label, hint, required, children }) => (
  <label className="block space-y-1.5">
    <span className="text-xs font-medium text-slate-700">
      {label}
      {required && <span className="ml-0.5 text-rose-500">*</span>}
    </span>
    {children}
    {hint && <span className="block text-[11px] text-slate-400">{hint}</span>}
  </label>
);

const inputClass =
  "w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 transition focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/15 disabled:bg-slate-50";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className = "", ...props }, ref) => <input ref={ref} className={`${inputClass} ${className}`} {...props} />
);
Input.displayName = "Input";

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className = "", ...props }, ref) => (
    <select ref={ref} className={`${inputClass} ${className}`} {...props} />
  )
);
Select.displayName = "Select";

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className = "", ...props }, ref) => (
  <textarea ref={ref} className={`${inputClass} min-h-[84px] ${className}`} {...props} />
));
Textarea.displayName = "Textarea";

export const Card: React.FC<{ className?: string; children: React.ReactNode }> = ({
  className = "",
  children,
}) => (
  <div className={`rounded-xl border border-slate-200/80 bg-white shadow-card ${className}`}>
    {children}
  </div>
);

export const StatCard: React.FC<{
  label: string;
  value: string | number;
  sublabel?: string;
  icon: React.ReactNode;
  accent?: string;
}> = ({ label, value, sublabel, icon, accent = "bg-slate-100 text-slate-700" }) => (
  <Card className="p-5">
    <div className="flex items-start justify-between gap-3">
      <div>
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
        <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">
          {value}
        </p>
        {sublabel && <p className="mt-1 text-xs text-slate-500">{sublabel}</p>}
      </div>
      <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${accent}`}>
        {icon}
      </div>
    </div>
  </Card>
);

export const Badge: React.FC<{
  tone?: "slate" | "green" | "blue" | "amber" | "rose" | "violet";
  children: React.ReactNode;
}> = ({ tone = "slate", children }) => {
  const tones = {
    slate: "bg-slate-100 text-slate-700 ring-slate-200/70",
    green: "bg-emerald-50 text-emerald-700 ring-emerald-200/80",
    blue: "bg-blue-50 text-blue-700 ring-blue-200/80",
    amber: "bg-amber-50 text-amber-700 ring-amber-200/80",
    rose: "bg-rose-50 text-rose-700 ring-rose-200/80",
    violet: "bg-violet-50 text-violet-700 ring-violet-200/80",
  };
  return (
    <span
      className={`inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${tones[tone]}`}
    >
      {children}
    </span>
  );
};

export function statusTone(status: string): "slate" | "green" | "blue" | "amber" | "rose" | "violet" {
  switch (status) {
    case "ACTIVE":
    case "APPROVED":
    case "PAID":
    case "SENT":
    case "DELIVERED":
    case "MEMBERSHIP_PURCHASED":
      return "green";
    case "REGISTERED":
    case "CONTACTED":
    case "TRIAL":
      return "blue";
    case "PENDING":
    case "NEW_ENQUIRY":
    case "INTERESTED":
    case "PARTIAL":
    case "PAST_DUE":
    case "SKIPPED_NO_CONSENT":
      return "amber";
    case "SUSPENDED":
    case "REJECTED":
    case "REVOKED":
    case "FAILED":
    case "NOT_INTERESTED":
    case "CANCELLED":
      return "rose";
    default:
      return "slate";
  }
}

export const Modal: React.FC<{
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  maxWidth?: string;
  children: React.ReactNode;
}> = ({ open, onClose, title, description, maxWidth = "max-w-lg", children }) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[2px]">
      <div className={`w-full ${maxWidth} max-h-[90vh] overflow-y-auto rounded-2xl bg-white shadow-2xl border border-slate-200`}>
        <div className="flex items-start justify-between border-b border-slate-100 px-6 py-4">
          <div>
            <h3 className="text-base font-semibold text-slate-900">{title}</h3>
            {description && <p className="mt-0.5 text-xs text-slate-500">{description}</p>}
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="p-6">{children}</div>
      </div>
    </div>
  );
};

export const EmptyState: React.FC<{
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/60 px-6 py-12 text-center">
    <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-white text-slate-500 shadow-sm border border-slate-200">
      {icon}
    </div>
    <h4 className="mt-3 text-sm font-semibold text-slate-900">{title}</h4>
    <p className="mt-1 max-w-sm text-xs text-slate-500">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const Spinner: React.FC<{ label?: string }> = ({ label }) => (
  <div className="flex flex-col items-center justify-center gap-2 py-12 text-slate-500">
    <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
    {label && <span className="text-xs">{label}</span>}
  </div>
);

export const AlertBanner: React.FC<{
  tone?: "error" | "success" | "info" | "warning";
  message: string;
}> = ({ tone = "error", message }) => {
  const styles = {
    error: "bg-rose-50 text-rose-700 border-rose-200",
    success: "bg-emerald-50 text-emerald-700 border-emerald-200",
    info: "bg-blue-50 text-blue-700 border-blue-200",
    warning: "bg-amber-50 text-amber-800 border-amber-200",
  };
  return (
    <div className={`rounded-lg border px-3.5 py-2.5 text-xs font-medium ${styles[tone]}`}>
      {message}
    </div>
  );
};
