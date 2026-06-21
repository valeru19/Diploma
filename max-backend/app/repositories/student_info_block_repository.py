from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.student_info_block import StudentInfoBlock
from app.repositories.base_repository import BaseRepository


class StudentInfoBlockRepository(BaseRepository[StudentInfoBlock]):
    """Репозиторий блоков справочной страницы студента."""

    def __init__(self) -> None:
        super().__init__(StudentInfoBlock)

    async def list_active_ordered(self, session: AsyncSession) -> list[StudentInfoBlock]:
        """Возвращает опубликованные блоки в порядке отображения."""
        stmt = (
            select(StudentInfoBlock)
            .where(StudentInfoBlock.is_active.is_(True))
            .order_by(StudentInfoBlock.sort_order.asc(), StudentInfoBlock.primary_key.asc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())
