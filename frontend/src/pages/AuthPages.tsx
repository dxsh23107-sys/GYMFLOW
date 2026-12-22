import React, { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, CheckCircle2, MailCheck, ShieldCheck } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { apiRequest } from "../lib/api";
import type { AuthResponse, EmailCheckResponse } from "../lib/types";
import { AlertBanner, Button, Card, Field, GymFlowLogo, Input, Textarea } from "../components/ui";

const AuthShell: React.FC<{
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
}> = ({ title, subtitle, children, footer }) => (
  <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-4 py-12">
    <Link to="/" className="mb-8">
      <GymFlowLogo />
    </Link>
    <Card className="w-full max-w-md p-7 shadow-soft">
      <h1 className="text-xl font-semibold tracking-tight text-slate-900">{title}</h1>
      <p className="mt-1 text-xs text-slate-500">{subtitle}</p>
      <div className="mt-6">{children}</div>
    </Card>
    {footer && <div className="mt-5 text-center text-xs text-slate-500">{footer}</div>}
  </div>
);

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const data = await login(email, password);
      if (data.user.role === "SUPER_ADMIN") {
        navigate("/super-admin", { replace: true });
      } else {
        navigate("/admin", { replace: true });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell
      title="Sign in to GymFlow"
      subtitle="Access your Gym Admin dashboard or Super Admin console."
      footer={
        <>
          Approved gym without an account?{" "}
          <Link to="/register-gym" className="font-medium text-blue-600 hover:underline">
            Register your gym
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <AlertBanner tone="error" message={error} />}
        <Field label="Email address" required>
          <Input
            type="email"
            placeholder="owner@yourgym.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </Field>
        <Field label="Password" required>
          <Input
            type="password"
            placeholder="••••••••"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </Field>
        <div className="flex justify-end">
          <Link to="/forgot-password" className="text-xs font-medium text-blue-600 hover:underline">
            Forgot password?
          </Link>
        </div>
        <Button type="submit" className="w-full" loading={loading}>
          Sign in <ArrowRight className="h-4 w-4" />
        </Button>
      </form>
    </AuthShell>
  );
};

