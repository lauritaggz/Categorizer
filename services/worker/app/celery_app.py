from celery import Celery

from cashando.config import get_settings

settings = get_settings()
celery_app = Celery(
    "cashando",
    broker=settings.redis_url,
    backend=settings.celery_result_backend,
    include=["services.worker.app.tasks"],
)
celery_app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    timezone="America/Santiago",
    enable_utc=True,
    task_routes={
        "cashando.process_statement": {"queue": "statements"},
        "cashando.consolidate_period": {"queue": "reports"},
        "cashando.send_notification": {"queue": "notifications"},
        "cashando.process_charge": {"queue": "billing"},
        "cashando.process_retention": {"queue": "maintenance"},
        # Beat y ping de infraestructura deben caer en colas que el worker escucha.
        "cashando.dispatch_outbox": {"queue": "maintenance"},
        "cashando.detect_stuck_tasks": {"queue": "maintenance"},
        "health.ping": {"queue": "maintenance"},
    },
    beat_schedule={
        "dispatch-outbox": {
            "task": "cashando.dispatch_outbox",
            "schedule": float(settings.outbox_dispatch_interval_seconds),
        },
        "detect-stuck-tasks-every-five-minutes": {
            "task": "cashando.detect_stuck_tasks",
            "schedule": 300.0,
        },
    },
)
