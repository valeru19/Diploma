from app.models.delivery_queue import DeliveryQueue
from app.repositories.base_repository import BaseRepository


class DeliveryQueueRepository(BaseRepository[DeliveryQueue]):
    """Репозиторий очереди доставки на базе общего BaseRepository."""

    def __init__(self) -> None:
        super().__init__(DeliveryQueue)
