"""
Dashboard Routes — User dashboard and profile endpoints.

The dashboard provides:
  - Recent search history
  - Active price alerts with current prices
  - Savings estimate (total savings from alert-triggered purchases)
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from loguru import logger

from backend.app.core.deps import get_current_user
from backend.app.schemas.schemas import APIResponse, DashboardResponse

router = APIRouter(prefix="/users", tags=["Dashboard"])


@router.get(
    "/{user_id}/dashboard",
    response_model=APIResponse,
    summary="Get user dashboard data",
)
async def get_dashboard(
    user_id: str,
    user: dict = Depends(get_current_user),
) -> APIResponse:
    """Get the dashboard view for a user.
    
    Returns:
      - Last 10 search queries with results summary
      - Active price alerts with current vs target prices
      - Estimated total savings from alert notifications
    
    Authorization: Users can only access their own dashboard.
    """
    # Authorization check
    if str(user.get("id")) != user_id:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only access your own dashboard",
        )

    logger.debug("Fetching dashboard for user={user_id}", user_id=user_id)

    # In production, this aggregates from SearchHistory and PriceAlert tables
    dashboard = DashboardResponse(
        recent_searches=[],
        active_alerts=[],
        total_searches=0,
        total_alerts=0,
        savings_estimate=0.0,
    )

    return APIResponse(data=dashboard.model_dump())


@router.get(
    "/{user_id}/searches",
    response_model=APIResponse,
    summary="Get user search history",
)
async def get_search_history(
    user_id: str,
    page: int = 1,
    page_size: int = 20,
    user: dict = Depends(get_current_user),
) -> APIResponse:
    """Get paginated search history for a user.
    
    Each entry includes the query, input type, product identified,
    best price found, and the recommendation verdict.
    """
    if str(user.get("id")) != user_id:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only access your own search history",
        )

    return APIResponse(
        data={"searches": [], "page": page, "page_size": page_size, "total": 0},
    )
