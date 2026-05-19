/**
 * Разбор тела ошибки FastAPI (`detail`: строка или массив) из ответа axios.
 * Используется в страницах после `catch` вместо голого `err.message`.
 */
function formatValidationItem(item: unknown): string {
  if (typeof item === "object" && item !== null) {
    const record = item as { msg?: string; loc?: unknown[] };
    if (typeof record.msg === "string") {
      const path = Array.isArray(record.loc) ? record.loc.filter((p) => p !== "body").join(".") : "";
      return path ? `${path}: ${record.msg}` : record.msg;
    }
  }
  return JSON.stringify(item);
}

export function extractApiError(err: unknown): string | null {
  if (typeof err === "object" && err !== null && "response" in err) {
    const response = (err as { response?: { status?: number; data?: { detail?: unknown } } }).response;
    const detail = response?.data?.detail;
    if (typeof detail === "string") {
      return detail;
    }
    if (Array.isArray(detail)) {
      return detail.map(formatValidationItem).join("; ");
    }
    if (response?.status === 500 && detail == null) {
      return "Ошибка сервера (500). Проверьте, что применены миграции БД: docker compose up --build";
    }
  }
  return null;
}
