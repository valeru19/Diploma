"""
HTTP API каталога сообщений рассылки.

Защита: protected_router в registry.py. DELETE принимает current_user для проверки автора/админа.
"""

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Request, Response, status

from app.api.dto.message import MessageCreateRequestDTO, MessageDTO, MessageUpdateRequestDTO
from app.api.rate_limiter import limiter, settings
from app.api.routers.dependencies import CURRENT_USER_DEPENDENCY
from app.api.services.message_service import MessageService
from app.models.user import User

router = APIRouter(
    prefix="/messages",
    tags=["messages"],
    route_class=DishkaRoute,
)


@router.post("", response_model=MessageDTO, status_code=status.HTTP_201_CREATED)
@limiter.limit(settings.api_rate_limit_write)
async def create_message(
    request: Request,
    payload: MessageCreateRequestDTO,
    service: FromDishka[MessageService],
) -> MessageDTO:
    """Создает Message, которая затем используется в deliveries."""
    _ = request
    return await service.create(payload)


@router.get("", response_model=list[MessageDTO])
@limiter.limit(settings.api_rate_limit_read)
async def list_messages(
    request: Request,
    service: FromDishka[MessageService],
) -> list[MessageDTO]:
    """Возвращает список Message, чтобы выбрать `message_primary_key` для deliveries."""
    _ = request
    return await service.list()


@router.get("/{message_primary_key}", response_model=MessageDTO)
@limiter.limit(settings.api_rate_limit_read)
async def get_message(
    request: Request,
    message_primary_key: int,
    service: FromDishka[MessageService],
) -> MessageDTO:
    """Читает одну Message по внутреннему ID."""
    _ = request
    return await service.get(message_primary_key)


@router.patch("/{message_primary_key}", response_model=MessageDTO)
@limiter.limit(settings.api_rate_limit_write)
async def update_message(
    request: Request,
    message_primary_key: int,
    payload: MessageUpdateRequestDTO,
    service: FromDishka[MessageService],
) -> MessageDTO:
    """Обновляет существующую Message; далее deliveries используют уже обновленный контент."""
    _ = request
    return await service.update(message_primary_key, payload)


@router.delete("/{message_primary_key}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(settings.api_rate_limit_write)
async def delete_message(
    request: Request,
    message_primary_key: int,
    service: FromDishka[MessageService],
    current_user: User = CURRENT_USER_DEPENDENCY,
) -> Response:
    """Удаляет Message из каталога контента (автор или администратор)."""
    _ = request
    await service.delete(
        message_primary_key,
        actor_user_primary_key=current_user.primary_key,
        actor_max_user_id=current_user.max_user_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# POST-алиасы записи: часть reverse-proxy режет PATCH/DELETE (405 Method Not Allowed),
# поэтому фронт mini app использует эти эндпоинты вместо PATCH/DELETE.
@router.post("/{message_primary_key}/update", response_model=MessageDTO)
@limiter.limit(settings.api_rate_limit_write)
async def update_message_via_post(
    request: Request,
    message_primary_key: int,
    payload: MessageUpdateRequestDTO,
    service: FromDishka[MessageService],
) -> MessageDTO:
    """POST-алиас PATCH /messages/{id}."""
    _ = request
    return await service.update(message_primary_key, payload)


@router.post("/{message_primary_key}/delete", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(settings.api_rate_limit_write)
async def delete_message_via_post(
    request: Request,
    message_primary_key: int,
    service: FromDishka[MessageService],
    current_user: User = CURRENT_USER_DEPENDENCY,
) -> Response:
    """POST-алиас DELETE /messages/{id}."""
    _ = request
    await service.delete(
        message_primary_key,
        actor_user_primary_key=current_user.primary_key,
        actor_max_user_id=current_user.max_user_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
