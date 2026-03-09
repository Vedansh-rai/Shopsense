"""
Pydantic Schemas — Request and response models for the API.

These schemas define the contract between frontend and backend.
They are separate from SQLAlchemy models because:
  1. API shape ≠ DB shape (we hide internal fields, flatten nested objects)
  2. Request validation needs different rules than DB constraints
  3. Response models can include computed fields not in the DB

Naming convention:
  - *Create: request body for creating a resource
  - *Update: request body for updating a resource (all fields optional)
  - *Response: API response body
  - *InDB: internal model with DB fields (never exposed to API)
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Common
# ---------------------------------------------------------------------------


class APIResponse(BaseModel):
    """Standard API response envelope.
    
    Every endpoint wraps its data in this envelope for consistency.
    The frontend can always expect: success, request_id, data, errors.
    """
    success: bool = True
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    data: Any = None
    errors: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class PaginationParams(BaseModel):
    """Pagination parameters for list endpoints."""
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


# ---------------------------------------------------------------------------
# Analyze (Search / Pipeline)
# ---------------------------------------------------------------------------


class AnalyzeTextRequest(BaseModel):
    """Request body for text-based product analysis."""
    query: str = Field(
        ...,
        min_length=2,
        max_length=500,
        description="Product name, description, or search query",
    )

    @field_validator("query")
    @classmethod
    def clean_query(cls, v: str) -> str:
        return v.strip()


class AnalyzeURLRequest(BaseModel):
    """Request body for URL-based product analysis."""
    url: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Product page URL from any e-commerce site",
    )

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v.strip()


class AnalyzeImageRequest(BaseModel):
    """Metadata for image upload (image file sent as multipart form data)."""
    # The actual image is sent as UploadFile, not in the JSON body
    pass


class JobStatusResponse(BaseModel):
    """Response for async job status polling."""
    job_id: str
    status: str = Field(
        description="pending | processing | completed | failed"
    )
    progress: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Progress percentage (0.0 to 1.0)",
    )
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: datetime | None = None
    completed_at: datetime | None = None


class ProductInfo(BaseModel):
    """Product identification data in the analysis response."""
    name: str | None = None
    category: str | None = None
    brand: str | None = None


class PriceData(BaseModel):
    """Price analysis data in the analysis response."""
    normalized: list[dict[str, Any]] = Field(default_factory=list)
    best_price: dict[str, Any] | None = None
    stats: dict[str, Any] | None = None
    trend: dict[str, Any] | None = None


class ReviewData(BaseModel):
    """Review analysis data in the analysis response."""
    summary: dict[str, Any] | None = None
    count: int = 0


class RecommendationData(BaseModel):
    """Recommendation data in the analysis response."""
    verdict: str | None = None
    score: float = 0.0
    bullets: list[str] = Field(default_factory=list)
    confidence: float = 0.0


class AnalyzeResponse(BaseModel):
    """Complete analysis response returned to the frontend.
    
    This is the primary data contract — the frontend builds all
    its components from this single response object.
    """
    product: ProductInfo = Field(default_factory=ProductInfo)
    prices: PriceData = Field(default_factory=PriceData)
    reviews: ReviewData = Field(default_factory=ReviewData)
    recommendation: RecommendationData | None = None
    similar_products: list[dict[str, Any]] = Field(default_factory=list)
    search_queries_used: list[str] = Field(default_factory=list)
    errors: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------


class AlertCreate(BaseModel):
    """Request body for creating a price alert."""
    product_id: int
    target_price: float = Field(
        ...,
        gt=0,
        description="Target price in USD — alert fires when price drops to or below this",
    )
    alert_type: str = Field(
        default="both",
        description="Notification channel: email, in_app, or both",
    )

    @field_validator("alert_type")
    @classmethod
    def validate_alert_type(cls, v: str) -> str:
        allowed = {"email", "in_app", "both"}
        if v not in allowed:
            raise ValueError(f"alert_type must be one of: {allowed}")
        return v


class AlertResponse(BaseModel):
    """Response body for a price alert."""
    id: str
    product_id: int
    product_name: str | None = None
    target_price: float
    current_price: float | None = None
    alert_type: str
    is_active: bool
    notified_at: datetime | None = None
    created_at: datetime


class PriceHistoryPoint(BaseModel):
    """Single data point in a price history chart."""
    date: str
    price: float
    platform: str
    is_available: bool = True


class PriceHistoryResponse(BaseModel):
    """Price history for a product (used by Recharts on the frontend)."""
    product_id: int
    product_name: str | None = None
    history: list[PriceHistoryPoint] = Field(default_factory=list)
    date_range: dict[str, str] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


class DashboardResponse(BaseModel):
    """User dashboard data — recent searches + active alerts."""
    recent_searches: list[dict[str, Any]] = Field(default_factory=list)
    active_alerts: list[AlertResponse] = Field(default_factory=list)
    total_searches: int = 0
    total_alerts: int = 0
    savings_estimate: float = 0.0


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


class UserCreate(BaseModel):
    """Request body for user registration."""
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=100)
    full_name: str | None = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        if "@" not in v:
            raise ValueError("Invalid email address")
        return v.lower().strip()


class UserLogin(BaseModel):
    """Request body for user login."""
    email: str
    password: str


class TokenResponse(BaseModel):
    """JWT token response after login/register."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Access token expiry in seconds")


class UserResponse(BaseModel):
    """Public user profile response."""
    id: str
    email: str
    full_name: str | None = None
    created_at: datetime


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


class HealthResponse(BaseModel):
    """System health check response."""
    status: str = "healthy"
    version: str
    uptime_seconds: float
    services: dict[str, str] = Field(
        default_factory=dict,
        description="Service health: database, redis, celery, etc.",
    )
