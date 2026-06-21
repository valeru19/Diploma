from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base

if TYPE_CHECKING:
    from app.models.certificate_request import CertificateRequest
    from app.models.certificate_type_variant import CertificateTypeVariant


class CertificateType(Base):
    """Справочник видов справок, доступных для заказа студентом."""

    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    short_title: Mapped[str] = mapped_column(String(255), nullable=False)
    full_title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    requires_variant: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    required_study_form: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    variants: Mapped[list["CertificateTypeVariant"]] = relationship(
        back_populates="certificate_type",
        order_by="CertificateTypeVariant.primary_key",
    )
    certificate_requests: Mapped[list["CertificateRequest"]] = relationship(
        back_populates="certificate_type"
    )
