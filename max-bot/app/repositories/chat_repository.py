from app.models.chat import Chat
from app.repositories.base_repository import BaseRepository


class ChatRepository(BaseRepository[Chat]):
    """Репозиторий бесед на базе общего BaseRepository."""

    def __init__(self) -> None:
        super().__init__(Chat)
