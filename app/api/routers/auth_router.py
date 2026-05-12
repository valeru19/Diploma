from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, HTTPException, status

from app.api.dto.auth import (
    AuthTokenDTO,
    MaxInitAuthRequestDTO,
    MaxInitAuthResponseDTO,
    MaxPasswordAuthRequestDTO,
)
from app.api.services.auth_service import (
    AuthService,
    InvalidDeanPasswordException,
    InvalidInitDataException,
)

router = APIRouter(
    prefix="/auth/max",
    tags=["auth"],
    route_class=DishkaRoute,
)


@router.post("/init", response_model=MaxInitAuthResponseDTO)
async def auth_init_data(
    payload: MaxInitAuthRequestDTO,
    service: FromDishka[AuthService],
) -> MaxInitAuthResponseDTO:
    try:
        return await service.authenticate_init_data(payload.init_data)
    except InvalidInitDataException as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MAX initData") from exc


@router.post("/password", response_model=AuthTokenDTO)
async def auth_with_password(
    payload: MaxPasswordAuthRequestDTO,
    service: FromDishka[AuthService],
) -> AuthTokenDTO:
    try:
        return await service.authenticate_with_password(payload.init_data, payload.password)
    except InvalidInitDataException as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MAX initData") from exc
    except InvalidDeanPasswordException as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access password") from exc
