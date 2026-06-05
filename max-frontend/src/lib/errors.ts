/**
 * Разбор тела ошибки FastAPI (`detail`: строка или массив) из ответа axios.
 * Используется в страницах после `catch` вместо голого `err.message`.
 */
function formatValidationItem(item: unknown): string {
  if (typeof item === "object" && item !== null) {
    const record = item as { msg?: string; loc?: unknown[] };
    if (typeof record.msg === "string") {
      const path = Array.isArray(record.loc) ? record.loc.filter((p) => p !== "body").join(".") : "";
      const msg = localizeApiErrorMessage(record.msg);
      return path ? `${path}: ${msg}` : msg;
    }
  }
  return JSON.stringify(item);
}

type ErrorLocalizationRule = {
  pattern: RegExp;
  replace: string | ((match: RegExpMatchArray) => string);
};

/** Запасной перевод, если бэкенд ещё вернул английский detail (старый деплой, Pydantic). */
const API_ERROR_LOCALIZATION: ErrorLocalizationRule[] = [
  {
    pattern: /^Extension (.+) is not allowed$/i,
    replace: (m) => `Расширение «${m[1]}» не поддерживается`,
  },
  { pattern: /^File must have an extension$/i, replace: "У файла должно быть расширение" },
  { pattern: /^Filename is required$/i, replace: "Имя файла обязательно" },
  {
    pattern: /^Could not detect file type/i,
    replace: "Не удалось определить тип файла по содержимому",
  },
  {
    pattern: /^File content does not match/i,
    replace: "Содержимое файла не соответствует заявленному типу",
  },
  { pattern: /^File exceeds/i, replace: "Размер файла превышает допустимый лимит" },
  { pattern: /^Invalid MAX initData$/i, replace: "Неверные данные initData MAX" },
  { pattern: /^Invalid access password$/i, replace: "Неверный ключ доступа" },
  {
    pattern: /^Too many password attempts/i,
    replace: "Слишком много попыток ввода пароля",
  },
  {
    pattern: /^Password verification required$/i,
    replace: "Требуется подтверждение пароля деканата",
  },
  { pattern: /^Not authenticated$/i, replace: "Требуется авторизация" },
  {
    pattern: /^Invalid or expired token$/i,
    replace: "Недействительный или просроченный токен",
  },
  { pattern: /^Token revoked$/i, replace: "Сессия завершена (выход из системы)" },
  { pattern: /^User not found$/i, replace: "Пользователь не найден" },
  { pattern: /^Chat not found$/i, replace: "Беседа не найдена" },
  { pattern: /^Message not found$/i, replace: "Сообщение не найдено" },
  {
    pattern: /^author_primary_key does not exist$/i,
    replace: "Указанный автор сообщения не найден",
  },
  {
    pattern: /^media_asset_id does not exist$/i,
    replace: "Вложение с указанным идентификатором не найдено",
  },
  { pattern: /^Field required$/i, replace: "Обязательное поле не заполнено" },
  { pattern: /^Input should be/i, replace: "Некорректное значение поля" },
];

export function localizeApiErrorMessage(detail: string): string {
  const trimmed = detail.trim();
  for (const { pattern, replace } of API_ERROR_LOCALIZATION) {
    const match = trimmed.match(pattern);
    if (match) {
      return typeof replace === "function" ? replace(match) : replace;
    }
  }
  return trimmed;
}

export function extractApiError(err: unknown): string | null {
  if (typeof err === "object" && err !== null && "response" in err) {
    const response = (err as { response?: { status?: number; data?: { detail?: unknown } } }).response;
    const detail = response?.data?.detail;
    if (typeof detail === "string") {
      return localizeApiErrorMessage(detail);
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
