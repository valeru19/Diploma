/**
 * REST-обёртки авторизации MAX Mini App.
 *
 * Цепочка: init(initData) → при необходимости password → cookie → fetchAuthSession (/me).
 * logout отзывает токен на сервере; cookie снимается Set-Cookie с max-age=0.
 */
import { clearBearerAccessToken, setBearerAccessToken } from "@/api/authBearer";
import { apiClient, type AuthInterceptorConfig } from "@/api/client";

export interface MaxInitAuthResponse {
  password_required: boolean;
  authenticated: boolean;
  access_token?: string | null;
}

export interface AuthSession {
  authenticated: boolean;
  user_primary_key: number;
  max_user_id: number;
  is_admin?: boolean;
  role?: string;
  student_roster_pk?: number | null;
  full_name?: string | null;
  study_group?: string | null;
}

function applyAccessTokenFromAuthResponse(data: MaxInitAuthResponse): void {
  if (data.access_token) {
    setBearerAccessToken(data.access_token);
  }
}

export async function authInit(initData: string): Promise<MaxInitAuthResponse> {
  const { data } = await apiClient.post<MaxInitAuthResponse>("/auth/max/init", {
    init_data: initData,
  });
  applyAccessTokenFromAuthResponse(data);
  return data;
}

export async function authWithPassword(initData: string, password: string): Promise<MaxInitAuthResponse> {
  const { data } = await apiClient.post<MaxInitAuthResponse>("/auth/max/password", {
    init_data: initData,
    password,
  });
  applyAccessTokenFromAuthResponse(data);
  return data;
}

/** Не редиректить на /auth при 401 во время проверки или выхода — иначе гонка с AuthProvider. */
const sessionRequestConfig = { skipAuthRedirect: true } as AuthInterceptorConfig;

export async function fetchAuthSession(): Promise<AuthSession> {
  const { data } = await apiClient.get<AuthSession>("/auth/max/me", sessionRequestConfig);
  return data;
}

export async function authLogout(): Promise<void> {
  try {
    await apiClient.post("/auth/max/logout", undefined, { skipAuthRedirect: true } as AuthInterceptorConfig);
  } finally {
    clearBearerAccessToken();
  }
}
