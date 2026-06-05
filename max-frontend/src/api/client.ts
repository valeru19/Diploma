/**
 * Единый HTTP-клиент приложения (axios).
 *
 * Безопасность:
 * - `withCredentials: true` — браузер отправляет HttpOnly cookie с JWT; JavaScript не видит токен.
 * - В localStorage токен намеренно НЕ пишется (см. AuthContext).
 *
 * Обработка сессии:
 * - `AuthProvider` регистрирует `registerUnauthorizedHandler` — при «конце сессии» сбрасывает state и ведёт на /auth.
 * - Запросы вроде GET /auth/max/me передают `skipAuthRedirect: true`, чтобы 401 при проверке сессии
 *   не вызывал бесконечный редирект.
 */
import axios, { AxiosError, AxiosInstance, InternalAxiosRequestConfig } from "axios";

import { getBearerAccessToken } from "@/api/authBearer";
import { extractApiError } from "@/lib/errors";
import { shouldEndSessionOnHttpError } from "@/lib/sessionErrors";

/** Базовый URL API; в dev Vite проксирует /api → бэкенд (см. vite.config). */
const BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api";

export const apiClient: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: 15_000,
  withCredentials: true,
});

apiClient.interceptors.request.use((config) => {
  const token = getBearerAccessToken();
  if (token && !config.headers.Authorization) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

/** Расширение конфига axios для отключения автоматического logout на конкретном запросе. */
export type AuthInterceptorConfig = InternalAxiosRequestConfig & {
  skipAuthRedirect?: boolean;
};

/** Колбэк из AuthContext: очистить session и navigate('/auth'). */
let onUnauthorized: (() => void) | null = null;

export function registerUnauthorizedHandler(handler: () => void): void {
  onUnauthorized = handler;
}

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const status = error.response?.status;
    const config = error.config as AuthInterceptorConfig | undefined;
    const detail = extractApiError(error);
    if (onUnauthorized && !config?.skipAuthRedirect && shouldEndSessionOnHttpError(status, detail)) {
      onUnauthorized();
    }
    return Promise.reject(error);
  },
);
