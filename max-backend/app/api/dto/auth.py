from pydantic import BaseModel, ConfigDict, Field


class MaxInitAuthRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    init_data: str = Field(min_length=1)


class MaxPasswordAuthRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    init_data: str = Field(min_length=1)
    password: str = Field(min_length=1, max_length=256)


class AuthTokenDTO(BaseModel):
    """Legacy Bearer-ответ; при cookie-режиме access_token в теле не отдаётся."""

    model_config = ConfigDict(extra="forbid")

    access_token: str = ""
    token_type: str = "bearer"


class AuthSessionDTO(BaseModel):
    """Текущая сессия (JWT в HttpOnly cookie)."""

    model_config = ConfigDict(extra="forbid")

    authenticated: bool = True
    user_primary_key: int
    max_user_id: int
    is_admin: bool = False


class MaxInitAuthResponseDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password_required: bool
    authenticated: bool = False
