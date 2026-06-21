"""
Сервис справочной информации для контура обучающегося.

Используется в `student_router` (GET /student/info-blocks).
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.student import StudentInfoBlockDTO, StudentProfileDTO
from app.repositories.student_info_block_repository import StudentInfoBlockRepository
from app.repositories.student_roster_repository import StudentRosterRepository


class StudentInfoService:
    """
    Отдаёт профиль обучающегося и блоки справочной страницы.

    Используется student_router после входа с ролью student.
    """

    def __init__(
        self,
        session: AsyncSession,
        student_roster_repository: StudentRosterRepository,
        student_info_block_repository: StudentInfoBlockRepository,
    ) -> None:
        self._session = session
        self._student_roster_repository = student_roster_repository
        self._student_info_block_repository = student_info_block_repository

    async def get_profile(self, student_roster_pk: int) -> StudentProfileDTO:
        """Возвращает профиль обучающегося по записи контингента."""
        roster = await self._student_roster_repository.get_by_id(
            self._session,
            student_roster_pk,
            raise_if_not_found=True,
        )
        return StudentProfileDTO(
            full_name=roster.full_name,
            study_group=roster.study_group,
            student_roster_pk=roster.primary_key,
            gender=roster.gender,
            study_form=roster.study_form,
        )

    async def list_info_blocks(self) -> list[StudentInfoBlockDTO]:
        """Возвращает опубликованные блоки справочной информации."""
        blocks = await self._student_info_block_repository.list_active_ordered(self._session)
        return [StudentInfoBlockDTO.model_validate(block) for block in blocks]
