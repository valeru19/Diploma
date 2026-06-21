from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base

if TYPE_CHECKING:
    from app.models.message import Message
    from app.models.student_roster import StudentRoster


class User(Base):
    """Пользователь, инициирующий рассылки и создающий сообщения."""

    max_user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    password_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    password_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    messages: Mapped[list["Message"]] = relationship(back_populates="author")
    student_roster: Mapped["StudentRoster | None"] = relationship(
        back_populates="user",
        uselist=False,
    )
