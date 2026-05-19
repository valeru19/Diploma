from pydantic import BaseModel, ConfigDict, Field


class MediaAssetDTO(BaseModel):
    """Метаданные загруженного файла (без бинарного содержимого)."""

    model_config = ConfigDict(extra="forbid")

    primary_key: int
    original_filename: str
    mime_type: str
    file_size_bytes: int
    max_upload_type: str
