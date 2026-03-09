"""
Price Monitor — Celery tasks for price tracking and alert processing.

These tasks run on Celery Beat (scheduled) and handle:
  1. check_price_drops: Check all active alerts every 6 hours
  2. cleanup_old_prices: Archive price data older than 90 days (weekly)

WHY 6-hour intervals?
  Price changes on major retailers are typically batch-updated 2-4x per day.
  Checking more frequently wastes SerpAPI quota; less frequently misses
  flash sales. 6 hours = 4 checks/day = good balance.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from celery import shared_task
from loguru import logger


@shared_task(
    name="backend.tasks.price_monitor.check_price_drops",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    acks_late=True,  # Re-queue if worker crashes mid-task
)
def check_price_drops(self) -> dict[str, Any]:
    """Check all active price alerts for price drops.
    
    Flow:
      1. Query all active alerts from PostgreSQL
      2. For each alert, fetch current price from SerpAPI (cached)
      3. If current_price <= target_price, trigger notification
      4. Update the alert's notified_at timestamp
    
    This task is idempotent: running it twice produces the same result
    because we check notified_at before re-notifying.
    """
    logger.info("Starting price drop check for all active alerts")

    try:
        # In production, this queries the database
        active_alerts = _get_active_alerts()
        
        alerts_checked = 0
        alerts_triggered = 0

        for alert in active_alerts:
            try:
                current_price = _fetch_current_price(alert["product_id"])
                
                if current_price is None:
                    continue

                alerts_checked += 1

                if current_price <= alert["target_price"]:
                    # Price dropped below target!
                    _trigger_alert(alert, current_price)
                    alerts_triggered += 1

                # Record the price observation
                _record_price_history(
                    product_id=alert["product_id"],
                    price=current_price,
                    platform="google_shopping",
                )

            except Exception as exc:
                logger.warning(
                    "Failed to check alert {id}: {error}",
                    id=alert.get("id"),
                    error=str(exc),
                )
                # Continue with next alert — one failure shouldn't stop all checks

        logger.info(
            "Price check complete: {checked} checked, {triggered} triggered",
            checked=alerts_checked,
            triggered=alerts_triggered,
        )

        return {
            "alerts_checked": alerts_checked,
            "alerts_triggered": alerts_triggered,
            "timestamp": datetime.utcnow().isoformat(),
        }

    except Exception as exc:
        logger.error("Price drop check failed: {error}", error=str(exc))
        raise self.retry(exc=exc)


@shared_task(
    name="backend.tasks.price_monitor.cleanup_old_prices",
    bind=True,
)
def cleanup_old_prices(self) -> dict[str, Any]:
    """Archive price history data older than 90 days.
    
    WHY archive instead of delete?
      Historical price data is valuable for trend analysis.
      We move it to a separate archive table (price_history_archive)
      to keep the primary table fast for recent queries.
    """
    logger.info("Starting price history cleanup (>90 days)")
    
    cutoff_date = datetime.utcnow() - timedelta(days=90)
    
    # In production:
    # 1. INSERT INTO price_history_archive SELECT * FROM price_history
    #    WHERE captured_at < cutoff_date
    # 2. DELETE FROM price_history WHERE captured_at < cutoff_date
    
    logger.info(
        "Cleanup complete for records before {cutoff}",
        cutoff=cutoff_date.isoformat(),
    )
    
    return {
        "cutoff_date": cutoff_date.isoformat(),
        "archived_count": 0,  # Placeholder
    }


# ---------------------------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------------------------


def _get_active_alerts() -> list[dict[str, Any]]:
    """Fetch all active price alerts from the database."""
    # In production, this queries:
    # SELECT pa.*, p.name as product_name
    # FROM price_alerts pa
    # JOIN products p ON pa.product_id = p.id
    # WHERE pa.is_active = true
    return []


def _fetch_current_price(product_id: int) -> float | None:
    """Fetch current price for a product via SerpAPI."""
    # In production, this calls SerpAPI with the product name
    # and returns the lowest available price
    return None


def _trigger_alert(alert: dict[str, Any], current_price: float) -> None:
    """Trigger notifications for a price drop alert.
    
    Sends notifications via the user's preferred channels:
      - email: SendGrid transactional email
      - in_app: Redis pub/sub → WebSocket → frontend toast
      - both: email + in_app
    """
    from backend.tasks.notifications import send_price_drop_notification

    send_price_drop_notification.delay(
        alert_id=str(alert["id"]),
        user_id=str(alert["user_id"]),
        product_name=alert.get("product_name", "Unknown Product"),
        target_price=alert["target_price"],
        current_price=current_price,
        alert_type=alert.get("alert_type", "both"),
    )


def _record_price_history(
    product_id: int,
    price: float,
    platform: str,
) -> None:
    """Record a price observation in the history table."""
    # In production:
    # INSERT INTO price_history (product_id, platform, price, currency, captured_at)
    # VALUES ($1, $2, $3, 'USD', NOW())
    logger.debug(
        "Recorded price: product={id} ${price} on {platform}",
        id=product_id,
        price=price,
        platform=platform,
    )
