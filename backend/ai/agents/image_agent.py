"""
ImageAgent — Extracts semantic meaning from product images using CLIP + GPT-4o.

This agent runs ONLY for image inputs (conditional edge in the graph).
It performs two tasks:
  1. CLIP embedding: generates a 768-dim vector for visual similarity search
  2. GPT-4o Vision: extracts product name, category, features, and search queries

WHY both CLIP and GPT-4o?
  They serve different purposes:
  - CLIP: fast, local, no API cost — used for visual similarity search in our DB
  - GPT-4o: expensive but gives us structured product identification that CLIP can't
  
  If GPT-4o fails (rate limit, timeout), we still have the CLIP embedding
  for similarity search. Graceful degradation in action.
"""

from __future__ import annotations

import json
from typing import Any

from loguru import logger

from backend.ai.agents.base_agent import BaseAgent
from backend.ai.embeddings.clip_encoder import CLIPEncoder
from backend.ai.embeddings.vector_store import VectorStore
from backend.ai.prompts.image_analysis import IMAGE_ANALYSIS_PROMPT, IMAGE_FALLBACK_PROMPT
from backend.ai.workflows.state import SharedState


class ImageAgent(BaseAgent):
    """Extract product information from images via CLIP + GPT-4o Vision.
    
    Populates: product_name, product_category, clip_embedding,
    search_queries, similar_products.
    """

    def __init__(self) -> None:
        super().__init__(name="image_agent", max_retries=2, retry_delay=2.0)
        self._clip = CLIPEncoder()
        self._vector_store = VectorStore()
        self._log = logger.bind(agent="image_agent")

    def _should_run(self, state: SharedState) -> bool:
        """Only run for image inputs — text/URL skip to SearchAgent."""
        return state.get("input_type") == "image"

    async def _execute(self, state: SharedState) -> dict[str, Any]:
        """Run CLIP + GPT-4o Vision analysis on the product image."""
        raw_input = state.get("raw_input", "")
        if not raw_input:
            raise ValueError("No image data in state.raw_input")

        result: dict[str, Any] = {}
        tokens_used = 0

        # --- Step 1: CLIP Embedding ---
        # This is fast (~300ms on CPU) and has no API cost.
        # We run it first so we have something useful even if GPT-4o fails.
        try:
            self._log.info("Generating CLIP embedding")
            embedding = await self._clip.encode_image(raw_input)
            result["clip_embedding"] = embedding

            # Search for visually similar products in our database
            similar = await self._vector_store.find_similar(
                query_embedding=embedding,
                top_k=5,
                min_similarity=0.7,
            )
            result["similar_products"] = similar
            self._log.info(
                "Found {count} visually similar products",
                count=len(similar),
            )
        except Exception as exc:
            self._log.warning(
                "CLIP embedding failed (non-fatal): {error}",
                error=str(exc),
            )
            result["clip_embedding"] = None
            result["similar_products"] = []

        # --- Step 2: GPT-4o Vision Analysis ---
        # This gives us structured product identification.
        try:
            self._log.info("Running GPT-4o Vision analysis")
            analysis, tokens = await self._analyze_with_gpt4v(raw_input)

            result["product_name"] = analysis.get("product_name")
            result["product_category"] = analysis.get("category")
            result["product_brand"] = analysis.get("brand")
            result["search_queries"] = analysis.get("search_queries", [])
            tokens_used += tokens

            self._log.info(
                "GPT-4o identified: {name} ({category})",
                name=analysis.get("product_name", "unknown"),
                category=analysis.get("category", "unknown"),
            )
        except Exception as exc:
            self._log.warning(
                "GPT-4o Vision failed (non-fatal): {error}",
                error=str(exc),
            )
            # Fallback: use product name from similar products if available
            if result.get("similar_products"):
                first_similar = result["similar_products"][0]
                result["product_name"] = first_similar.get("product_name")
                result["search_queries"] = [first_similar.get("product_name", "")]

        result["metadata"] = {"llm_tokens_used": tokens_used}
        return result

    async def _analyze_with_gpt4v(
        self, image_b64: str
    ) -> tuple[dict[str, Any], int]:
        """Send image to GPT-4o Vision for structured product analysis.
        
        Args:
            image_b64: Base64-encoded product image.
        
        Returns:
            Tuple of (parsed JSON analysis, tokens used).
        
        WHY GPT-4o over GPT-4-vision-preview?
          GPT-4o is faster, cheaper, and has better vision capabilities.
          It's the recommended model for production vision workloads.
        """
        from openai import AsyncOpenAI
        from backend.app.core.config import settings

        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": IMAGE_ANALYSIS_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{image_b64}",
                                "detail": "high",
                            },
                        },
                    ],
                },
            ],
            max_tokens=1000,
            temperature=0.1,  # Low temp for consistent structured output
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content or "{}"
        tokens = response.usage.total_tokens if response.usage else 0

        # Parse the JSON response with fallback
        try:
            analysis = json.loads(content)
        except json.JSONDecodeError:
            self._log.warning("Failed to parse GPT-4o response as JSON")
            analysis = {"product_name": None, "search_queries": []}

        return analysis, tokens
