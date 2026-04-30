from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DeliveryCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=4000)
    chat_ids: list[int] = Field(min_length=1)
    author_primary_key: int | None = None
    media_payload: dict | None = None
    source: str = Field(default="api", max_length=32)
    scheduled_at: datetime | None = None


class DeliveryCreateResultDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_primary_key: int
    queue_item_primary_keys: list[int]
    scheduled_at: datetime
    created_count: int


class DeliveryQueueItemDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary_key: int
    message_primary_key: int
    chat_primary_key: int
    max_chat_id: int
    text: str
    scheduled_at: datetime
    delivered_at: datetime | None
    status: str
    attempts: int
    last_error: str | None
