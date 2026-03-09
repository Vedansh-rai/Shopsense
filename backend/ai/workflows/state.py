"""
ShopSense Shared State — The single source of truth flowing through the agent graph.

WHY TypedDict over dataclass?
  LangGraph requires a TypedDict (or Pydantic BaseModel) for its StateGraph.
  TypedDict gives us static type checking without runtime overhead, and plays
  nicely with LangGraph's state merging semantics (Annotated reducers).

Every sub-schema is a Pydantic model so we get validation at agent boundaries,
but the top-level SharedState is a TypedDict because LangGraph needs to merge
partial state updates from each node — something Pydantic models don't support
natively.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Annotated, Any, Literal, TypedDict

from pydantic import BaseModel, Field, field_validator

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class InputType(str, Enum):
    """Supported input modalities for the analysis pipeline."""
    IMAGE = "image"
    TEXT = "text"
    URL = "url"


class Verdict(str, Enum):
    """Final recommendation verdict — intentionally limited to 3 values
    so the frontend can map each to a distinct color/icon without conditionals."""
    BUY = "BUY"
    CONSIDER = "CONSIDER"
    SKIP = "SKIP"


class AlertType(str, Enum):
    """How the user wants to be notified when a price drops."""
    EMAIL = "email"
    IN_APP = "in_app"
    BOTH = "both"


# ---------------------------------------------------------------------------
# Sub-Schemas (Pydantic v2)
# ---------------------------------------------------------------------------


class ProductResult(BaseModel):
    """A single product listing returned by the search agent.
    
    We store the raw data here — normalization happens downstream
    in the PriceAgent so we can swap currency conversion providers
    without touching the search layer.
    """
    title: str
    price: float | None = None
    currency: str = "USD"
    platform: str = ""
    url: str = ""
    rating: float | None = None
    review_count: int | None = None
    image_url: str | None = None
    in_stock: bool = True
    confidence_score: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="How well this result matches the user's input (0-1)",
    )


class NormalizedPrice(BaseModel):
    """Price data after currency normalization and outlier removal.
    
    WHY separate from ProductResult?
      The PriceAgent enriches raw prices with statistical context
      (percentile, is_outlier) that doesn't belong in the search layer.
    """
    product_title: str
    price_usd: float
    original_price: float
    original_currency: str
    platform: str
    url: str
    is_outlier: bool = False
    percentile: float | None = None


class PriceTrend(BaseModel):
    """Statistical summary of price movements over time."""
    current_avg: float
    ninety_day_avg: float | None = None
    trend_direction: Literal["rising", "falling", "stable"] = "stable"
    # Percentage change from 90-day avg to current. Positive = price went up.
    pct_change: float = 0.0
    min_historical: float | None = None
    max_historical: float | None = None


class Review(BaseModel):
    """A single product review scraped from a retailer."""
    text: str
    rating: float | None = None
    author: str | None = None
    date: str | None = None
    verified_purchase: bool = False
    platform: str = ""


class ProConPoint(BaseModel):
    """A single pro or con extracted from review analysis.
    
    frequency_pct = what percent of reviews mentioned this point.
    We cap at 100 and floor at 1 to avoid misleading 0% entries.
    """
    point: str
    frequency_pct: int = Field(default=0, ge=0, le=100)


class ReviewSummary(BaseModel):
    """Structured output from the ReviewAgent's LLM analysis."""
    pros: list[ProConPoint] = Field(default_factory=list)
    cons: list[ProConPoint] = Field(default_factory=list)
    overall_sentiment: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Aggregate sentiment score across all reviews",
    )
    verified_purchase_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    common_use_cases: list[str] = Field(default_factory=list)
    quality_score: float = Field(
        default=5.0,
        ge=0.0,
        le=10.0,
        description="Overall quality rating derived from review content",
    )
    total_reviews_analyzed: int = 0


