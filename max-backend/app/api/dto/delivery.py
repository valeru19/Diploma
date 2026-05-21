from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DeliveryCreateRequestDTO(BaseModel):
    """
    Тело запроса на создание задач доставки.

    Поток данных:
    - `message_primary_key` приходит из `/messages` (Message.primary_key);
    - `chat_ids` — это внешние chat id MAX, их сервис резолвит в внутренние Chat.primary_key;
    - `scheduled_at` используется worker-ом для отбора задач "пора отправлять".
    """
    model_config = ConfigDict(extra="forbid")

    # message_primary_key: ID уже созданной Message, которую нужно отправить.
    message_primary_key: int = Field(gt=0)
    # chat_ids: внешние MAX chat id (часто отрицательные), без дублей и без 0.
    chat_ids: list[int] = Field(min_length=1, max_length=100)

    @field_validator("chat_ids")
    @classmethod
    def validate_chat_ids(cls, value: list[int]) -> list[int]:
        if len(value) != len(set(value)):
            raise ValueError("chat_ids must not contain duplicates")
        for chat_id in value:
            if chat_id == 0:
                raise ValueError("each chat_id must be a non-zero integer")
        return value
    # source: источник постановки (api/manual/integration), пишется в логи.
    source: str = Field(default="api", max_length=32)
    # scheduled_at: время плановой отправки; для /send-now не требуется.
    scheduled_at: datetime | None = None


class DeliveryCreateResultDTO(BaseModel):
    """Ответ API после постановки в очередь."""
    model_config = ConfigDict(extra="forbid")

    # message_primary_key: подтверждение, какую Message поставили в очередь.
    message_primary_key: int
    # queue_item_primary_keys: созданные DeliveryQueue.primary_key по каждому чату.
    queue_item_primary_keys: list[int]
    # scheduled_at: нормализованное UTC-время, по которому worker будет отбирать задачи.
    scheduled_at: datetime
    # created_count: количество новых строк DeliveryQueue.
    created_count: int
    # updated_count: сколько существующих строк обновлено (новое время или повтор после отправки).
    updated_count: int = 0


class DeliveryQueueItemDTO(BaseModel):
    """Срез состояния одного элемента очереди доставки."""
    model_config = ConfigDict(extra="forbid")

    # primary_key: внутренний ID самой записи очереди.
    primary_key: int
    # message_primary_key/chat_primary_key: внутренние ссылки на Message и Chat.
    message_primary_key: int
    chat_primary_key: int
    # max_chat_id: внешний ID чата в MAX, именно он уходит во внешний API.
    max_chat_id: int
    # chat_title: подпись беседы в каталоге (для UI).
    chat_title: str | None = None
    # text: текст Message для удобной диагностики в API-ответе.
    text: str
    # scheduled_at/delivered_at: план/факт времени отправки.
    scheduled_at: datetime
    delivered_at: datetime | None
    # status/attempts/last_error: состояние жизненного цикла и диагностика ретраев.
    status: str
    attempts: int
    last_error: str | None
    # source: источник попытки (delivery_worker, web, startup); заполняется для scope=history.
    source: str | None = None


class DeliveryQueuePageDTO(BaseModel):
    """Страница очереди доставки с общим количеством записей."""

    model_config = ConfigDict(extra="forbid")

    items: list[DeliveryQueueItemDTO]
    total: int
