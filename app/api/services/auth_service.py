from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.auth import AuthTokenDTO, MaxInitAuthResponseDTO
from app.core.config import Settings
from app.core.security import (
    MaxInitDataValidationError,
    issue_access_token,
    validate_max_init_data,
    verify_dean_password,
)
from app.models.user import User
from app.repositories.user_repository import UserRepository


class InvalidInitDataException(Exception):
    """initData не прошла валидацию MAX."""


class InvalidDeanPasswordException(Exception):
    """Введен неверный пароль деканата."""


class AuthService:
    def __init__(
        self,
        session: AsyncSession,
        user_repository: UserRepository,
        settings: Settings,
    ) -> None:
        self._session = session
        self._user_repository = user_repository
        self._settings = settings

    async def authenticate_init_data(self, init_data: str) -> MaxInitAuthResponseDTO:
        user = await self._upsert_user_from_init_data(init_data)
        if not user.password_verified:
            return MaxInitAuthResponseDTO(password_required=True, token=None)

        user = await self._user_repository.update(
            self._session,
            user.primary_key,
            last_login_at=datetime.now(UTC),
        )
        return MaxInitAuthResponseDTO(
            password_required=False,
            token=self._build_token(user),
        )

    async def authenticate_with_password(self, init_data: str, password: str) -> AuthTokenDTO:
        user = await self._upsert_user_from_init_data(init_data)
        if not verify_dean_password(password, self._settings):
            raise InvalidDeanPasswordException()

        now = datetime.now(UTC)
        user = await self._user_repository.update(
            self._session,
            user.primary_key,
            password_verified=True,
            password_verified_at=user.password_verified_at or now,
            last_login_at=now,
        )
        return self._build_token(user)

    async def _upsert_user_from_init_data(self, init_data: str) -> User:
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

        return await self._user_repository.update(
            self._session,
            user.primary_key,
            username=username,
            display_name=display_name,
        )

    def _build_token(self, user: User) -> AuthTokenDTO:
        access_token = issue_access_token(
            user_primary_key=user.primary_key,
            max_user_id=user.max_user_id,
            settings=self._settings,
        )
        return AuthTokenDTO(access_token=access_token)
