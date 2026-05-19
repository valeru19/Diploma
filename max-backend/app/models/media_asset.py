from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base

if TYPE_CHECKING:
    from app.models.message import Message
    from app.models.message_media_link import MessageMediaLink


class MediaAsset(Base):
    """
    Метаданные файла в локальном storage/uploads.

    На диске файл лежит под UUID-именем (путь в file_path); original_filename — только в БД.
    """

    file_path: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(127), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # Тип для MAX API POST /uploads?type=…
    max_upload_type: Mapped[str] = mapped_column(String(16), nullable=False)

    messages: Mapped[list["Message"]] = relationship(back_populates="media_asset")
    message_links: Mapped[list["MessageMediaLink"]] = relationship(back_populates="media_asset")
