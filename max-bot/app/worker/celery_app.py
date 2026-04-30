from celery import Celery
from celery.schedules import schedule

from app.core.config import get_settings

settings = get_settings()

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
    beat_schedule={
        "dispatch-due-delivery-queue-items": {
            "task": "app.worker.tasks.dispatch_due_delivery_queue_items",
            "schedule": schedule(settings.celery_queue_poll_interval_sec),
        }
    },
)

celery_app.autodiscover_tasks(["app.worker"])
