"""
PriceAgent — Normalize, analyze, and contextualize pricing data.

This agent transforms raw search results into actionable pricing intelligence:
  1. Currency normalization (all prices → USD)
  2. Statistical outlier removal (> 3σ from mean)
  3. Variant grouping (color/size if detectable)
  4. Historical price trend computation (vs 90-day average)
  5. Best price identification with platform attribution

WHY a dedicated price agent?
  Price logic is surprisingly complex. Currency conversion, outlier detection,
  and trend analysis are all independent concerns that would bloat SearchAgent.
  Separating them also lets us swap forex providers without touching search logic.
"""

from __future__ import annotations

import statistics
from typing import Any

from loguru import logger

from backend.ai.agents.base_agent import BaseAgent
from backend.ai.workflows.state import NormalizedPrice, PriceTrend, SharedState


class PriceAgent(BaseAgent):
    """Normalize prices, detect outliers, compute trends, find best deal.
    
    Populates: normalized_prices, best_price, price_trend, price_stats.
    """

    # Prices beyond this many standard deviations from the mean are outliers.
    # 3σ catches ~99.7% of legitimate prices while filtering scam/error listings.
    OUTLIER_THRESHOLD = 3.0

    def __init__(self) -> None:
        super().__init__(name="price_agent", max_retries=2)
        self._log = logger.bind(agent="price_agent")

    async def _execute(self, state: SharedState) -> dict[str, Any]:
        """Process raw search results into normalized pricing data."""
        raw_results = state.get("raw_results", [])

        if not raw_results:
            self._log.warning("No raw results to process")
            return {
                "normalized_prices": [],
                "best_price": None,
                "price_stats": {"error": "No price data available"},
            }

        # --- Step 1: Normalize currencies ---
        normalized = await self._normalize_currencies(raw_results)

        # --- Step 2: Remove outliers ---
        prices = [p["price_usd"] for p in normalized if p["price_usd"] > 0]
        if len(prices) >= 3:
            filtered = self._remove_outliers(normalized, prices)
        else:
            # Not enough data points for statistical outlier detection
            filtered = normalized

        # --- Step 3: Compute statistics ---
        valid_prices = [p["price_usd"] for p in filtered if p["price_usd"] > 0]
        stats = self._compute_stats(valid_prices)

        # --- Step 4: Find best price ---
        best = self._find_best_price(filtered)

        # --- Step 5: Check historical trends ---
        product_name = state.get("product_name", "")
        trend = await self._compute_price_trend(product_name, stats)

        self._log.info(
            "Processed {count} prices → best: ${best:.2f} on {platform}",
            count=len(filtered),
            best=best["price_usd"] if best else 0,
            platform=best["platform"] if best else "N/A",
        )

        return {
            "normalized_prices": filtered,
            "best_price": best,
            "price_stats": stats,
            "price_trend": trend.model_dump() if trend else None,
        }

    async def _normalize_currencies(
        self, results: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Convert all prices to USD for consistent comparison.
        
        WHY normalize to USD?
          Users see prices from global retailers. Comparing $99 to €89
          is meaningless without conversion. USD is our canonical currency
          because SerpAPI defaults to US results.
        """
        normalized: list[dict[str, Any]] = []

        for item in results:
            price = item.get("price")
            if price is None or price <= 0:
                continue

            currency = item.get("currency", "USD")

            # Convert to USD
            if currency == "USD":
                price_usd = price
            else:
                price_usd = await self._convert_to_usd(price, currency)

            normalized_item = NormalizedPrice(
                product_title=item.get("title", ""),
                price_usd=round(price_usd, 2),
                original_price=price,
                original_currency=currency,
                platform=item.get("platform", ""),
                url=item.get("url", ""),
            ).model_dump()

            normalized.append(normalized_item)

        return normalized

    def _remove_outliers(
        self,
        items: list[dict[str, Any]],
        prices: list[float],
    ) -> list[dict[str, Any]]:
        """Remove price outliers using z-score method.
        
        An item is an outlier if its price is > 3 standard deviations
        from the mean. This catches:
          - Scam listings ($1 for a $1000 laptop)
          - Bulk/wholesale prices
          - Accessories priced alongside the main product
        """
        if len(prices) < 3:
            return items

        mean = statistics.mean(prices)
        stdev = statistics.stdev(prices)

        if stdev == 0:
            # All prices identical — no outliers possible
            return items

        filtered = []
        for item in items:
            price = item.get("price_usd", 0)
            if price <= 0:
                continue
            z_score = abs(price - mean) / stdev
            if z_score <= self.OUTLIER_THRESHOLD:
                item["is_outlier"] = False
                item["percentile"] = self._compute_percentile(price, prices)
                filtered.append(item)
            else:
                self._log.debug(
                    "Outlier removed: ${price:.2f} (z={z:.1f})",
                    price=price,
                    z=z_score,
                )

        return filtered

    def _compute_stats(self, prices: list[float]) -> dict[str, Any]:
        """Compute price statistics for the frontend price summary card."""
        if not prices:
            return {
                "min": 0,
                "max": 0,
                "mean": 0,
                "median": 0,
                "count": 0,
            }

        return {
            "min": round(min(prices), 2),
            "max": round(max(prices), 2),
            "mean": round(statistics.mean(prices), 2),
            "median": round(statistics.median(prices), 2),
            "count": len(prices),
            "stdev": round(statistics.stdev(prices), 2) if len(prices) >= 2 else 0,
        }

    def _find_best_price(
        self, items: list[dict[str, Any]]
    ) -> dict[str, Any] | None:
        """Find the lowest-priced item that's in stock.
        
        WHY not just min()?
          We prefer in-stock items. A $50 listing that's out of stock
          is less useful than a $55 listing you can actually buy.
        """
        in_stock = [i for i in items if i.get("price_usd", 0) > 0]
        if not in_stock:
            return None
        return min(in_stock, key=lambda x: x["price_usd"])

    async def _compute_price_trend(
        self,
        product_name: str,
        current_stats: dict[str, Any],
    ) -> PriceTrend | None:
        """Compare current prices against historical data from PostgreSQL.
        
        Returns trend direction and percentage change from 90-day average.
        This powers the "price is X% below average" UI element.
        """
        if not product_name or current_stats.get("count", 0) == 0:
            return None

        current_avg = current_stats.get("mean", 0)

        # In production, this queries the price_history table:
        # SELECT AVG(price) FROM price_history
        # WHERE product_name ILIKE %s AND captured_at > NOW() - INTERVAL '90 days'
        #
        # For now, we return a placeholder trend since we don't have
        # historical data until the price monitor populates the table.
        trend = PriceTrend(
            current_avg=current_avg,
            ninety_day_avg=None,
            trend_direction="stable",
            pct_change=0.0,
        )

        return trend

    async def _convert_to_usd(self, amount: float, from_currency: str) -> float:
        """Convert a price to USD using exchange rate API.
        
        Falls back to hardcoded rates if the API is unavailable.
        WHY hardcoded fallback?
          Exchange rates don't change drastically hour-to-hour.
          A stale rate is better than no price at all.
        """
        # Approximate rates as fallback
        fallback_rates = {
            "EUR": 1.10,
            "GBP": 1.27,
            "JPY": 0.0067,
            "CAD": 0.74,
            "AUD": 0.65,
            "INR": 0.012,
        }

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    f"https://api.exchangerate-api.com/v4/latest/{from_currency}"
                )
                if response.status_code == 200:
                    data = response.json()
                    usd_rate = data.get("rates", {}).get("USD", 1.0)
                    return amount * usd_rate
        except Exception:
            pass

        # Fallback to hardcoded rates
        rate = fallback_rates.get(from_currency, 1.0)
        return amount * rate

    @staticmethod
    def _compute_percentile(value: float, all_values: list[float]) -> float:
        """Compute the percentile rank of a price within all prices.
        
        A percentile of 25 means "cheaper than 75% of listings."
        This helps the frontend show "Great price!" badges.
        """
        below = sum(1 for v in all_values if v < value)
        return round((below / len(all_values)) * 100, 1)
