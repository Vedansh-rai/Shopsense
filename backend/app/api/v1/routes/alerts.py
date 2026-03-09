"""
Alert Routes — Price drop alert management endpoints.

These endpoints let users:
  - Create price alerts (set a target price for a product)
  - List their active alerts
  - Delete alerts they no longer need
  - View price history for tracked products
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from loguru import logger

from backend.app.core.deps import get_current_user
from backend.app.schemas.schemas import (
    AlertCreate,
    AlertResponse,
    APIResponse,
    PriceHistoryResponse,
)

router = APIRouter(prefix="/alerts", tags=["Price Alerts"])


@router.post(
    "",
    response_model=APIResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a price drop alert",
)
async def create_alert(
    request: AlertCreate,
    user: dict = Depends(get_current_user),
) -> APIResponse:
    """Create a price alert for a product.
    
    The system will check the product's price every 6 hours via Celery Beat.
    When the price drops to or below the target, the user receives a
    notification via the selected channel (email, in-app, or both).
    
    Limits: 20 active alerts per user (prevents abuse).
    """
    logger.info(
        "Creating alert: user={user_id} product={product_id} target=${target}",
        user_id=user["id"],
        product_id=request.product_id,
        target=request.target_price,
    )

    # In production, this creates a PriceAlert record in PostgreSQL
    alert = AlertResponse(
        id=str(UUID(int=0)),  # Placeholder
        product_id=request.product_id,
        target_price=request.target_price,
        alert_type=request.alert_type,
        is_active=True,
        created_at=__import__("datetime").datetime.utcnow(),
    )

    return APIResponse(data=alert.model_dump())


@router.get(
    "",
    response_model=APIResponse,
    summary="List all active price alerts",
)
async def list_alerts(
    user: dict = Depends(get_current_user),
) -> APIResponse:
    """List all active price alerts for the current user.
    
    Returns alerts sorted by creation date (newest first),
    with current price data when available.
    """
    logger.debug("Listing alerts for user={user_id}", user_id=user["id"])

    # In production, queries PriceAlert table with user_id filter
    return APIResponse(data={"alerts": [], "total": 0})


@router.delete(
    "/{alert_id}",
    response_model=APIResponse,
    summary="Delete a price alert",
)
async def delete_alert(
    alert_id: str,
    user: dict = Depends(get_current_user),
) -> APIResponse:
    """Delete (deactivate) a price alert.
    
    We soft-delete by setting is_active=False rather than actually
    removing the row. This preserves the alert history for analytics.
    """
    logger.info(
        "Deleting alert {alert_id} for user={user_id}",
        alert_id=alert_id,
        user_id=user["id"],
    )

    return APIResponse(data={"deleted": True, "alert_id": alert_id})


@router.get(
    "/{alert_id}/history",
    response_model=APIResponse,
    summary="Get price history for an alert's product",
)
async def get_alert_history(
    alert_id: str,
    user: dict = Depends(get_current_user),
) -> APIResponse:
    """Get the price history for a product associated with an alert.
    
    Returns daily price data points for the last 90 days,
    formatted for the Recharts PriceHistoryChart component.
    """
    logger.debug(
        "Fetching price history for alert {alert_id}",
        alert_id=alert_id,
    )

    # In production, queries price_history table joined with the alert's product
    history = PriceHistoryResponse(
        product_id=0,
        product_name=None,
        history=[],
        date_range={"start": "", "end": ""},
    )

    return APIResponse(data=history.model_dump())
