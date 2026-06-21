from pydantic import BaseModel, ConfigDict, Field


class MaxInitAuthRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    init_data: str = Field(min_length=1)


class MaxPasswordAuthRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    init_data: str = Field(min_length=1)
    password: str = Field(min_length=1, max_length=256)


class AuthTokenDTO(BaseModel):
    """Bearer JWT для Swagger Authorize и API-клиентов (POST /auth/max/token)."""

    model_config = ConfigDict(extra="forbid")

    access_token: str = Field(min_length=1)
    token_type: str = "bearer"


class AuthSessionDTO(BaseModel):
    """Текущая сессия (JWT в HttpOnly cookie)."""

    model_config = ConfigDict(extra="forbid")

    authenticated: bool = True
    user_primary_key: int
    max_user_id: int
    is_admin: bool = False
    role: str = "dean_operator"
    student_roster_pk: int | None = None
    full_name: str | None = None
    study_group: str | None = None


class MaxInitAuthResponseDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password_required: bool
    authenticated: bool = False
    # Fallback для desktop MAX / браузера, когда HttpOnly cookie в iframe не сохраняется.
    access_token: str | None = None
