from pydantic import BaseModel, ConfigDict, Field


class StudentLoginRequestDTO(BaseModel):
    """Тело запроса входа обучающегося."""

    model_config = ConfigDict(extra="forbid")

    init_data: str = Field(min_length=1)
    external_student_id: str = Field(min_length=1, max_length=64)
    full_name: str = Field(min_length=1, max_length=255)


class StudentLoginResponseDTO(BaseModel):
    """Ответ после успешной сверки с контингентом."""

    model_config = ConfigDict(extra="forbid")

    authenticated: bool = True
    access_token: str | None = None
    full_name: str
    study_group: str
    student_roster_pk: int
