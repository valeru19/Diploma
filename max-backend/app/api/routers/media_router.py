"""
Загрузка медиафайлов в локальное storage для последующей привязки к Message.

Защита: protected_router в registry.py.
"""

from typing import Annotated

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, File, Request, UploadFile, status

from app.api.dto.media import MediaAssetDTO
from app.api.rate_limiter import limiter, settings
from app.api.services.media_service import MediaService

router = APIRouter(
    prefix="/media",
    tags=["media"],
    route_class=DishkaRoute,
)


@router.post("/upload", response_model=MediaAssetDTO, status_code=status.HTTP_201_CREATED)
@limiter.limit(settings.api_rate_limit_write)
async def upload_media(
    request: Request,
    service: FromDishka[MediaService],
    file: Annotated[UploadFile, File(description="Фото, видео или файл для рассылки")],
) -> MediaAssetDTO:
    """Загрузка медиа в storage/uploads; возвращает media_asset_id для Message."""
    _ = request
    return await service.upload(file)
