from typing import TYPE_CHECKING, ClassVar

from sqlalchemy import ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base

if TYPE_CHECKING:
    from app.models.media_asset import MediaAsset
    from app.models.message import Message


class MessageMediaLink(Base):
    """Связь сообщения с одним или несколькими MediaAsset (порядок в sort_order)."""

    __tablename__: ClassVar[str] = "message_media_links"
    __table_args__ = (
        UniqueConstraint("message_primary_key", "media_asset_id", name="uq_message_media_links_pair"),
    )

    message_primary_key: Mapped[int] = mapped_column(
        ForeignKey("messages.primary_key", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    media_asset_id: Mapped[int] = mapped_column(
        ForeignKey("media_assets.primary_key", ondelete="RESTRICT"),
        nullable=False,
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    message: Mapped["Message"] = relationship(back_populates="media_links")
    media_asset: Mapped["MediaAsset"] = relationship(back_populates="message_links")
