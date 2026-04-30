from app.models.broadcast_log import BroadcastLog
from app.repositories.base_repository import BaseRepository


class BroadcastRepository(BaseRepository[BroadcastLog]):
    """Репозиторий журнала рассылки на базе общего BaseRepository."""

    def __init__(self) -> None:
        super().__init__(BroadcastLog)
