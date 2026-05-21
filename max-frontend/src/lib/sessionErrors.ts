/**
 * Различие «сессия умерла» vs «нет прав на действие».
 *
 * 401 — всегда logout.
 * 403 с текстом про автора/админа — НЕ logout (пользователь залогинен, но не может удалить чужое сообщение).
 * 403 с not authenticated / expired token — logout.
 */
export function shouldEndSessionOnHttpError(status: number | undefined, detail: string | null): boolean {
  if (status === 401) {
    return true;
  }
  if (status !== 403 || !detail) {
    return false;
  }
  const lower = detail.toLowerCase();
  if (lower.includes("автор") || lower.includes("администратор")) {
    return false;
  }
  if (
    lower.includes("not authenticated") ||
    lower.includes("требуется авторизация") ||
    lower.includes("invalid or expired token") ||
    lower.includes("недействительный или просроченный токен") ||
    lower.includes("token revoked") ||
    lower.includes("сессия завершена") ||
    lower.includes("forbidden")
  ) {
    return true;
  }
  return false;
}
