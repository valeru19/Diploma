from pydantic import BaseModel, ConfigDict


class BroadcastResultDTO(BaseModel):
    """
    DTO-нода результата стартовой отправки.

    DTO намеренно маленький: внешний слой должен знать только агрегированную
    статистику `sent/failed`, а не внутренние ORM-модели или payload MAX API.
    """

    model_config = ConfigDict(extra="forbid")

    sent: int
    failed: int
