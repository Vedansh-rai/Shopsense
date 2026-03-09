"""
FormatterAgent — Assembles the final API response from all agent outputs.

This agent is the last node in the graph. It:
  1. Collects all partial state updates from previous agents
  2. Validates and fills in missing fields with defaults
  3. Computes aggregate metadata (total time, cost, agents run/failed)
  4. Shapes the output to match the ShopSenseResponse Pydantic model

WHY a dedicated formatter?
  Without it, the API route would need to understand the internal state
  schema and handle edge cases (partial failures, missing fields).
  The formatter encapsulates all that complexity, giving the API layer
  a clean, stable contract to code against.
"""

from __future__ import annotations

import time
from typing import Any

from loguru import logger

from backend.ai.agents.base_agent import BaseAgent
from backend.ai.workflows.state import SharedState


class FormatterAgent(BaseAgent):
    """Assemble final API response with all agent outputs + metadata.
    
    This agent never fails — it always returns a response, even if
    it's just error information. This is the last line of defense
    for graceful degradation.
    """

    def __init__(self) -> None:
        super().__init__(name="formatter_agent", max_retries=1)
        self._log = logger.bind(agent="formatter_agent")

    async def _execute(self, state: SharedState) -> dict[str, Any]:
        """Assemble the final response from all agent outputs."""
        self._log.info("Assembling final response")

        # --- Collect metadata from all agents ---
        metadata = state.get("metadata", {})
        errors = state.get("errors", [])

        # Calculate totals
        total_time_ms = sum(
            v for k, v in metadata.items()
            if k.endswith("_time_ms") and isinstance(v, (int, float))
        )
        agents_run = list(set(metadata.get("agents_run", [])))
        agents_failed = list(set(metadata.get("agents_failed", [])))
        total_tokens = metadata.get("llm_tokens_used", 0)

        # Estimate cost (GPT-4o: ~$0.005/1K input + $0.015/1K output tokens)
        # Rough estimate: average 60% input, 40% output
        estimated_cost = total_tokens * 0.01 / 1000  # Blended rate

        # --- Build the formatted response ---
        # The response mirrors what the frontend expects
        formatted_response = {
            "product": {
                "name": state.get("product_name", "Unknown Product"),
                "category": state.get("product_category"),
                "brand": state.get("product_brand"),
            },
            "prices": {
                "normalized": state.get("normalized_prices", []),
                "best_price": state.get("best_price"),
                "stats": state.get("price_stats"),
                "trend": state.get("price_trend"),
            },
            "reviews": {
                "summary": state.get("review_summary"),
                "count": len(state.get("reviews", [])),
            },
            "recommendation": state.get("recommendation"),
            "similar_products": state.get("similar_products", []),
            "search_queries_used": state.get("search_queries", []),
            "errors": [
                {
                    "agent": e.get("agent_name", "unknown"),
                    "message": e.get("message", ""),
                    "is_retriable": e.get("is_retriable", False),
                }
                for e in errors
            ],
            "metadata": {
                "total_time_ms": round(total_time_ms, 2),
                "agents_run": agents_run,
                "agents_failed": agents_failed,
                "llm_tokens_used": total_tokens,
                "estimated_cost_usd": round(estimated_cost, 4),
                "cache_hits": metadata.get("cache_hits", 0),
                "has_partial_data": len(agents_failed) > 0,
                "data_completeness": self._compute_completeness(state),
            },
        }

        return {
            "metadata": {
                "formatted_response": formatted_response,
                "total_time_ms": total_time_ms,
            },
        }

    @staticmethod
    def _compute_completeness(state: SharedState) -> dict[str, bool]:
        """Report which data sections are available.
        
        The frontend uses this to show/hide UI sections and display
        a "partial results" banner when some agents failed.
        """
        return {
            "has_product_info": bool(state.get("product_name")),
            "has_prices": bool(state.get("normalized_prices")),
            "has_reviews": bool(state.get("review_summary")),
            "has_recommendation": bool(state.get("recommendation")),
            "has_similar_products": bool(state.get("similar_products")),
            "has_price_trend": bool(state.get("price_trend")),
        }
