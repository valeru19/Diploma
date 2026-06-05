"""
HTTP API локального каталога чатов и синхронизации с MAX Platform.

Защита: protected_router в registry.py.
"""

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Request, Response, status

from app.api.dto.chat import (
    ChatCreateRequestDTO,
    ChatDTO,
    ChatUpdateRequestDTO,
    MaxPlatformChatDTO,
)
from app.api.rate_limiter import limiter, settings
from app.api.services.chat_service import ChatService

router = APIRouter(
    prefix="/chats",
    tags=["chats"],
    route_class=DishkaRoute,
)


@router.post("", response_model=ChatDTO, status_code=status.HTTP_201_CREATED)
@limiter.limit(settings.api_rate_limit_write)
async def create_chat(
    request: Request,
    payload: ChatCreateRequestDTO,
    service: FromDishka[ChatService],
) -> ChatDTO:
    """Создает локальную сущность Chat с внешним `max_chat_id`."""
    _ = request
    return await service.create(payload)


@router.get("", response_model=list[ChatDTO])
@limiter.limit(settings.api_rate_limit_read)
async def list_chats(
    request: Request,
    service: FromDishka[ChatService],
) -> list[ChatDTO]:
    """Возвращает локальный каталог чатов для выбора целей доставки."""
    _ = request
    return await service.list_catalog()


@router.get("/from-max-platform", response_model=list[MaxPlatformChatDTO])
@limiter.limit(settings.api_rate_limit_read)
async def list_chats_from_max_platform(
    request: Request,
    service: FromDishka[ChatService],
) -> list[MaxPlatformChatDTO]:
    """Список бесед MAX, где состоит бот, с отметкой о записи в локальном каталоге."""
    _ = request
    return await service.list_platform_bot_chats()


@router.post("/sync-catalog", response_model=list[ChatDTO])
@limiter.limit(settings.api_rate_limit_write)
async def sync_chats_catalog(
    request: Request,
    service: FromDishka[ChatService],
) -> list[ChatDTO]:
    """
    Синхронизировать каталог с MAX и вернуть актуальный список.

    Вызывается мини-приложением на странице «Беседы», чтобы новая беседа появилась
    сразу после добавления бота, не дожидаясь Celery beat.
    """
    _ = request
    await service.sync_platform_chats_into_catalog()
    return await service.list_catalog()


@router.get("/{chat_primary_key}", response_model=ChatDTO)
@limiter.limit(settings.api_rate_limit_read)
async def get_chat(
    request: Request,
    chat_primary_key: int,
    service: FromDishka[ChatService],
) -> ChatDTO:
    """Читает Chat по внутреннему ID."""
    _ = request
    return await service.get(chat_primary_key)


@router.patch("/{chat_primary_key}", response_model=ChatDTO)
@limiter.limit(settings.api_rate_limit_write)
async def update_chat(
    request: Request,
    chat_primary_key: int,
    payload: ChatUpdateRequestDTO,
    service: FromDishka[ChatService],
) -> ChatDTO:
    """Обновляет `title/is_active`; при `is_active=false` worker не отправляет в чат."""
    _ = request
    return await service.update(chat_primary_key, payload)


@router.delete("/{chat_primary_key}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(settings.api_rate_limit_write)
async def delete_chat(
    request: Request,
    chat_primary_key: int,
    service: FromDishka[ChatService],
) -> Response:
    """Удаляет локальную запись Chat из нашей БД."""
    _ = request
    await service.delete(chat_primary_key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# POST-алиасы записи: часть reverse-proxy режет PATCH/DELETE (405 Method Not Allowed),
# поэтому фронт mini app использует эти эндпоинты вместо PATCH/DELETE.
@router.post("/{chat_primary_key}/update", response_model=ChatDTO)
@limiter.limit(settings.api_rate_limit_write)
async def update_chat_via_post(
    request: Request,
    chat_primary_key: int,
    payload: ChatUpdateRequestDTO,
    service: FromDishka[ChatService],
) -> ChatDTO:
    """POST-алиас PATCH /chats/{id}."""
    _ = request
    return await service.update(chat_primary_key, payload)


@router.post("/{chat_primary_key}/delete", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(settings.api_rate_limit_write)
async def delete_chat_via_post(
    request: Request,
    chat_primary_key: int,
    service: FromDishka[ChatService],
) -> Response:
    """POST-алиас DELETE /chats/{id}."""
    _ = request
    await service.delete(chat_primary_key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
