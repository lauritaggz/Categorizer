from uuid import UUID

from services.worker.app.celery_app import celery_app


@celery_app.task(name="health.ping")
def health_ping() -> dict[str, str]:
    """Tarea técnica de infraestructura (Sprint 0). No modifica datos."""
    return {"status": "pong"}


@celery_app.task(name="cashando.process_statement")
def process_statement(statement_id: str) -> dict[str, str]:
    UUID(statement_id)
    return {"statement_id": statement_id, "status": "stub"}


@celery_app.task(name="cashando.consolidate_period")
def consolidate_period(period_id: str) -> dict[str, str]:
    UUID(period_id)
    return {"period_id": period_id, "status": "stub"}


@celery_app.task(name="cashando.send_notification")
def send_notification(notification_id: str) -> dict[str, str]:
    UUID(notification_id)
    return {"notification_id": notification_id, "status": "stub"}


@celery_app.task(name="cashando.process_charge")
def process_charge(period_charge_id: str) -> dict[str, str]:
    UUID(period_charge_id)
    return {"period_charge_id": period_charge_id, "status": "stub"}


@celery_app.task(name="cashando.process_retention")
def process_retention(job_id: str) -> dict[str, str]:
    UUID(job_id)
    return {"job_id": job_id, "status": "stub"}


@celery_app.task(name="cashando.dispatch_outbox")
def dispatch_outbox() -> dict[str, int]:
    return {"published": 0}


@celery_app.task(name="cashando.detect_stuck_tasks")
def detect_stuck_tasks() -> dict[str, int]:
    return {"detected": 0}
