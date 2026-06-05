"""Add-only синхронизация локального каталога `chats` с GET /chats MAX API."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.max_chat_payload import extract_chat_id, extract_chat_title
from app.repositories.chat_repository import ChatRepository


async def sync_chats_catalog_add_only(
    session: AsyncSession,
    repository: ChatRepository,
    raw_items: list,
) -> int:
    """
    Создаёт строки `chats` для бесед MAX, которых ещё нет в каталоге.

    Ничего не удаляет: беседа, из которой бот вышел, не пересоздаётся.
    """
    if not isinstance(raw_items, list):
        return 0

    existing = await repository.get_all(session, order_by="primary_key")
    known: set[int] = {chat.max_chat_id for chat in existing}
    added = 0
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        chat_id = extract_chat_id(item)
        if chat_id is None or chat_id in known:
            continue
        await repository.create(
            session,
            max_chat_id=chat_id,
            title=extract_chat_title(item),
            is_active=True,
        )
        known.add(chat_id)
        added += 1
    return added