class Recommendation(BaseModel):
    """The final recommendation delivered to the user.
    
    The score is computed by the RecommendationAgent's weighted model,
    while the bullets come from GPT-4's reasoning over that score + context.
    """
    verdict: Verdict = Verdict.CONSIDER
    score: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Composite score from the weighted scoring model",
    )
    bullets: list[str] = Field(
        default_factory=list,
        description="3 concise reasoning bullets for the recommendation",
    )
    confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="How confident the agent is in this recommendation",
    )

    @field_validator("bullets")
    @classmethod
    def cap_bullets(cls, v: list[str]) -> list[str]:
        """We hard-cap at 5 bullets to prevent LLM verbosity from
        making the frontend card explode in height."""
        return v[:5]


class AgentError(BaseModel):
    """Structured error collected from any agent that fails.
    
    WHY collect errors instead of raising?
      Graceful degradation. If the ReviewAgent fails, we still want
      to return prices + images. The frontend shows a partial-results
      banner using the errors list.
    """
    agent_name: str
    error_type: str
    message: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    is_retriable: bool = False


class PipelineMetadata(BaseModel):
    """Operational metadata for observability and cost tracking.
    
    This is the data that powers our Grafana dashboards — we track
    per-request costs so we can alert on runaway LLM spend.
    """
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    total_time_ms: float = 0.0
    agents_run: list[str] = Field(default_factory=list)
    agents_failed: list[str] = Field(default_factory=list)
    llm_tokens_used: int = 0
    llm_cost_usd: float = 0.0
    cache_hits: int = 0
    cache_misses: int = 0


# ---------------------------------------------------------------------------
# State Reducers
# ---------------------------------------------------------------------------
# LangGraph uses Annotated types with reducer functions to merge partial
# state updates. For list fields, we APPEND rather than replace, so each
# agent can add its errors/results without clobbering previous agents' data.


def _merge_lists(existing: list, new: list) -> list:
    """Reducer: append new items to existing list. Used for errors,
    search results, and other accumulative fields."""
    return existing + new


def _merge_dicts(existing: dict, new: dict) -> dict:
    """Reducer: shallow merge, new keys overwrite old ones."""
    return {**existing, **new}


def _replace(existing: Any, new: Any) -> Any:
    """Reducer: new value replaces old. Used for scalar fields."""
    return new


# ---------------------------------------------------------------------------
# SharedState — The LangGraph state schema
# ---------------------------------------------------------------------------


class SharedState(TypedDict, total=False):
    """The shared state object that flows through the entire LangGraph pipeline.
    
    Every agent reads from and writes to this state. Fields use Annotated
    types with reducers to control HOW partial updates are merged:
    
    - Lists use _merge_lists → agents APPEND to the list
    - Dicts use _merge_dicts → agents ADD/OVERWRITE keys
    - Scalars use _replace   → last write wins
    
    total=False means all fields are optional — agents only need to return
    the fields they modified, and LangGraph handles the merge.
    """
    # --- Input ---
    input_type: Annotated[str, _replace]
    raw_input: Annotated[str, _replace]

    # --- Product Identification ---
    product_name: Annotated[str | None, _replace]
    product_category: Annotated[str | None, _replace]
    product_brand: Annotated[str | None, _replace]

    # --- Image Processing ---
    clip_embedding: Annotated[list[float] | None, _replace]
    similar_products: Annotated[list[dict], _merge_lists]

    # --- Search ---
    search_queries: Annotated[list[str], _merge_lists]
    raw_results: Annotated[list[dict], _merge_lists]

    # --- Pricing ---
    normalized_prices: Annotated[list[dict], _merge_lists]
    best_price: Annotated[dict | None, _replace]
    price_trend: Annotated[dict | None, _replace]
    price_stats: Annotated[dict | None, _replace]

    # --- Reviews ---
    reviews: Annotated[list[dict], _merge_lists]
    review_summary: Annotated[dict | None, _replace]

    # --- Recommendation ---
    recommendation: Annotated[dict | None, _replace]

    # --- Pipeline Metadata ---
    errors: Annotated[list[dict], _merge_lists]
    metadata: Annotated[dict, _merge_dicts]
