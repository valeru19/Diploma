from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base


class Message(Base):
    """
    Сообщение для рассылки.

    Хранит текст и опциональный payload с медиа-вложениями для будущего
    расширения (например, фотографиями).
    """

    author_primary_key: Mapped[int | None] = mapped_column(
        ForeignKey("users.primary_key"),
        nullable=True,
        index=True,
    )
    text: Mapped[str] = mapped_column(String(4000), nullable=False)
    media_payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    author: Mapped["User | None"] = relationship(back_populates="messages")
    queue_items: Mapped[list["DeliveryQueue"]] = relationship(back_populates="message")
