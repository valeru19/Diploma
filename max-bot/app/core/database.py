from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db_helper import db_helper


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield AsyncSession для write-операций: commit при успехе, rollback при ошибке."""
    async with db_helper.session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise