from celery import Celery
from celery.schedules import schedule

from app.core.config import get_settings

settings = get_settings()

# celery_app: точка входа worker/beat, broker и backend берутся из Redis.
celery_app = Celery(
    "max_bot_worker",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        # Каждые N секунд запускает диспетчер pending-задач из БД.
        "dispatch-due-delivery-queue-items": {
            "task": "app.worker.tasks.dispatch_due_delivery_queue_items",
            "schedule": schedule(settings.celery_queue_poll_interval_sec),
        },
        # Подтягивает в каталог беседы, в которые добавлен бот (авто-загрузка без ручной кнопки).
        "sync-bot-chats-into-catalog": {
            "task": "app.worker.tasks.sync_bot_chats_into_catalog",
            "schedule": schedule(settings.chat_catalog_sync_interval_sec),
        },
    },
)

# Подхватывает функции с декоратором @celery_app.task в app.worker.*.
celery_app.autodiscover_tasks(["app.worker"])
