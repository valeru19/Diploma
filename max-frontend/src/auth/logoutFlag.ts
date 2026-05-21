/** После явного выхода не выполнять автоматический authInit на /auth. */
export const LOGOUT_MANUAL_LOGIN_KEY = "max_auth_require_manual_login";

export function markLogoutRequiresManualLogin(): void {
  sessionStorage.setItem(LOGOUT_MANUAL_LOGIN_KEY, "1");
}

export function clearLogoutManualLoginFlag(): void {
  sessionStorage.removeItem(LOGOUT_MANUAL_LOGIN_KEY);
}

export function isLogoutManualLoginRequired(): boolean {
  return sessionStorage.getItem(LOGOUT_MANUAL_LOGIN_KEY) === "1";
}
