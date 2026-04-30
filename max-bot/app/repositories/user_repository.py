from app.models.user import User
from app.repositories.base_repository import BaseRepository


class UserRepository(BaseRepository[User]):
    """Репозиторий пользователей на базе общего BaseRepository."""

    def __init__(self) -> None:
        super().__init__(User)
