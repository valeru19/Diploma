"""
HTTP API каталога сообщений рассылки.

Все ручки защищены AUTH_REQUIRED в main.py (JWT в cookie или Bearer).
DELETE дополнительно принимает current_user для проверки автора/админа.
"""

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, HTTPException, Request, Response, status

from app.api.routers.dependencies import CURRENT_USER_DEPENDENCY
from app.models.user import User
from app.api.dto.message import MessageCreateRequestDTO, MessageDTO, MessageUpdateRequestDTO
from app.api.rate_limiter import limiter, settings
from app.api.services.message_service import (
    InvalidAuthorException,
    InvalidMediaAssetException,
    MessageDeleteForbiddenException,
    MessageService,
)
from app.core.exceptions import NotFoundException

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
    try:
        return await service.create(payload)
    except InvalidAuthorException as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="author_primary_key does not exist",
        ) from exc
    except InvalidMediaAssetException as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="media_asset_id does not exist",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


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
    try:
        return await service.get(message_primary_key)
    except NotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found") from exc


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
    try:
        return await service.update(message_primary_key, payload)
    except NotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found") from exc
    except InvalidMediaAssetException as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="media_asset_id does not exist",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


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
    try:
        await service.delete(
            message_primary_key,
            actor_user_primary_key=current_user.primary_key,
            actor_max_user_id=current_user.max_user_id,
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except NotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found") from exc
    except MessageDeleteForbiddenException as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Удалять сообщение может только его автор или администратор",
        ) from exc
