from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base
from app.models.message_media_link import MessageMediaLink

if TYPE_CHECKING:
    from app.models.delivery_queue import DeliveryQueue
    from app.models.media_asset import MediaAsset
    from app.models.message_media_link import MessageMediaLink
    from app.models.user import User


class Message(Base):
    """
    Сообщение для рассылки.

    Текст и/или вложения (message_media_links → MediaAsset; media_asset_id — первое вложение для совместимости).
    """

    # author_primary_key: кто создал сообщение в нашей системе; nullable для системных/технич. сообщений.
    author_primary_key: Mapped[int | None] = mapped_column(
        ForeignKey("users.primary_key"),
        nullable=True,
        index=True,
    )
    # text: тело сообщения в MAX API (может быть пустым, если есть медиа).
    text: Mapped[str] = mapped_column(String(4000), nullable=False, default="")
    media_asset_id: Mapped[int | None] = mapped_column(
        ForeignKey("media_assets.primary_key"),
        nullable=True,
        index=True,
    )

    author: Mapped["User | None"] = relationship(back_populates="messages")
    media_asset: Mapped["MediaAsset | None"] = relationship(back_populates="messages")
    media_links: Mapped[list["MessageMediaLink"]] = relationship(
        back_populates="message",
        cascade="all, delete-orphan",
        order_by=MessageMediaLink.sort_order,
    )
    queue_items: Mapped[list["DeliveryQueue"]] = relationship(back_populates="message")
