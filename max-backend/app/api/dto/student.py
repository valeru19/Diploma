from pydantic import BaseModel, ConfigDict


class StudentInfoBlockDTO(BaseModel):
    """Блок справочной информации для обучающегося."""

    model_config = ConfigDict(from_attributes=True)

    block_key: str
    title: str
    content_html: str
    sort_order: int


class StudentProfileDTO(BaseModel):
    """Профиль обучающегося в контуре студента."""

    model_config = ConfigDict(extra="forbid")

    full_name: str
    study_group: str
    student_roster_pk: int
    gender: str
    study_form: str
