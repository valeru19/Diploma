/**
 * JWT мини-приложения: `AuthProvider` и `useAuth`, хранение в `localStorage`, проброс в axios.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { setAccessToken } from "@/api/client";

interface AuthState {  token: string | null;
  isAuthenticated: boolean;
  login: (token: string) => void;
  logout: () => void;
}

const STORAGE_KEY = "max_broadcast_access_token";

const AuthContext = createContext<AuthState | null>(null);

/**
 * Провайдер JWT: чтение/запись `localStorage`, вызов `setAccessToken` при смене токена.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(STORAGE_KEY));

  useEffect(() => {
    setAccessToken(token);
  }, [token]);

  const login = useCallback((nextToken: string) => {
    localStorage.setItem(STORAGE_KEY, nextToken);
    setToken(nextToken);
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem(STORAGE_KEY);
    setToken(null);
  }, []);

  const value = useMemo<AuthState>(
    () => ({ token, isAuthenticated: Boolean(token), login, logout }),
    [token, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/** Доступ к состоянию авторизации; только внутри `<AuthProvider>`. */
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside <AuthProvider>");
  }
  return ctx;
}
