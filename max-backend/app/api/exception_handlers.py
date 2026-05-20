"""
Глобальные обработчики доменных исключений → HTTP-ответы.

Роутеры не перехватывают try/except: сервис бросает исключение, FastAPI вызывает handler.
"""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.api.services.auth_service import (
    InvalidDeanPasswordException,
    InvalidInitDataException,
    PasswordAttemptBlockedException,
    UserNotActiveException,
)
from app.api.services.media_service import MediaUploadValidationError
from app.api.services.message_service import (
    InvalidAuthorException,
    InvalidMediaAssetException,
    MessageDeleteForbiddenException,
)
from app.core.exceptions import NotFoundException, SessionProbeDisabledException, ValidationException


def register_exception_handlers(app: FastAPI) -> None:
    """Регистрирует все exception handlers на приложении."""

    @app.exception_handler(NotFoundException)
    async def not_found_handler(_request: Request, exc: NotFoundException) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.detail},
        )

    @app.exception_handler(ValidationException)
    async def validation_handler(_request: Request, exc: ValidationException) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": exc.detail},
        )

    @app.exception_handler(InvalidInitDataException)
    async def invalid_init_data_handler(
        _request: Request, _exc: InvalidInitDataException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Invalid MAX initData"},
        )

    @app.exception_handler(InvalidDeanPasswordException)
    async def invalid_dean_password_handler(
        _request: Request, _exc: InvalidDeanPasswordException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Invalid access password"},
        )

    @app.exception_handler(PasswordAttemptBlockedException)
    async def password_attempt_blocked_handler(
        _request: Request, exc: PasswordAttemptBlockedException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": "Too many password attempts"},
            headers={"Retry-After": str(exc.retry_after_seconds)},
        )

    @app.exception_handler(UserNotActiveException)
    async def user_not_active_handler(_request: Request, _exc: UserNotActiveException) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": "Password verification required"},
        )

    @app.exception_handler(InvalidAuthorException)
    async def invalid_author_handler(_request: Request, _exc: InvalidAuthorException) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": "author_primary_key does not exist"},
        )

    @app.exception_handler(InvalidMediaAssetException)
    async def invalid_media_asset_handler(
        _request: Request, _exc: InvalidMediaAssetException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": "media_asset_id does not exist"},
        )

    @app.exception_handler(MessageDeleteForbiddenException)
    async def message_delete_forbidden_handler(
        _request: Request, _exc: MessageDeleteForbiddenException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": "Удалять сообщение может только его автор или администратор"},
        )

    @app.exception_handler(MediaUploadValidationError)
    async def media_upload_validation_handler(
        _request: Request, exc: MediaUploadValidationError
    ) -> JSONResponse:
        detail = str(exc)
        status_code = (
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
            if "exceeds" in detail.lower()
            else status.HTTP_400_BAD_REQUEST
        )
        return JSONResponse(status_code=status_code, content={"detail": detail})

    @app.exception_handler(SessionProbeDisabledException)
    async def session_probe_disabled_handler(
        _request: Request, _exc: SessionProbeDisabledException
    ) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": "Not found"})

    @app.exception_handler(ValueError)
    async def value_error_handler(_request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": str(exc)},
        )
