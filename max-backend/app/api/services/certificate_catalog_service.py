"""
Сервис каталога видов справок для контура обучающегося.

Используется в `student_router` (GET /student/certificate-types).
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.certificate import CertificateTypeDTO, CertificateTypeVariantDTO
from app.models.certificate_type import CertificateType
from app.repositories.certificate_type_repository import CertificateTypeRepository
from app.repositories.student_roster_repository import StudentRosterRepository


class CertificateCatalogService:
    """
    Отдаёт каталог видов справок с учётом формы обучения студента.

    Используется student_router при заказе справки.
    """

    def __init__(
        self,
        session: AsyncSession,
        certificate_type_repository: CertificateTypeRepository,
        student_roster_repository: StudentRosterRepository,
    ) -> None:
        self._session = session
        self._certificate_type_repository = certificate_type_repository
        self._student_roster_repository = student_roster_repository

    async def list_for_student(self, student_roster_pk: int) -> list[CertificateTypeDTO]:
        """
        Возвращает доступные виды справок для обучающегося.

        :param student_roster_pk: Запись контингента из JWT.
        """
        roster = await self._student_roster_repository.get_by_id(
            self._session,
            student_roster_pk,
            raise_if_not_found=True,
        )
        types = await self._certificate_type_repository.list_active_ordered(self._session)
        result: list[CertificateTypeDTO] = []
        for cert_type in types:
            if cert_type.required_study_form and cert_type.required_study_form != roster.study_form:
                continue
            result.append(self._to_dto(cert_type))
        return result

    @staticmethod
    def _to_dto(cert_type: CertificateType) -> CertificateTypeDTO:
        """Преобразует ORM-модель в DTO каталога."""
        return CertificateTypeDTO(
            primary_key=cert_type.primary_key,
            code=cert_type.code,
            short_title=cert_type.short_title,
            full_title=cert_type.full_title,
            description=cert_type.description,
            requires_variant=cert_type.requires_variant,
            required_study_form=cert_type.required_study_form,
            variants=[
                CertificateTypeVariantDTO(
                    variant_code=variant.variant_code,
                    title=variant.title,
                    description=variant.description,
                )
                for variant in cert_type.variants
            ],
        )
