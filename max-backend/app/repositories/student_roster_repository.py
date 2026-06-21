from sqlalchemy.ext.asyncio import AsyncSession

from app.models.student_roster import StudentRoster
from app.repositories.base_repository import BaseRepository


class StudentRosterRepository(BaseRepository[StudentRoster]):
    """Репозиторий эталонного справочника контингента."""

    def __init__(self) -> None:
        super().__init__(StudentRoster)

    async def find_by_normalized_credentials(
        self,
        session: AsyncSession,
        *,
        external_student_id_normalized: str,
        full_name_normalized: str,
    ) -> StudentRoster | None:
        """Ищет активную запись по нормализованным ID и ФИО."""
        return await self.find_by_conditions(
            session,
            {
                "external_student_id_normalized": external_student_id_normalized,
                "full_name_normalized": full_name_normalized,
                "is_active": True,
            },
            raise_if_not_found=False,
        )

    async def get_by_user_primary_key(
        self,
        session: AsyncSession,
        user_primary_key: int,
    ) -> StudentRoster | None:
        """Возвращает запись контингента, привязанную к MAX-пользователю."""
        return await self.find_by_field(
            session,
            "user_primary_key",
            user_primary_key,
            raise_if_not_found=False,
        )

    async def link_user(
        self,
        session: AsyncSession,
        roster_primary_key: int,
        user_primary_key: int,
    ) -> StudentRoster | None:
        """Привязывает запись контингента к пользователю MAX после успешного входа."""
        return await self.update(
            session,
            roster_primary_key,
            user_primary_key=user_primary_key,
        )
