/**
 * Глобальное состояние авторизации (React Context).
 *
 * Модель:
 * - «Залогинен» = успешный ответ GET /auth/max/me (cookie уже есть у браузера).
 * - После init/password сервер Set-Cookie; фронт только вызывает refreshSession / markAuthenticated.
 * - logout: POST /auth/max/logout (отзыв jti на бэке) + session = null.
 *
 * Связь с api/client.ts: registerUnauthorizedHandler сбрасывает сессию при 401/expired token.
 */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { authLogout, fetchAuthSession, type AuthSession } from "@/api/auth";
import { clearBearerAccessToken } from "@/api/authBearer";
import { markLogoutRequiresManualLogin } from "@/auth/logoutFlag";
import { registerUnauthorizedHandler } from "@/api/client";

interface AuthState {
  isAuthenticated: boolean;
  isLoading: boolean;
  session: AuthSession | null;
  /** После успешного init/password cookie уже установлен сервером. */
  markAuthenticated: () => Promise<boolean>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<boolean>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [session, setSession] = useState<AuthSession | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refreshSession = useCallback(async (): Promise<boolean> => {
    try {
      const next = await fetchAuthSession();
      setSession(next);
      return true;
    } catch {
      setSession(null);
      return false;
    }
  }, []);

  const logout = useCallback(async () => {
    markLogoutRequiresManualLogin();
    try {
      await authLogout();
    } catch {
      clearBearerAccessToken();
      /* cookie может быть уже недействительна */
    }
    setSession(null);
  }, []);

  const markAuthenticated = useCallback(() => refreshSession(), [refreshSession]);

  // Любой защищённый запрос с «протухшей» сессией → выход и /auth (см. shouldEndSessionOnHttpError).
  useEffect(() => {
    registerUnauthorizedHandler(() => {
      clearBearerAccessToken();
      setSession(null);
      if (!location.pathname.startsWith("/auth")) {
        navigate("/auth", { replace: true, state: { from: location } });
      }
    });
  }, [navigate, location]);

  // При старте приложения один раз проверяем cookie через /auth/max/me.
  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    void refreshSession().finally(() => {
      if (!cancelled) setIsLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [refreshSession]);

  const value = useMemo<AuthState>(
    () => ({
      isAuthenticated: Boolean(session?.authenticated),
      isLoading,
      session,
      markAuthenticated,
      logout,
      refreshSession,
    }),
    [session, isLoading, markAuthenticated, logout, refreshSession],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside <AuthProvider>");
  }
  return ctx;
}
