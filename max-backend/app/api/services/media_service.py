from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.media import MediaAssetDTO
from app.core.config import Settings
from app.models.media_asset import MediaAsset
from app.repositories.media_asset_repository import MediaAssetRepository
from app.storage.local_media_storage import LocalMediaStorage, LocalMediaStorageError
from app.storage.media_validation import (
    MediaValidationError,
    ValidatedMediaMeta,
    extension_from_filename,
    max_bytes_for_upload_type,
    validate_extension,
    validate_uploaded_file,
)


class MediaUploadValidationError(Exception):
    """Невалидный файл (MIME, размер, расширение)."""


class MediaService:
    """
    Приём файла, валидация MIME/размера, сохранение на диск и запись MediaAsset в БД.
    """

    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        media_repository: MediaAssetRepository,
    ) -> None:
        self._session = session
        self._settings = settings
        self._repository = media_repository
        self._storage = LocalMediaStorage(Path(settings.media_upload_root))

    async def upload(self, upload: UploadFile) -> MediaAssetDTO:
        """
        Потоковая запись в storage/uploads, проверка заголовка и лимитов, создание строки media_assets.

        :returns: DTO с primary_key для POST /messages (media_asset_ids).
        """
        filename = upload.filename or ""
        if not filename.strip():
            raise MediaUploadValidationError("Имя файла обязательно")

        try:
            extension = extension_from_filename(filename)
            max_upload_type = validate_extension(extension)
        except MediaValidationError as exc:
            raise MediaUploadValidationError(str(exc)) from exc

        max_bytes = max_bytes_for_upload_type(
            max_upload_type,
            image_max=self._settings.media_image_max_bytes,
            video_max=self._settings.media_video_max_bytes,
            audio_max=self._settings.media_audio_max_bytes,
            file_max=self._settings.media_file_max_bytes,
        )

        placeholder_meta = ValidatedMediaMeta(
            mime_type="application/octet-stream",
            max_upload_type=max_upload_type,
            extension=extension,
        )
        relative_path = self._storage.build_relative_path(placeholder_meta)

        try:
            stored, header, total_bytes = self._storage.save_stream(
                upload.file,
                relative_path=relative_path,
                max_bytes=max_bytes,
                chunk_size=self._settings.media_upload_chunk_size,
            )
        except LocalMediaStorageError as exc:
            raise MediaUploadValidationError(str(exc)) from exc

        try:
            meta = validate_uploaded_file(
                original_filename=filename,
                header=header,
                total_bytes=total_bytes,
                image_max_bytes=self._settings.media_image_max_bytes,
                video_max_bytes=self._settings.media_video_max_bytes,
                audio_max_bytes=self._settings.media_audio_max_bytes,
                file_max_bytes=self._settings.media_file_max_bytes,
            )
        except MediaValidationError as exc:
            stored.absolute_path.unlink(missing_ok=True)
            raise MediaUploadValidationError(str(exc)) from exc

        asset = await self._repository.create(
            self._session,
            file_path=stored.relative_path,
            original_filename=filename,
            mime_type=meta.mime_type,
            file_size_bytes=total_bytes,
            max_upload_type=meta.max_upload_type,
        )
        return self._to_dto(asset)

    @staticmethod
    def _to_dto(asset: MediaAsset) -> MediaAssetDTO:
        return MediaAssetDTO(
            primary_key=asset.primary_key,
            original_filename=asset.original_filename,
            mime_type=asset.mime_type,
            file_size_bytes=asset.file_size_bytes,
            max_upload_type=asset.max_upload_type,
        )
