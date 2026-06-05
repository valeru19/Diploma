"""
Long polling MAX: приём входящих событий бота через GET /updates.

Зачем нужен: только так (или через webhook) бот узнаёт о входящих событиях —
команде /start, запуске бота пользователем (bot_started), новых сообщениях.
Без long polling бот умеет лишь рассылать (исходящие вызовы), но не реагировать.

Сейчас обрабатываем /start и bot_started — отвечаем справкой о боте.
Включается флагом MAX_LONG_POLLING_ENABLED=true. В MAX long polling и webhook
взаимоисключающи; для прод-нагрузки MAX рекомендует webhook, но для деканата
long polling достаточно. Должен работать ровно один экземпляр поллера.

Модуль самодостаточен: держит свой httpx-клиент к MAX (GET /updates, POST /messages),
чтобы не мешать общему MaxApiClient рассылки с его коротким таймаутом.
"""

import asyncio
import os

import httpx

from app.core.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

# Серверное ожидание событий (сек), допустимо 0..90 по контракту MAX.
_LONG_POLL_TIMEOUT_SEC = 30
# Пауза перед переподключением после сетевой ошибки/ошибки MAX.
_RECONNECT_DELAY_SEC = 3
# Типы событий, на которые подписан поллер.
_SUBSCRIBED_TYPES = "message_created,bot_started"

_DEFAULT_HELP_TEXT = (
    "Привет! Это бот рассылок деканата ПНИПУ.\n\n"
    "Через него деканат отправляет официальные объявления и уведомления в беседы MAX.\n\n"
    "• Чтобы получать рассылки в группе — добавьте бота в неё: беседа автоматически "
    "появится в панели деканата.\n"
    "• Подготовка сообщений и рассылок доступна сотрудникам деканата в мини-приложении.\n\n"
    "Команда /start — показать эту справку."
)


def _help_text() -> str:
    """Текст справки для /start; переопределяется переменной окружения BOT_HELP_TEXT."""
    override = os.getenv("BOT_HELP_TEXT", "").strip()
    return override or _DEFAULT_HELP_TEXT


def _is_start_command(text: str) -> bool:
    """/start, в т.ч. с упоминанием бота (/start@bot) или deep-link-аргументами."""
    stripped = text.strip()
    if not stripped:
        return False
    token = stripped.split()[0].split("@", 1)[0].lower()
    return token == "/start"


def _extract_chat_id(update: dict) -> int | None:
    """chat_id из bot_started (верхний уровень) или message_created (message.recipient)."""
    chat_id = update.get("chat_id")
    if isinstance(chat_id, int):
        return chat_id
    message = update.get("message")
    if isinstance(message, dict):
        recipient = message.get("recipient")
        if isinstance(recipient, dict) and isinstance(recipient.get("chat_id"), int):
            return recipient["chat_id"]
    return None


def _should_reply_help(update: dict) -> bool:
    """bot_started — всегда; message_created — только если текст это /start."""
    update_type = update.get("update_type")
    if update_type == "bot_started":
        return True
    if update_type == "message_created":
        message = update.get("message") or {}
        body = message.get("body") if isinstance(message, dict) else None
        text = body.get("text") if isinstance(body, dict) else None
        return isinstance(text, str) and _is_start_command(text)
    return False


async def _send_help(client: httpx.AsyncClient, chat_id: int, help_text: str) -> None:
    """Отправляет справку (POST /messages?chat_id=...); ошибки не валят цикл поллинга."""
    try:
        response = await client.post("/messages", params={"chat_id": chat_id}, json={"text": help_text})
        response.raise_for_status()
        logger.info("bot_help_sent", chat_id=chat_id)
    except httpx.HTTPError as exc:
        logger.warning("bot_help_send_failed", chat_id=chat_id, error=str(exc))


async def _handle_update(client: httpx.AsyncClient, update: dict, help_text: str) -> None:
    """Реагирует на /start и bot_started ответом со справкой."""
    if not isinstance(update, dict) or not _should_reply_help(update):
        return
    chat_id = _extract_chat_id(update)
    if chat_id is not None:
        await _send_help(client, chat_id, help_text)


async def run_long_polling(token: str) -> None:
    """
    Цикл long polling: GET /updates → обработка событий → продвижение marker.

    Завершается по CancelledError (остановка приложения в lifespan).
    """
    settings = get_settings()
    help_text = _help_text()
    marker: int | None = None

    client = httpx.AsyncClient(
        base_url=settings.max_api_base_url,
        headers={"Authorization": token, "Content-Type": "application/json"},
        timeout=_LONG_POLL_TIMEOUT_SEC + 15,
    )

    logger.info("long_polling_started")
    try:
        while True:
            params: dict[str, object] = {
                "timeout": _LONG_POLL_TIMEOUT_SEC,
                "types": _SUBSCRIBED_TYPES,
            }
            if marker is not None:
                params["marker"] = marker
            try:
                response = await client.get("/updates", params=params)
                response.raise_for_status()
                payload = response.json()
            except asyncio.CancelledError:
                raise
            except httpx.HTTPError as exc:
                logger.warning("long_polling_request_failed", error=str(exc))
                await asyncio.sleep(_RECONNECT_DELAY_SEC)
                continue

            updates = payload.get("updates")
            if isinstance(updates, list):
                for update in updates:
                    await _handle_update(client, update, help_text)

            next_marker = payload.get("marker")
            if isinstance(next_marker, int):
                marker = next_marker
    except asyncio.CancelledError:
        logger.info("long_polling_cancelled")
        raise
    finally:
        await client.aclose()
        logger.info("long_polling_stopped")
