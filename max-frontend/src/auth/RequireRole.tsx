import { Navigate, useLocation } from "react-router-dom";

import { useAuth } from "@/auth/AuthContext";
import { isStudentRole } from "@/auth/roleTypes";

interface RequireDeanProps {
  children: React.ReactNode;
}

export function RequireDean({ children }: RequireDeanProps) {
  const { session, isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return <p className="muted auth-hint">Проверка доступа…</p>;
  }
  if (!isAuthenticated) {
    return <Navigate to="/auth" replace state={{ from: location }} />;
  }
  if (isStudentRole(session?.role)) {
    return <Navigate to="/student" replace />;
  }
  return children;
}

interface RequireStudentProps {
  children: React.ReactNode;
}

export function RequireStudent({ children }: RequireStudentProps) {
  const { session, isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return <p className="muted auth-hint">Проверка доступа…</p>;
  }
  if (!isAuthenticated) {
    return <Navigate to="/auth" replace state={{ from: location }} />;
  }
  if (!isStudentRole(session?.role)) {
    return <Navigate to="/messages" replace />;
  }
  return children;
}
