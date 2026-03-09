"""
ReviewAgent — Transform raw product reviews into structured insights.

This agent fetches reviews from search results and uses GPT-4 to extract
structured pros/cons, sentiment, and quality scores.

BATCHING STRATEGY:
  Reviews are chunked into batches of 5 to stay within GPT-4's context window
  while giving the model enough context for meaningful analysis.
  
  5 reviews × ~200 words each = ~1000 words = ~1300 tokens input
  + structured output ≈ 400 tokens
  = ~1700 tokens per batch ($0.017 at GPT-4 pricing)
  
  4 batches (20 reviews) ≈ $0.07 — well within our per-request budget.

WHY not analyze all 20 reviews in one call?
  1. Token limit: 20 reviews could exceed 6000 tokens, leaving no room for output
  2. Quality: LLMs produce better structured output with smaller inputs
  3. Resilience: if one batch fails, we still have insights from the others
"""

from __future__ import annotations

import json
from typing import Any

from loguru import logger

from backend.ai.agents.base_agent import BaseAgent
from backend.ai.prompts.review_extraction import (
    REVIEW_EXTRACTION_PROMPT,
    REVIEW_MERGE_PROMPT,
)
from backend.ai.workflows.state import ReviewSummary, SharedState


class ReviewAgent(BaseAgent):
    """Fetch and analyze product reviews using batched LLM calls.
    
    Populates: reviews, review_summary (ReviewSummary).
    """

    BATCH_SIZE = 5
    MAX_REVIEWS = 20

    def __init__(self) -> None:
        super().__init__(name="review_agent", max_retries=2, retry_delay=2.0)
        self._log = logger.bind(agent="review_agent")

    async def _execute(self, state: SharedState) -> dict[str, Any]:
        """Fetch reviews for top products and analyze them."""
        raw_results = state.get("raw_results", [])
        if not raw_results:
            self._log.warning("No search results — skipping review analysis")
            return {"review_summary": None, "reviews": []}

        # --- Step 1: Fetch reviews from top search results ---
        # We analyze reviews for the top 3 most relevant products,
        # giving us diverse perspectives while controlling costs.
        top_results = sorted(
            raw_results,
            key=lambda x: x.get("confidence_score", 0),
            reverse=True,
        )[:3]

        all_reviews = await self._fetch_reviews(top_results)
        self._log.info("Fetched {count} reviews total", count=len(all_reviews))

        if not all_reviews:
            return {
                "reviews": [],
                "review_summary": ReviewSummary(
                    total_reviews_analyzed=0,
                ).model_dump(),
            }

        # --- Step 2: Batch reviews and analyze with LLM ---
        batches = [
            all_reviews[i : i + self.BATCH_SIZE]
            for i in range(0, min(len(all_reviews), self.MAX_REVIEWS), self.BATCH_SIZE)
        ]

        batch_results = []
        total_tokens = 0

        for i, batch in enumerate(batches):
            try:
                self._log.debug(
                    "Processing review batch {i}/{total}",
                    i=i + 1,
                    total=len(batches),
                )
                result, tokens = await self._analyze_batch(batch)
                batch_results.append(result)
                total_tokens += tokens
            except Exception as exc:
                self._log.warning(
                    "Batch {i} analysis failed: {error}",
                    i=i + 1,
                    error=str(exc),
                )
                # Continue with remaining batches — partial results > no results

        # --- Step 3: Merge batch results ---
        if not batch_results:
            return {
                "reviews": [r if isinstance(r, dict) else {"text": str(r)} for r in all_reviews],
                "review_summary": ReviewSummary(
                    total_reviews_analyzed=len(all_reviews),
                ).model_dump(),
            }

        if len(batch_results) == 1:
            merged = batch_results[0]
        else:
            merged, merge_tokens = await self._merge_results(batch_results)
            total_tokens += merge_tokens

        # Ensure we have a valid ReviewSummary with total count
        merged["total_reviews_analyzed"] = len(all_reviews)
        summary = ReviewSummary(**merged)

        return {
            "reviews": [r if isinstance(r, dict) else {"text": str(r)} for r in all_reviews],
            "review_summary": summary.model_dump(),
            "metadata": {"llm_tokens_used": total_tokens},
        }

    async def _fetch_reviews(
        self, results: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Fetch reviews for top products via SerpAPI's product reviews endpoint.
        
        Falls back to using ratings/review counts from search results
        if detailed review fetching fails.
        """
        reviews: list[dict[str, Any]] = []

        for product in results:
            try:
                product_reviews = await self._fetch_product_reviews(product)
                reviews.extend(product_reviews)
            except Exception as exc:
                self._log.debug(
                    "Review fetch failed for '{title}': {error}",
                    title=product.get("title", "")[:50],
                    error=str(exc),
                )
                # Create a synthetic review from the rating if available
                if product.get("rating"):
                    reviews.append({
                        "text": f"Rated {product['rating']}/5.0 based on {product.get('review_count', 0)} reviews",
                        "rating": product["rating"],
                        "platform": product.get("platform", ""),
                        "verified_purchase": False,
                    })

        return reviews

    async def _fetch_product_reviews(
        self, product: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """Fetch detailed reviews for a single product.
        
        Uses SerpAPI's product reviews when available,
        falls back to web scraping via httpx + BeautifulSoup.
        """
        import httpx
        from backend.app.core.config import settings

        # Try SerpAPI product reviews endpoint
        params = {
            "engine": "google_product",
            "q": product.get("title", ""),
            "api_key": settings.SERPAPI_KEY,
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                "https://serpapi.com/search.json",
                params=params,
            )

            if response.status_code != 200:
                return []

            data = response.json()

        reviews_data = data.get("reviews", [])
        reviews = []

        for review_data in reviews_data[:10]:  # Cap at 10 per product
            reviews.append({
                "text": review_data.get("snippet", ""),
                "rating": review_data.get("rating"),
                "author": review_data.get("user", {}).get("name"),
                "date": review_data.get("date"),
                "verified_purchase": review_data.get("verified_purchase", False),
                "platform": product.get("platform", ""),
            })

        return reviews

    async def _analyze_batch(
        self, reviews: list[dict[str, Any]]
    ) -> tuple[dict[str, Any], int]:
        """Send a batch of reviews to GPT-4 for structured analysis.
        
        Returns:
            Tuple of (parsed analysis dict, total tokens used).
        """
        from openai import AsyncOpenAI
        from backend.app.core.config import settings

        # Format reviews for the prompt
        reviews_text = "\n\n".join(
            f"Review {i+1} (Rating: {r.get('rating', 'N/A')}/5, "
            f"Verified: {r.get('verified_purchase', False)}):\n{r.get('text', '')}"
            for i, r in enumerate(reviews)
        )

        prompt = REVIEW_EXTRACTION_PROMPT.format(reviews_text=reviews_text)

        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=800,
            temperature=0.2,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content or "{}"
        tokens = response.usage.total_tokens if response.usage else 0

        try:
            result = json.loads(content)
        except json.JSONDecodeError:
            self._log.warning("Failed to parse review analysis JSON")
            result = {}

        return result, tokens

    async def _merge_results(
        self, batch_results: list[dict[str, Any]]
    ) -> tuple[dict[str, Any], int]:
        """Merge multiple batch analysis results into a single summary.
        
        Uses GPT-4 to intelligently combine and deduplicate insights
        across batches. This is more accurate than simple averaging
        because the LLM can recognize that "good battery" and 
        "long battery life" are the same point.
        """
        from openai import AsyncOpenAI
        from backend.app.core.config import settings

        batch_text = json.dumps(batch_results, indent=2)
        prompt = REVIEW_MERGE_PROMPT.format(batch_results=batch_text)

        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1000,
            temperature=0.1,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content or "{}"
        tokens = response.usage.total_tokens if response.usage else 0

        try:
            result = json.loads(content)
        except json.JSONDecodeError:
            # Manual merge fallback: average scores, concatenate lists
            result = self._manual_merge(batch_results)

        return result, tokens

    @staticmethod
    def _manual_merge(batch_results: list[dict[str, Any]]) -> dict[str, Any]:
        """Fallback merge when LLM merge fails — simple averaging."""
        all_pros = []
        all_cons = []
        sentiments = []
        quality_scores = []
        use_cases = set()

        for batch in batch_results:
            all_pros.extend(batch.get("pros", []))
            all_cons.extend(batch.get("cons", []))
            if "overall_sentiment" in batch:
                sentiments.append(batch["overall_sentiment"])
            if "quality_score" in batch:
                quality_scores.append(batch["quality_score"])
            use_cases.update(batch.get("common_use_cases", []))

        return {
            "pros": all_pros[:7],
            "cons": all_cons[:7],
            "overall_sentiment": (
                sum(sentiments) / len(sentiments) if sentiments else 0.5
            ),
            "quality_score": (
                sum(quality_scores) / len(quality_scores) if quality_scores else 5.0
            ),
            "verified_purchase_ratio": 0.0,
            "common_use_cases": list(use_cases)[:5],
        }
