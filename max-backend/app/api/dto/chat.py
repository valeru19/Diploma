from pydantic import BaseModel, ConfigDict, Field


class ChatCreateRequestDTO(BaseModel):
    """
    Тело запроса на создание локальной сущности Chat.

    Важно:
    - `max_chat_id` — внешний ID MAX;
    - внутренний `Chat.primary_key` создается в БД автоматически и используется в DeliveryQueue.
    """
    model_config = ConfigDict(extra="forbid")

    # max_chat_id: внешний ID чата в MAX.
    max_chat_id: int
    # title: локальное имя для удобства в интерфейсе/админке.
    title: str | None = Field(default=None, max_length=255)
    # is_active: флаг разрешения отправки в чат.
    is_active: bool = True


class ChatUpdateRequestDTO(BaseModel):
    """Тело частичного обновления служебных полей Chat."""
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=255)
    is_active: bool | None = None


class ChatDTO(BaseModel):
    """DTO чтения Chat из API."""
    model_config = ConfigDict(extra="forbid")

    # primary_key: внутренний ID Chat в нашей БД.
    primary_key: int
    # max_chat_id: внешний идентификатор MAX для реальной отправки наружу.
    max_chat_id: int
    title: str | None
    is_active: bool


class MaxPlatformChatDTO(BaseModel):
    """Одна беседа из MAX GET /chats (где бот состоит) + флаг наличия в локальном каталоге."""

    model_config = ConfigDict(extra="forbid")

    max_chat_id: int
    title: str | None
    in_catalog: bool
    catalog_primary_key: int | None = None
    # catalog_is_active: None, если беседы ещё нет в локальном каталоге.
    catalog_is_active: bool | None = None
