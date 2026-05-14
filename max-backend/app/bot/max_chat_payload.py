"""Разбор элементов ответа MAX API GET /chats (список бесед, где состоит бот)."""


def extract_chat_id(item: dict) -> int | None:
    """
    Достаёт chat_id из элемента ответа MAX API.

    MAX может вернуть идентификатор как `chat_id`, `id`, число или числовую
    строку. Поддерживаются отрицательные id (групповые чаты).
    """
    raw_chat_id = item.get("chat_id") or item.get("id")
    if isinstance(raw_chat_id, int):
        return raw_chat_id
    if isinstance(raw_chat_id, str) and raw_chat_id.lstrip("-").isdigit():
        return int(raw_chat_id)
    return None


def extract_chat_title(item: dict) -> str | None:
    """Человекочитаемое имя беседы из payload MAX (набор возможных полей)."""
    for key in ("title", "name", "chat_title", "chat_name"):
        val = item.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    first = item.get("first_name")
    last = item.get("last_name")
    if isinstance(first, str) or isinstance(last, str):
        parts = [p for p in (first, last) if isinstance(p, str) and p.strip()]
        if parts:
            return " ".join(parts).strip()
    return None
