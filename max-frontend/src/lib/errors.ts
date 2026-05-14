/**
 * Разбор тела ошибки FastAPI (`detail`: строка или массив) из ответа axios.
 * Используется в страницах после `catch` вместо голого `err.message`.
 */
export function extractApiError(err: unknown): string | null {
  if (typeof err === "object" && err !== null && "response" in err) {
    const response = (err as { response?: { data?: { detail?: unknown } } }).response;
    const detail = response?.data?.detail;
    if (typeof detail === "string") {
      return detail;
    }
    if (Array.isArray(detail)) {
      return detail.map((item) => JSON.stringify(item)).join("; ");
    }
  }
  return null;
}
