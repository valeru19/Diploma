from typing import TYPE_CHECKING, ClassVar

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base

if TYPE_CHECKING:
    from app.models.certificate_type import CertificateType


class CertificateTypeVariant(Base):
    """Вариант оформления вида справки (например стандартная / развёрнутая)."""

    __tablename__: ClassVar[str] = "certificate_variants"
    __table_args__ = (
        UniqueConstraint(
            "certificate_type_id",
            "variant_code",
            name="uq_certificate_variant_code",
        ),
    )

    certificate_type_id: Mapped[int] = mapped_column(
        ForeignKey("certificate_types.primary_key"),
        nullable=False,
        index=True,
    )
    variant_code: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    certificate_type: Mapped["CertificateType"] = relationship(back_populates="variants")
