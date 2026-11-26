"""Celery application. Run with: celery -A app.worker.celery_app worker -l info"""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab
from celery.signals import setup_logging

from app.config import get_settings
from app.logging_setup import configure_logging

_settings = get_settings()

celery_app = Celery(
    "jobagent", broker=_settings.redis_url, include=["app.worker.tasks", "app.apply.tasks"]
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_ignore_result=True,
    timezone="UTC",
    beat_schedule={
        "ingest-hourly": {"task": "ingest.run_all", "schedule": crontab(minute=7)},
    },
)


@setup_logging.connect
def _setup_logging(**_: object) -> None:
    configure_logging(_settings.log_level)