export const RegisterGymPage: React.FC = () => {
  const [params] = useSearchParams();
  const { setSession } = useAuth();
  const navigate = useNavigate();

  const [step, setStep] = useState<"check" | "otp" | "password">("check");
  const [email, setEmail] = useState(params.get("email") || "");
  const [checkResult, setCheckResult] = useState<EmailCheckResponse | null>(null);
  const [otp, setOtp] = useState("");
  const [verificationToken, setVerificationToken] = useState("");
  const [ownerName, setOwnerName] = useState("");
  const [gymName, setGymName] = useState("");
  const [contactNumber, setContactNumber] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleCheckEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setLoading(true);
    try {
      const res = await apiRequest<EmailCheckResponse>("/auth/check-email", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setCheckResult(res);
      if (res.can_register) {
        setGymName(res.gym_name || "");
        await apiRequest("/auth/send-otp", {
          method: "POST",
          body: JSON.stringify({ email }),
        });
        setInfo("A 6-digit verification code has been sent to your email.");
        setStep("otp");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not check email.");
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiRequest<{
        verification_token: string;
        gym_name: string;
        gym_code: string;
      }>("/auth/verify-otp", {
        method: "POST",
        body: JSON.stringify({ email, otp }),
      });
      setVerificationToken(res.verification_token);
      setGymName(res.gym_name);
      setInfo("Email verified! Create your Gym Admin password.");
      setStep("password");
    } catch (err) {
      setError(err instanceof Error ? err.message : "OTP verification failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleResendOtp = async () => {
    setError(null);
    setInfo(null);
    setLoading(true);
    try {
      await apiRequest("/auth/send-otp", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setInfo("A new 6-digit verification code was sent.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not resend OTP.");
    } finally {
      setLoading(false);
    }
  };

  const handleCompleteSignup = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const auth = await apiRequest<AuthResponse>("/auth/complete-gym-signup", {
        method: "POST",
        body: JSON.stringify({
          email,
          verification_token: verificationToken,
          owner_name: ownerName,
          password,
          gym_name: gymName || undefined,
          contact_number: contactNumber || undefined,
        }),
      });
      setSession(auth);
      navigate("/admin?tab=profile", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Account creation failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell
      title="Register your gym"
      subtitle={
        step === "check"
          ? "Enter your approved gym email to verify eligibility."
          : step === "otp"
            ? `Enter the 6-digit verification code sent to ${email}.`
            : "Finish setting up your Gym Admin account."
      }
      footer={
        <>
          Already have an account?{" "}
          <Link to="/login" className="font-medium text-blue-600 hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <div className="mb-5 flex items-center gap-2">
        {["Email", "Verify", "Account"].map((label, idx) => {
          const currentIdx = step === "check" ? 0 : step === "otp" ? 1 : 2;
          const active = idx <= currentIdx;
          return (
            <div key={label} className="flex flex-1 flex-col gap-1">
              <div className={`h-1 rounded-full ${active ? "bg-blue-600" : "bg-slate-200"}`} />
              <span className={`text-[10px] font-medium ${active ? "text-slate-900" : "text-slate-400"}`}>
                {label}
              </span>
            </div>
          );
        })}
      </div>

      {error && <div className="mb-4"><AlertBanner tone="error" message={error} /></div>}
      {info && <div className="mb-4"><AlertBanner tone="success" message={info} /></div>}

      {step === "check" && (
        <form onSubmit={handleCheckEmail} className="space-y-4">
          <Field label="Approved gym email" required>
            <Input
              type="email"
              placeholder="fitnesspro@gmail.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </Field>
          <Button type="submit" className="w-full" loading={loading}>
            Check Eligibility <ArrowRight className="h-4 w-4" />
          </Button>

          {checkResult && !checkResult.can_register && (
            <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-700">
              <p className="font-medium">{checkResult.message}</p>
              {checkResult.can_request_access && (
                <Link to={`/request-access?email=${encodeURIComponent(email)}`} className="block">
                  <Button type="button" variant="secondary" size="sm" className="w-full">
                    Request Access from GymFlow
                  </Button>
                </Link>
              )}
              {checkResult.status === "REGISTERED" && (
                <Link to="/login" className="block">
                  <Button type="button" variant="outline" size="sm" className="w-full">
                    Go to Login
                  </Button>
                </Link>
              )}
            </div>
          )}
        </form>
      )}

      {step === "otp" && (
        <form onSubmit={handleVerifyOtp} className="space-y-4">
          <div className="flex items-center gap-2 rounded-lg bg-blue-50 p-3 text-xs text-blue-800">
            <MailCheck className="h-4 w-4 shrink-0" />
            <span>
              Approved gym: <strong>{checkResult?.gym_name}</strong> ({checkResult?.gym_code})
            </span>
          </div>
          <Field label="6-digit verification code" required hint="In local mock mode, check backend console logs for the OTP.">
            <Input
              inputMode="numeric"
              maxLength={6}
              placeholder="123456"
              className="text-center font-mono text-lg tracking-[0.5em]"
              value={otp}
              onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
              required
            />
          </Field>
          <Button type="submit" className="w-full" loading={loading}>
            Verify Email
          </Button>
          <div className="flex items-center justify-between text-xs">
            <button
              type="button"
              onClick={() => setStep("check")}
              className="inline-flex items-center gap-1 text-slate-500 hover:text-slate-800"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Change email
            </button>
            <button
              type="button"
              onClick={handleResendOtp}
              className="font-medium text-blue-600 hover:underline"
            >
              Resend code
            </button>
          </div>
        </form>
      )}

      {step === "password" && (
        <form onSubmit={handleCompleteSignup} className="space-y-4">
          <div className="flex items-center gap-2 rounded-lg bg-emerald-50 p-3 text-xs text-emerald-800">
            <ShieldCheck className="h-4 w-4 shrink-0" />
            <span>Ownership verified for {email}</span>
          </div>
          <Field label="Gym name" required>
            <Input value={gymName} onChange={(e) => setGymName(e.target.value)} required />
          </Field>
          <Field label="Owner full name" required>
            <Input value={ownerName} onChange={(e) => setOwnerName(e.target.value)} placeholder="Arjun Mehta" required />
          </Field>
          <Field label="WhatsApp / Mobile number">
            <Input value={contactNumber} onChange={(e) => setContactNumber(e.target.value)} placeholder="9876543210" />
          </Field>
          <Field label="Create password" required hint="Minimum 8 characters with letters and numbers.">
            <Input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              minLength={8}
              required
            />
          </Field>
          <Button type="submit" className="w-full" loading={loading}>
            Create Gym Admin Account
          </Button>
        </form>
      )}
    </AuthShell>
  );
};

export const RequestAccessPage: React.FC = () => {
  const [params] = useSearchParams();
  const [form, setForm] = useState({
    gym_name: "",
    owner_name: "",
    business_email: params.get("email") || "",
    mobile_number: "",
    address: "",
    city: "",
    additional_info: "",
  });
  const [submitted, setSubmitted] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiRequest<{ message: string }>("/auth/request-access", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setSubmitted(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Submission failed.");
    } finally {
      setLoading(false);
    }
  };

  if (submitted) {
    return (
      <AuthShell title="Request received" subtitle="Thank you for your interest in GymFlow.">
        <div className="space-y-4 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
            <CheckCircle2 className="h-6 w-6" />
          </div>
          <p className="text-sm text-slate-700">{submitted}</p>
          <Link to="/" className="block">
            <Button variant="outline" className="w-full">Back to Home</Button>
          </Link>
        </div>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      title="Request GymFlow access"
      subtitle="Submit your gym details. Our team reviews and approves new gyms quickly."
      footer={
        <>
          Already approved?{" "}
          <Link to="/register-gym" className="font-medium text-blue-600 hover:underline">
            Complete registration
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-3.5">
        {error && <AlertBanner tone="error" message={error} />}
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
          <Field label="Gym name" required>
            <Input value={form.gym_name} onChange={(e) => setForm({ ...form, gym_name: e.target.value })} required />
          </Field>
          <Field label="Owner name" required>
            <Input value={form.owner_name} onChange={(e) => setForm({ ...form, owner_name: e.target.value })} required />
          </Field>
        </div>
        <Field label="Business email" required>
          <Input
            type="email"
            value={form.business_email}
            onChange={(e) => setForm({ ...form, business_email: e.target.value })}
            required
          />
        </Field>
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
          <Field label="Mobile number" required>
            <Input value={form.mobile_number} onChange={(e) => setForm({ ...form, mobile_number: e.target.value })} required />
          </Field>
          <Field label="City" required>
            <Input value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} required />
          </Field>
        </div>
        <Field label="Gym address" required>
          <Input value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} required />
        </Field>
        <Field label="Additional information">
          <Textarea
            value={form.additional_info}
            onChange={(e) => setForm({ ...form, additional_info: e.target.value })}
            placeholder="Number of branches, launch timeline, etc."
          />
        </Field>
        <Button type="submit" className="w-full" loading={loading}>
          Submit Access Request
        </Button>
      </form>
    </AuthShell>
  );
};

export const ForgotPasswordPage: React.FC = () => {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiRequest<{ message: string }>("/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setMessage(res.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell
      title="Reset your password"
      subtitle="Enter your account email and we'll send a secure reset link."
      footer={<Link to="/login" className="font-medium text-blue-600 hover:underline">Back to login</Link>}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {message && <AlertBanner tone="success" message={message} />}
        <Field label="Account email" required>
          <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </Field>
        <Button type="submit" className="w-full" loading={loading}>
          Send Reset Link
        </Button>
      </form>
    </AuthShell>
  );
};

export const ResetPasswordPage: React.FC = () => {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [newPassword, setNewPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const email = params.get("email") || "";
  const token = params.get("token") || "";

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiRequest<{ message: string }>("/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({ email, token, new_password: newPassword }),
      });
      setSuccess(res.message);
      setTimeout(() => navigate("/login"), 1800);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Password reset failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell title="Choose a new password" subtitle={`Resetting password for ${email || "your account"}.`}>
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <AlertBanner tone="error" message={error} />}
        {success && <AlertBanner tone="success" message={success} />}
        <Field label="New password" required hint="Minimum 8 characters with letters and numbers.">
          <Input
            type="password"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            minLength={8}
            required
          />
        </Field>
        <Button type="submit" className="w-full" loading={loading}>
          Update Password
        </Button>
      </form>
    </AuthShell>
  );
};
