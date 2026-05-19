"""
Зависимость FastAPI: JWT из HttpOnly cookie (приоритет) или Bearer + denylist в Redis.
"""

from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings
from app.core.jwt_token_service import JwtTokenError, JwtTokenService
from app.core.token_revocation_store import TokenRevocationStore

optional_bearer_scheme = HTTPBearer(auto_error=False)


def _extract_raw_token(
    credentials: HTTPAuthorizationCredentials | None,
    cookie_token: str | None,
) -> str | None:
    """Cookie приоритетнее Bearer (mini app); Bearer — для отладки и интеграций."""
    if cookie_token:
        return cookie_token
    if credentials is not None and credentials.credentials:
        return credentials.credentials
    return None


@inject
async def require_access_token(
    request: Request,
    settings: FromDishka[Settings],
    jwt_service: FromDishka[JwtTokenService],
    revocation_store: FromDishka[TokenRevocationStore],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(optional_bearer_scheme)] = None,
) -> dict:
    cookie_token = request.cookies.get(settings.auth_cookie_name)
    raw_token = _extract_raw_token(credentials, cookie_token)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    try:
        payload = jwt_service.decode_access_token(raw_token)
    except JwtTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc

    jti = payload.get("jti")
    if not isinstance(jti, str):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    if await revocation_store.is_revoked(jti):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token revoked")

    return payload
