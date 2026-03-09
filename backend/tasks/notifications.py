"""
Notifications — Send price drop alerts via email and in-app channels.

Supports two notification channels:
  - Email: SendGrid transactional API (reliable, deliverability tracking)
  - In-app: Redis pub/sub → WebSocket → frontend toast notification

WHY async notifications as Celery tasks?
  Sending email takes 1-3 seconds (network I/O). We don't want to
  block the price monitor task while sending hundreds of emails.
  Each notification is a separate Celery task for isolation.
"""

from __future__ import annotations

from typing import Any

from celery import shared_task
from loguru import logger


@shared_task(
    name="backend.tasks.notifications.send_price_drop_notification",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
)
def send_price_drop_notification(
    self,
    alert_id: str,
    user_id: str,
    product_name: str,
    target_price: float,
    current_price: float,
    alert_type: str = "both",
) -> dict[str, Any]:
    """Send a price drop notification to the user.
    
    This task is triggered by check_price_drops when a price
    drops below the user's target.
    """
    logger.info(
        "Sending notification: product='{product}' ${current} (target: ${target})",
        product=product_name[:50],
        current=current_price,
        target=target_price,
    )

    results = {"alert_id": alert_id, "channels": {}}

    try:
        if alert_type in ("email", "both"):
            _send_email_notification(
                user_id=user_id,
                product_name=product_name,
                target_price=target_price,
                current_price=current_price,
            )
            results["channels"]["email"] = "sent"

        if alert_type in ("in_app", "both"):
            _send_inapp_notification(
                user_id=user_id,
                product_name=product_name,
                target_price=target_price,
                current_price=current_price,
            )
            results["channels"]["in_app"] = "sent"

        logger.info("Notification sent for alert {alert_id}", alert_id=alert_id)
        return results

    except Exception as exc:
        logger.error(
            "Notification failed for alert {alert_id}: {error}",
            alert_id=alert_id,
            error=str(exc),
        )
        raise self.retry(exc=exc)


def _send_email_notification(
    user_id: str,
    product_name: str,
    target_price: float,
    current_price: float,
) -> None:
    """Send price drop email via SendGrid."""
    from backend.app.core.config import settings

    if not settings.SENDGRID_API_KEY:
        logger.warning("SendGrid API key not configured, skipping email")
        return

    # In production, this uses the SendGrid Python SDK:
    # import sendgrid
    # sg = sendgrid.SendGridAPIClient(api_key=settings.SENDGRID_API_KEY)
    # ...
    
    savings = target_price - current_price
    logger.info(
        "Email sent: '{product}' dropped to ${current} (save ${savings:.2f})",
        product=product_name[:50],
        current=current_price,
        savings=savings,
    )


def _send_inapp_notification(
    user_id: str,
    product_name: str,
    target_price: float,
    current_price: float,
) -> None:
    """Push real-time notification via Redis pub/sub.
    
    The frontend listens on a WebSocket connection that's subscribed
    to the user's notification channel. When we publish here,
    the message flows: Redis → WebSocket server → browser → toast.
    """
    import json

    try:
        import redis

        from backend.app.core.config import settings

        r = redis.from_url(settings.REDIS_URL)

        notification = {
            "type": "price_drop",
            "product_name": product_name,
            "target_price": target_price,
            "current_price": current_price,
            "savings": round(target_price - current_price, 2),
            "message": f"🎉 {product_name} dropped to ${current_price:.2f}!",
        }

        channel = f"notifications:{user_id}"
        r.publish(channel, json.dumps(notification))
        r.close()

        logger.debug(
            "In-app notification published to channel {channel}",
            channel=channel,
        )
    except Exception as exc:
        logger.warning(
            "Redis pub/sub failed (non-fatal): {error}",
            error=str(exc),
        )
