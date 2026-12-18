"""Celery configuration for background tasks."""
from __future__ import annotations

from celery import Celery
from core.config import settings

# Create Celery app
celery_app = Celery(
    "lighter_saas",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "services.scanner",
        "services.backtest",
    ],
)

# Celery configuration
celery_app.conf.update(
    # Task serialization
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    
    # Timezone
    timezone="UTC",
    enable_utc=True,
    
    # Task tracking
    task_track_started=True,
    task_time_limit=3600,  # 1 hour max
    task_soft_time_limit=3300,
    
    # Worker configuration
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    
    # Result backend
    result_expires=3600,
    result_extended=True,
    
    # Beat schedule (periodic tasks)
    beat_schedule={
        "scan-markets": {
            "task": "services.scanner.scan_all_bots",
            "schedule": settings.SCAN_INTERVAL_MINUTES * 60.0,
        },
        "cleanup-old-data": {
            "task": "services.scanner.cleanup_old_data",
            "schedule": 86400.0,  # Daily
        },
    },
    
    # Task routing
    task_routes={
        "services.scanner.*": {"queue": "scanner"},
        "services.backtest.*": {"queue": "backtest"},
    },
    
    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,
)

# Auto-discover tasks
celery_app.autodiscover_tasks()


@celery_app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task for testing."""
    print(f"Request: {self.request!r}")