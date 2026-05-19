/**
 * Правила валидации, согласованные с Pydantic DTO на бэкенде.
 */

/** Минимальный запас до отправки (сек), как DELIVERY_SCHEDULE_MIN_FUTURE_SECONDS на API. */
export const SCHEDULE_MIN_FUTURE_MS = 1000;

/** Максимум чатов за один запрос (как DELIVERY_MAX_CHAT_IDS / Field max_length). */
export const MAX_CHAT_IDS_PER_REQUEST = 100;

export function parsePositiveInt(value: string): number | null {
  const trimmed = value.trim();
  if (!trimmed) return null;
  const parsed = Number.parseInt(trimmed, 10);
  if (!Number.isFinite(parsed) || parsed <= 0 || String(parsed) !== trimmed) {
    return null;
  }
  return parsed;
}

/**
 * Уникальные внешние max_chat_id (в MAX часто отрицательные); 0 недопустим.
 */
export function normalizeChatIds(selected: Iterable<number>): number[] {
  const unique = new Set<number>();
  for (const id of selected) {
    if (!Number.isInteger(id) || id === 0) continue;
    unique.add(id);
  }
  return Array.from(unique);
}

export type ScheduleValidationResult =
  | { ok: true; iso: string; date: Date }
  | { ok: false; message: string };

/**
 * Проверка даты планирования: не NaN и строго в будущем (с допуском SCHEDULE_MIN_FUTURE_MS).
 */
export function validateScheduleDate(date: Date | null, now = new Date()): ScheduleValidationResult {
  if (!date || Number.isNaN(date.getTime())) {
    return { ok: false, message: "Укажите корректные дату и время отправки." };
  }
  if (date.getTime() <= now.getTime() + SCHEDULE_MIN_FUTURE_MS) {
    return { ok: false, message: "Время отправки должно быть в будущем." };
  }
  return { ok: true, iso: date.toISOString(), date };
}

export function validateDeliverySelection(
  messagePrimaryKey: number | null,
  chatIds: number[],
): string | null {
  if (messagePrimaryKey === null) {
    return "Выберите сообщение из списка.";
  }
  if (chatIds.length === 0) {
    return "Выберите хотя бы одну беседу.";
  }
  if (chatIds.length > MAX_CHAT_IDS_PER_REQUEST) {
    return `Не более ${MAX_CHAT_IDS_PER_REQUEST} бесед за один запрос.`;
  }
  return null;
}
