from pydantic import BaseModel, ConfigDict, Field


class CertificateTypeVariantDTO(BaseModel):
    """Вариант оформления вида справки."""

    model_config = ConfigDict(from_attributes=True)

    variant_code: str
    title: str
    description: str | None = None


class CertificateTypeDTO(BaseModel):
    """Элемент каталога видов справок."""

    model_config = ConfigDict(from_attributes=True)

    primary_key: int
    code: str
    short_title: str
    full_title: str
    description: str | None = None
    requires_variant: bool
    required_study_form: str | None = None
    variants: list[CertificateTypeVariantDTO] = Field(default_factory=list)


class CertificateRequestCreateDTO(BaseModel):
    """Создание заявки на справку."""

    model_config = ConfigDict(extra="forbid")

    certificate_type_id: int = Field(ge=1)
    variant_code: str | None = Field(default=None, max_length=64)
    language: str = Field(default="ru", min_length=2, max_length=16)
    copies_count: int = Field(default=1, ge=1, le=4)


class CertificateRequestDTO(BaseModel):
    """Заявка на справку для API."""

    model_config = ConfigDict(from_attributes=True)

    primary_key: int
    certificate_type_id: int
    certificate_type_code: str
    certificate_type_title: str
    variant_code: str | None = None
    variant_title: str | None = None
    language: str
    copies_count: int
    status: str
    created_at: object
    updated_at: object
    student_full_name: str | None = None
    student_study_group: str | None = None


class CertificateRequestStatusUpdateDTO(BaseModel):
    """Смена статуса заявки сотрудником деканата."""

    model_config = ConfigDict(extra="forbid")

    status: str = Field(min_length=1, max_length=32)


class CertificateRequestListDTO(BaseModel):
    """Пагинированный список заявок."""

    model_config = ConfigDict(extra="forbid")

    items: list[CertificateRequestDTO]
    total: int
