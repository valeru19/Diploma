/**
 * Обёртка для приватных маршрутов (см. routes.tsx).
 *
 * Пока идёт refreshSession — показываем заглушку.
 * Если cookie нет или /me вернул 401 — <Navigate to="/auth" /> с сохранением `from` для возврата после входа.
 */
import { type ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { useAuth } from "@/auth/AuthContext";

export function RequireAuth({ children }: { children: ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="card">
        <p className="muted">Проверка сессии…</p>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/auth" replace state={{ from: location }} />;
  }
  return <>{children}</>;
}
