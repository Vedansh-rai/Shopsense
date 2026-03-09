"""
InputAgent — Normalizes all input modalities into a unified format.

This is the entry point of the pipeline. It handles three input types:
  1. Image: validate, resize to 224×224, convert to base64
  2. URL: fetch page, extract product title + main image via BeautifulSoup
  3. Text: pass through, set product_name directly

WHY normalize at the boundary?
  Downstream agents shouldn't care HOW the user initiated the search.
  By normalizing here, the ImageAgent can always expect base64 images,
  and SearchAgent can always expect a product_name string.
"""

from __future__ import annotations

import base64
import io
import re
from typing import Any
from urllib.parse import urlparse

import httpx
from loguru import logger
from PIL import Image

from backend.ai.agents.base_agent import BaseAgent
from backend.ai.workflows.state import SharedState


class InputAgent(BaseAgent):
    """Normalize user input into a consistent format for downstream agents.
    
    Validates and transforms raw input before the pipeline processes it.
    This agent ALWAYS runs — it's the mandatory first step.
    """

    # Maximum image size we'll accept (10MB). Larger files are likely
    # not product photos and would waste CLIP inference time.
    MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10MB
    
    # Target size for CLIP — images are resized to this before encoding.
    # CLIP was trained on 224×224, so this gives the best embeddings.
    TARGET_SIZE = (224, 224)

    def __init__(self) -> None:
        super().__init__(name="input_agent", max_retries=2)
        self._log = logger.bind(agent="input_agent")

    async def _execute(self, state: SharedState) -> dict[str, Any]:
        """Route to the appropriate handler based on input_type."""
        input_type = state.get("input_type", "text")
        raw_input = state.get("raw_input", "")

        if not raw_input:
            raise ValueError("No input provided — raw_input is empty")

        if input_type == "image":
            return await self._process_image(raw_input)
        elif input_type == "url":
            return await self._process_url(raw_input)
        else:
            return self._process_text(raw_input)

    async def _process_image(self, raw_input: str) -> dict[str, Any]:
        """Validate image, resize to CLIP dimensions, convert to base64.
        
        WHY resize here and not in CLIPEncoder?
          1. Fail fast: if the image is corrupt, we catch it before
             burning GPU cycles on CLIP inference
          2. Bandwidth: smaller base64 string in SharedState
          3. Consistency: ImageAgent always gets 224×224 images
        """
        self._log.info("Processing image input")

        # Decode base64 to bytes
        try:
            image_bytes = base64.b64decode(raw_input)
        except Exception:
            # Maybe it's already raw bytes (from file upload)
            image_bytes = raw_input.encode("latin-1") if isinstance(raw_input, str) else raw_input

        if len(image_bytes) > self.MAX_IMAGE_SIZE:
            raise ValueError(
                f"Image too large: {len(image_bytes)} bytes "
                f"(max {self.MAX_IMAGE_SIZE})"
            )

        # Validate it's actually an image
        image = Image.open(io.BytesIO(image_bytes))
        self._log.debug(
            "Image format: {fmt}, size: {size}",
            fmt=image.format,
            size=image.size,
        )

        # Resize to CLIP target while maintaining aspect ratio,
        # then center-crop to exact target size
        image = image.convert("RGB")
        image.thumbnail(
            (max(self.TARGET_SIZE[0], self.TARGET_SIZE[1]) * 2,) * 2,
            Image.Resampling.LANCZOS,
        )
        image = image.resize(self.TARGET_SIZE, Image.Resampling.LANCZOS)

        # Convert back to base64 for downstream agents
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        processed_b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")

        return {
            "input_type": "image",
            "raw_input": processed_b64,
            "metadata": {
                "original_image_size": len(image_bytes),
                "processed_image_size": len(buffer.getvalue()),
            },
        }

    async def _process_url(self, url: str) -> dict[str, Any]:
        """Fetch a product URL and extract title + main image.
        
        We use httpx (async) with a strict timeout and browser-like
        User-Agent to avoid blocking and bot detection.
        """
        self._log.info("Processing URL input: {url}", url=url[:100])

        # Basic URL validation
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError(f"Invalid URL: {url}")

        async with httpx.AsyncClient(
            timeout=15.0,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
            },
        ) as client:
            response = await client.get(url)
            response.raise_for_status()

        html = response.text

        # Extract product info using common meta tag patterns
        # WHY meta tags? Most e-commerce sites use OpenGraph tags,
        # which give us cleaner data than parsing page DOM.
        product_name = self._extract_meta(html, "og:title") or self._extract_title(html)
        image_url = self._extract_meta(html, "og:image")

        result: dict[str, Any] = {
            "input_type": "url",
            "raw_input": url,
            "product_name": product_name,
            "metadata": {
                "source_url": url,
                "source_domain": parsed.netloc,
            },
        }

        # If we found an image, set input_type to image so the pipeline
        # also runs through the ImageAgent for visual analysis
        if image_url:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    img_response = await client.get(image_url)
                    img_b64 = base64.b64encode(img_response.content).decode("utf-8")
                    result["raw_input"] = img_b64
                    result["input_type"] = "image"
                    result["metadata"]["extracted_image_url"] = image_url
            except Exception as exc:
                self._log.warning(
                    "Failed to fetch product image: {error}",
                    error=str(exc),
                )

        # Generate search queries from product name
        if product_name:
            result["search_queries"] = [product_name]

        return result

    def _process_text(self, text: str) -> dict[str, Any]:
        """Process text input — straightforward normalization."""
        self._log.info("Processing text input: '{text}'", text=text[:80])

        # Clean up the text
        cleaned = text.strip()
        if len(cleaned) < 2:
            raise ValueError("Text input too short — need at least 2 characters")

        return {
            "input_type": "text",
            "raw_input": cleaned,
            "product_name": cleaned,
            "search_queries": [cleaned],
        }

    @staticmethod
    def _extract_meta(html: str, property_name: str) -> str | None:
        """Extract content from an OpenGraph or meta tag."""
        # Match both property="og:title" and name="og:title" patterns
        patterns = [
            rf'<meta\s+property="{property_name}"\s+content="([^"]*)"',
            rf'<meta\s+content="([^"]*)"\s+property="{property_name}"',
            rf'<meta\s+name="{property_name}"\s+content="([^"]*)"',
        ]
        for pattern in patterns:
            match = re.search(pattern, html, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None

    @staticmethod
    def _extract_title(html: str) -> str | None:
        """Fallback: extract <title> tag content."""
        match = re.search(r"<title[^>]*>([^<]*)</title>", html, re.IGNORECASE)
        return match.group(1).strip() if match else None
