/**
 * Bearer JWT в памяти сессии вкладки (не localStorage).
 *
 * Desktop MAX и некоторые браузеры блокируют HttpOnly cookie в iframe;
 * бэкенд дублирует токен в теле init/password — подставляем Authorization.
 */

let bearerAccessToken: string | null = null;

export function setBearerAccessToken(token: string | null | undefined): void {
  bearerAccessToken = token?.trim() ? token.trim() : null;
}

export function getBearerAccessToken(): string | null {
  return bearerAccessToken;
}

export function clearBearerAccessToken(): void {
  bearerAccessToken = null;
}
