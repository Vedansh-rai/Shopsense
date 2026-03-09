"""
RecommendationAgent — The decision engine that produces BUY/CONSIDER/SKIP verdicts.

This agent combines outputs from PriceAgent and ReviewAgent into a
weighted composite score, then uses GPT-4 to generate human-readable
reasoning bullets.

SCORING MODEL:
  score = (
    price_score      × 0.30    ← competitive pricing
    review_score     × 0.35    ← quality + sentiment
    availability     × 0.15    ← in-stock + shipping
    trend_score      × 0.20    ← price trajectory
  )

  Thresholds:
    score >= 0.70 → BUY
    score >= 0.45 → CONSIDER
    score <  0.45 → SKIP

WHY these weights?
  Based on consumer behavior research: review quality has the highest
  correlation with purchase satisfaction (hence 0.35). Price matters,
  but a good deal on a bad product is still a bad purchase.
"""

from __future__ import annotations

import json
from typing import Any

from loguru import logger

from backend.ai.agents.base_agent import BaseAgent
from backend.ai.prompts.recommendation import (
    RECOMMENDATION_INSUFFICIENT_DATA_PROMPT,
    RECOMMENDATION_REASONING_PROMPT,
)
from backend.ai.workflows.state import Recommendation, Verdict, SharedState


