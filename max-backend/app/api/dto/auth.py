from pydantic import BaseModel, ConfigDict, Field


class MaxInitAuthRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    init_data: str = Field(min_length=1)


class MaxPasswordAuthRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    init_data: str = Field(min_length=1)
    password: str = Field(min_length=1, max_length=256)


class AuthTokenDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    access_token: str
    token_type: str = "bearer"


class MaxInitAuthResponseDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password_required: bool
    token: AuthTokenDTO | None = None
