"""
Сервис входа обучающегося по initData MAX и реквизитам зачётной книжки.

Используется в `student_auth_router` (POST /auth/max/student).
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.student_auth import StudentLoginResponseDTO
from app.core.config import Settings
from app.core.contingent_matching import normalize_full_name, normalize_student_id
from app.core.enums import UserRole
from app.core.exceptions import ContingentMismatchException
from app.core.jwt_token_service import IssuedAccessToken, JwtTokenService
from app.core.security import MaxInitDataValidationError, validate_max_init_data
from app.models.user import User
from app.repositories.student_roster_repository import StudentRosterRepository
from app.repositories.user_repository import UserRepository
from app.api.services.auth_service import InvalidInitDataException


class StudentAuthService:
    """
    Бизнес-логика аутентификации обучающегося.

    Сверяет ID и ФИО со справочником контингента, привязывает max_user_id
    и выпускает JWT с ролью student. Используется роутером student_auth_router.
    """

    def __init__(
        self,
        session: AsyncSession,
        user_repository: UserRepository,
        student_roster_repository: StudentRosterRepository,
        settings: Settings,
        jwt_token_service: JwtTokenService,
    ) -> None:
        self._session = session
        self._user_repository = user_repository
        self._student_roster_repository = student_roster_repository
        self._settings = settings
        self._jwt = jwt_token_service

    async def authenticate_student(
        self,
        init_data: str,
        external_student_id: str,
        full_name: str,
    ) -> tuple[StudentLoginResponseDTO, IssuedAccessToken]:
        """
        Выполняет вход обучающегося.

        :param init_data: Подписанные данные MAX Mini App.
        :param external_student_id: Номер зачётной книжки.
        :param full_name: ФИО как в зачётной книжке.
        """
        user = await self._upsert_user_from_init_data(init_data)
        roster = await self._student_roster_repository.find_by_normalized_credentials(
            self._session,
            external_student_id_normalized=normalize_student_id(external_student_id),
            full_name_normalized=normalize_full_name(full_name),
        )
        if roster is None:
            raise ContingentMismatchException()

        display_full_name = full_name.strip()
        if roster.full_name != display_full_name:
            updated_roster = await self._student_roster_repository.update(
                self._session,
                roster.primary_key,
                full_name=display_full_name,
            )
            if updated_roster is not None:
                roster = updated_roster

        await self._student_roster_repository.link_user(
            self._session,
            roster.primary_key,
            user.primary_key,
        )
        await self._user_repository.update(
            self._session,
            user.primary_key,
            last_login_at=datetime.now(UTC),
        )

        issued = self._jwt.issue_access_token(
            user_primary_key=user.primary_key,
            max_user_id=user.max_user_id,
            role=UserRole.STUDENT,
            student_roster_pk=roster.primary_key,
        )
        response = StudentLoginResponseDTO(
            full_name=roster.full_name,
            study_group=roster.study_group,
            student_roster_pk=roster.primary_key,
        )
        return response, issued

    async def _upsert_user_from_init_data(self, init_data: str) -> User:
        """Валидирует initData и создаёт или обновляет пользователя MAX."""
        try:
            parsed = validate_max_init_data(init_data, self._settings)
        except MaxInitDataValidationError as exc:
            raise InvalidInitDataException() from exc

        user_data = parsed["user"]
        max_user_id = int(user_data["id"])
        username = user_data.get("username")
        display_name = " ".join(
            part for part in [user_data.get("first_name"), user_data.get("last_name")] if part
        ) or None

        user = await self._user_repository.find_by_field(
            self._session,
            "max_user_id",
            max_user_id,
            raise_if_not_found=False,
        )
        if user is None:
            return await self._user_repository.create(
                self._session,
                max_user_id=max_user_id,
                username=username,
                display_name=display_name,
                password_verified=False,
            )

        updated_user = await self._user_repository.update(
            self._session,
            user.primary_key,
            username=username,
            display_name=display_name,
        )
        if updated_user is None:
            raise RuntimeError("User not found during profile sync")
        return updated_user