class RecommendationAgent(BaseAgent):
    """Generate purchase recommendation with weighted scoring + LLM reasoning.
    
    Populates: recommendation (Recommendation).
    """

    # Scoring weights — sum to 1.0
    W_PRICE = 0.30
    W_REVIEW = 0.35
    W_AVAILABILITY = 0.15
    W_TREND = 0.20

    # Verdict thresholds
    BUY_THRESHOLD = 0.70
    CONSIDER_THRESHOLD = 0.45

    def __init__(self) -> None:
        super().__init__(name="recommendation_agent", max_retries=2, retry_delay=2.0)
        self._log = logger.bind(agent="recommendation_agent")

    async def _execute(self, state: SharedState) -> dict[str, Any]:
        """Compute score, determine verdict, generate reasoning."""
        # --- Step 1: Compute individual scores ---
        price_score = self._score_price(state)
        review_score = self._score_reviews(state)
        availability_score = self._score_availability(state)
        trend_score = self._score_trend(state)

        # --- Step 2: Weighted composite score ---
        composite = (
            price_score * self.W_PRICE
            + review_score * self.W_REVIEW
            + availability_score * self.W_AVAILABILITY
            + trend_score * self.W_TREND
        )
        composite = round(min(max(composite, 0.0), 1.0), 3)

        # --- Step 3: Determine verdict ---
        if composite >= self.BUY_THRESHOLD:
            verdict = Verdict.BUY
        elif composite >= self.CONSIDER_THRESHOLD:
            verdict = Verdict.CONSIDER
        else:
            verdict = Verdict.SKIP

        self._log.info(
            "Composite score: {score:.3f} → {verdict}",
            score=composite,
            verdict=verdict.value,
        )
        self._log.debug(
            "Breakdown: price={p:.2f} review={r:.2f} avail={a:.2f} trend={t:.2f}",
            p=price_score,
            r=review_score,
            a=availability_score,
            t=trend_score,
        )

        # --- Step 4: Generate reasoning bullets via GPT-4 ---
        bullets, tokens = await self._generate_reasoning(state, verdict, composite)

        # Calculate confidence based on data completeness
        data_points = sum([
            bool(state.get("normalized_prices")),
            bool(state.get("review_summary")),
            bool(state.get("price_trend")),
            bool(state.get("raw_results")),
        ])
        confidence = round(data_points / 4.0, 2)

        recommendation = Recommendation(
            verdict=verdict,
            score=composite,
            bullets=bullets,
            confidence=confidence,
        )

        return {
            "recommendation": recommendation.model_dump(),
            "metadata": {
                "scoring_breakdown": {
                    "price_score": round(price_score, 3),
                    "review_score": round(review_score, 3),
                    "availability_score": round(availability_score, 3),
                    "trend_score": round(trend_score, 3),
                    "composite": composite,
                    "verdict": verdict.value,
                },
                "llm_tokens_used": tokens,
            },
        }

    def _score_price(self, state: SharedState) -> float:
        """Score how competitive the best price is.
        
        Factors:
          - Position of best price relative to min/max spread
          - Whether price is below market average
        
        Returns 0.0-1.0 where 1.0 = best possible price.
        """
        stats = state.get("price_stats")
        best = state.get("best_price")

        if not stats or not best:
            return 0.5  # No data → neutral score

        price_min = stats.get("min", 0)
        price_max = stats.get("max", 0)
        best_price = best.get("price_usd", 0)

        if price_max <= price_min or best_price <= 0:
            return 0.5

        # Invert the range: lower price = higher score
        # best_price at min → score = 1.0
        # best_price at max → score = 0.0
        range_position = (price_max - best_price) / (price_max - price_min)
        return min(max(range_position, 0.0), 1.0)

    def _score_reviews(self, state: SharedState) -> float:
        """Score based on review quality and sentiment.
        
        Combines:
          - overall_sentiment (0-1)
          - quality_score (0-10, normalized to 0-1)
          - verified_purchase_ratio (bonus weight)
        
        WHY verified purchase ratio?
          Verified reviews are more trustworthy. A product with 90%
          verified purchases is more reliable than one with 20%.
        """
        summary = state.get("review_summary")
        if not summary:
            return 0.5  # No reviews → neutral

        sentiment = summary.get("overall_sentiment", 0.5)
        quality = summary.get("quality_score", 5.0) / 10.0
        verified = summary.get("verified_purchase_ratio", 0.0)

        # Weighted combination: quality matters most, sentiment second,
        # verified ratio is a small bonus
        score = quality * 0.5 + sentiment * 0.35 + verified * 0.15
        return min(max(score, 0.0), 1.0)

    def _score_availability(self, state: SharedState) -> float:
        """Score based on how many search results are in stock.
        
        A product that's available on many platforms is lower risk
        (you can buy it elsewhere if one retailer runs out).
        """
        results = state.get("raw_results", [])
        if not results:
            return 0.5

        in_stock = sum(1 for r in results if r.get("in_stock", True))
        return min(in_stock / len(results), 1.0)

    def _score_trend(self, state: SharedState) -> float:
        """Score based on price trend direction.
        
        - Falling prices → HIGH score (good time to wait/buy)
        - Stable prices  → MEDIUM score (neutral)
        - Rising prices  → LOW score (buy now before it goes up)
        
        This is counterintuitive: falling = high because it means
        the CURRENT price is better than historical average.
        """
        trend = state.get("price_trend")
        if not trend:
            return 0.5

        direction = trend.get("trend_direction", "stable")
        pct_change = trend.get("pct_change", 0)

        if direction == "falling":
            # Price dropped → better deal now. Score proportional to drop.
            return min(0.5 + abs(pct_change) / 100, 1.0)
        elif direction == "rising":
            # Price rising → less discount. Score inversely proportional.
            return max(0.5 - abs(pct_change) / 100, 0.0)
        else:
            return 0.5  # Stable

    async def _generate_reasoning(
        self,
        state: SharedState,
        verdict: Verdict,
        score: float,
    ) -> tuple[list[str], int]:
        """Use GPT-4 to generate natural language reasoning bullets.
        
        Returns:
            Tuple of (list of reasoning bullets, tokens used).
        """
        product_name = state.get("product_name", "this product")
        best_price = state.get("best_price", {})
        stats = state.get("price_stats", {})
        summary = state.get("review_summary", {})
        trend = state.get("price_trend", {})

        # Check if we have enough data for a detailed recommendation
        has_prices = bool(best_price)
        has_reviews = bool(summary and summary.get("total_reviews_analyzed", 0) > 0)

        if not has_prices and not has_reviews:
            # Insufficient data → generate a cautious recommendation
            return await self._generate_insufficient_data_reasoning(state)

        try:
            from openai import AsyncOpenAI
            from backend.app.core.config import settings

            # Build the reasoning prompt with actual data
            prompt = RECOMMENDATION_REASONING_PROMPT.format(
                product_name=product_name,
                verdict=verdict.value,
                score=score,
                best_price=best_price.get("price_usd", 0),
                best_platform=best_price.get("platform", "Unknown"),
                avg_price=stats.get("mean", 0),
                min_price=stats.get("min", 0),
                max_price=stats.get("max", 0),
                trend_direction=trend.get("trend_direction", "stable") if trend else "unknown",
                trend_pct=trend.get("pct_change", 0) if trend else 0,
                sentiment=summary.get("overall_sentiment", 0.5) if summary else 0.5,
                quality_score=summary.get("quality_score", 5.0) if summary else 5.0,
                total_reviews=summary.get("total_reviews_analyzed", 0) if summary else 0,
                top_pro=(
                    summary.get("pros", [{}])[0].get("point", "N/A")
                    if summary and summary.get("pros") else "N/A"
                ),
                top_con=(
                    summary.get("cons", [{}])[0].get("point", "N/A")
                    if summary and summary.get("cons") else "N/A"
                ),
            )

            client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            response = await client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=300,
                temperature=0.3,
            )

            content = response.choices[0].message.content or "[]"
            tokens = response.usage.total_tokens if response.usage else 0

            # Parse the JSON array of bullets
            try:
                bullets = json.loads(content)
                if isinstance(bullets, list):
                    return bullets[:3], tokens
            except json.JSONDecodeError:
                pass

            # Fallback: split by newlines
            bullets = [b.strip("- •") for b in content.split("\n") if b.strip()]
            return bullets[:3], tokens

        except Exception as exc:
            self._log.warning(
                "LLM reasoning failed, using template: {error}",
                error=str(exc),
            )
            return self._template_reasoning(verdict, best_price, stats, summary), 0

    async def _generate_insufficient_data_reasoning(
        self, state: SharedState
    ) -> tuple[list[str], int]:
        """Generate reasoning when we don't have enough data."""
        available = []
        missing = []

        if state.get("normalized_prices"):
            available.append("Price data from search results")
        else:
            missing.append("Detailed pricing")

        if state.get("review_summary"):
            available.append("Consumer reviews")
        else:
            missing.append("Consumer reviews")

        if state.get("price_trend"):
            available.append("Price history trend")
        else:
            missing.append("Price history")

        return [
            f"Limited data available: only {len(available)} of 3 data sources found",
            "Recommend checking reviews on major retailers before purchasing",
        ], 0

    @staticmethod
    def _template_reasoning(
        verdict: Verdict,
        best_price: dict,
        stats: dict,
        summary: dict,
    ) -> list[str]:
        """Fallback template-based reasoning when LLM fails."""
        bullets = []

        if best_price:
            price = best_price.get("price_usd", 0)
            platform = best_price.get("platform", "online")
            bullets.append(f"Best price found: ${price:.2f} on {platform}")

        if summary:
            sentiment = summary.get("overall_sentiment", 0.5)
            bullets.append(f"Review sentiment: {sentiment:.0%} positive")

        if verdict == Verdict.BUY:
            bullets.append("Good value based on price-to-quality ratio")
        elif verdict == Verdict.CONSIDER:
            bullets.append("Decent option, but compare with alternatives first")
        else:
            bullets.append("Consider waiting for a better deal or alternative")

        return bullets[:3]
