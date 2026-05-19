from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class MessageMediaItemDTO(BaseModel):
    """Краткие метаданные вложения для UI."""

    model_config = ConfigDict(extra="forbid")

    primary_key: int
    original_filename: str
    mime_type: str
    max_upload_type: str
    file_size_bytes: int


class MessageCreateRequestDTO(BaseModel):
    """
    Создание Message: текст и/или media_asset_ids (из POST /media/upload).
    """
    model_config = ConfigDict(extra="forbid")

    author_primary_key: int | None = Field(default=None, gt=0)
    text: str = Field(default="", max_length=4000)
    media_asset_id: int | None = Field(default=None, gt=0)
    media_asset_ids: list[int] = Field(default_factory=list, max_length=10)

    @field_validator("media_asset_ids")
    @classmethod
    def validate_media_asset_ids(cls, value: list[int]) -> list[int]:
        if len(value) != len(set(value)):
            raise ValueError("media_asset_ids must not contain duplicates")
        for asset_id in value:
            if asset_id <= 0:
                raise ValueError("each media_asset_id must be a positive integer")
        return value

    @model_validator(mode="after")
    def merge_legacy_single_media(self) -> "MessageCreateRequestDTO":
        ids = list(self.media_asset_ids)
        if self.media_asset_id is not None and self.media_asset_id not in ids:
            ids.insert(0, self.media_asset_id)
        self.media_asset_ids = ids
        return self

    @model_validator(mode="after")
    def require_text_or_media(self) -> "MessageCreateRequestDTO":
        has_text = bool(self.text.strip())
        has_media = len(self.media_asset_ids) > 0
        if not has_text and not has_media:
            raise ValueError("Either non-empty text or media_asset_ids is required")
        return self


class MessageUpdateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str | None = Field(default=None, max_length=4000)
    media_asset_id: int | None = Field(default=None, gt=0)
    media_asset_ids: list[int] | None = Field(default=None, max_length=10)

    @field_validator("media_asset_ids")
    @classmethod
    def validate_media_asset_ids(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        if len(value) != len(set(value)):
            raise ValueError("media_asset_ids must not contain duplicates")
        for asset_id in value:
            if asset_id <= 0:
                raise ValueError("each media_asset_id must be a positive integer")
        return value


class MessageDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary_key: int
    author_primary_key: int | None
    text: str
    media_asset_id: int | None = None
    media_asset_ids: list[int] = Field(default_factory=list)
    media_assets: list[MessageMediaItemDTO] = Field(default_factory=list)
