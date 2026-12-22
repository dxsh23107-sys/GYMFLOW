import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./contexts/AuthContext";
import { Spinner } from "./components/ui";
import {
  ForgotPasswordPage,
  LoginPage,
  RegisterGymPage,
  RequestAccessPage,
  ResetPasswordPage,
} from "./pages/AuthPages";
import { GymAdminDashboard } from "./pages/GymAdminDashboard";
import { LandingPage } from "./pages/LandingPage";
import { PublicGymPage } from "./pages/PublicGymPage";
import { SuperAdminDashboard } from "./pages/SuperAdminDashboard";

const ProtectedRoute: React.FC<{ role: "SUPER_ADMIN" | "GYM_ADMIN"; children: React.ReactNode }> = ({
  role,
  children,
}) => {
  const { session, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <Spinner label="Verifying session..." />
      </div>
    );
  }
  if (!session) return <Navigate to="/login" replace />;
  if (session.user.role !== role) {
    return <Navigate to={session.user.role === "SUPER_ADMIN" ? "/super-admin" : "/admin"} replace />;
  }
  return <>{children}</>;
};

export function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register-gym" element={<RegisterGymPage />} />
      <Route path="/request-access" element={<RequestAccessPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/gym/:slug" element={<PublicGymPage />} />

      <Route
        path="/super-admin/*"
        element={
          <ProtectedRoute role="SUPER_ADMIN">
            <SuperAdminDashboard />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin/*"
        element={
          <ProtectedRoute role="GYM_ADMIN">
            <GymAdminDashboard />
          </ProtectedRoute>
        }
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;
