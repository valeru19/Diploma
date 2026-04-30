from app.models.message import Message
from app.repositories.base_repository import BaseRepository


class MessageRepository(BaseRepository[Message]):
    """Репозиторий сообщений на базе общего BaseRepository."""

    def __init__(self) -> None:
        super().__init__(Message)
