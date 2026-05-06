from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base

if TYPE_CHECKING:
    from app.models.delivery_queue import DeliveryQueue
    from app.models.user import User


class Message(Base):
    """
    Сообщение для рассылки.

    Хранит текст рассылки.
    """

    # author_primary_key: кто создал сообщение в нашей системе; nullable для системных/технич. сообщений.
    author_primary_key: Mapped[int | None] = mapped_column(
        ForeignKey("users.primary_key"),
        nullable=True,
        index=True,
    )
    # text: основной контент, который worker передает в MAX API как тело сообщения.
    text: Mapped[str] = mapped_column(String(4000), nullable=False)

    # queue_items: все запланированные доставки этой Message по разным чатам.
    author: Mapped["User | None"] = relationship(back_populates="messages")
    queue_items: Mapped[list["DeliveryQueue"]] = relationship(back_populates="message")
