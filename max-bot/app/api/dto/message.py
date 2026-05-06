from pydantic import BaseModel, ConfigDict, Field


class MessageCreateRequestDTO(BaseModel):
    """
    Тело запроса на создание сущности Message (контента рассылки).

    После создания:
    - API возвращает `primary_key`;
    - этот `primary_key` затем передается в `/deliveries/*` как `message_primary_key`.
    """
    model_config = ConfigDict(extra="forbid")

    # author_primary_key: кто создал Message в нашей системе (может быть None для системных сообщений).
    author_primary_key: int | None = Field(default=None, gt=0)
    # text: обязательный текст сообщения, который worker отправляет в MAX.
    text: str = Field(min_length=1, max_length=4000)


class MessageUpdateRequestDTO(BaseModel):
    """Тело частичного обновления Message."""
    model_config = ConfigDict(extra="forbid")

    # text: новое значение контента; передается в PATCH и обновляет запись Message.
    text: str | None = Field(default=None, min_length=1, max_length=4000)


class MessageDTO(BaseModel):
    """DTO чтения Message из API."""
    model_config = ConfigDict(extra="forbid")

    # primary_key: внутренний ID Message, используется в deliveries.
    primary_key: int
    author_primary_key: int | None
    text: str
