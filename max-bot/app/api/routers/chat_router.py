from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, HTTPException, Request, Response, status

from app.api.dto.chat import ChatCreateRequestDTO, ChatDTO, ChatUpdateRequestDTO
from app.api.rate_limiter import limiter, settings
from app.api.services.chat_service import ChatService
from app.core.exceptions import NotFoundException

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
    return await service.list()


@router.get("/{chat_primary_key}", response_model=ChatDTO)
@limiter.limit(settings.api_rate_limit_read)
async def get_chat(
    request: Request,
    chat_primary_key: int,
    service: FromDishka[ChatService],
) -> ChatDTO:
    """Читает Chat по внутреннему ID."""
    _ = request
    try:
        return await service.get(chat_primary_key)
    except NotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found") from exc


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
    try:
        return await service.update(chat_primary_key, payload)
    except NotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found") from exc


@router.delete("/{chat_primary_key}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(settings.api_rate_limit_write)
async def delete_chat(
    request: Request,
    chat_primary_key: int,
    service: FromDishka[ChatService],
) -> Response:
    """Удаляет локальную запись Chat из нашей БД."""
    _ = request
    try:
        await service.delete(chat_primary_key)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except NotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found") from exc
