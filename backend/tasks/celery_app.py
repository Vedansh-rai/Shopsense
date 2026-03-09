"""
Celery Application — Background task processing for ShopSense.

Celery handles two categories of tasks:
  1. Periodic (Celery Beat): price monitoring every 6 hours
  2. On-demand: sending alert emails when price drops are detected

WHY Celery over native asyncio?
  - Process isolation: a crashing task doesn't take down the API
  - Persistence: tasks survive API restarts (stored in Redis broker)
  - Scheduling: Celery Beat provides cron-like scheduling built-in
  - Concurrency: prefork pool for CPU-bound tasks, eventlet for I/O
"""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from backend.app.core.config import settings

# Create the Celery app
celery_app = Celery(
    "shopsense",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

# Configuration
celery_app.conf.update(
    # Serialization: JSON is human-readable and debuggable
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    # Timezone
    timezone="UTC",
    enable_utc=True,
    # Task execution limits
    task_soft_time_limit=300,   # 5 min soft limit (raises SoftTimeLimitExceeded)
    task_time_limit=600,        # 10 min hard limit (kills the worker)
    # Retry policy for broker connection failures
    broker_connection_retry_on_startup=True,
    # Result expiry: keep results for 24 hours
    result_expires=86400,
    # Worker settings
    worker_prefetch_multiplier=1,  # Fair scheduling: grab one task at a time
    worker_max_tasks_per_child=100,  # Restart worker after 100 tasks (prevents memory leaks)
)

# Autodiscover tasks from the tasks package
celery_app.autodiscover_tasks(["backend.tasks"])


# ---------------------------------------------------------------------------
# Celery Beat Schedule — Periodic Tasks
# ---------------------------------------------------------------------------

celery_app.conf.beat_schedule = {
    # Check all active price alerts every 6 hours
    "check-price-drops-every-6h": {
        "task": "backend.tasks.price_monitor.check_price_drops",
        "schedule": crontab(minute=0, hour="*/6"),
        "options": {"queue": "monitoring"},
    },
    # Clean up old price history data weekly (Sunday 3 AM UTC)
    "cleanup-old-prices-weekly": {
        "task": "backend.tasks.price_monitor.cleanup_old_prices",
        "schedule": crontab(minute=0, hour=3, day_of_week=0),
        "options": {"queue": "maintenance"},
    },
}
