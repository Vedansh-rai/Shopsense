"""
CLIP Encoder — Generates semantic embeddings for product images.

Uses OpenAI's CLIP (clip-vit-large-patch14) to produce 768-dim embeddings
that capture visual semantics. These embeddings power:
  1. Visual similarity search (find products that LOOK like the uploaded image)
  2. Cross-modal matching (compare image embeddings with text descriptions)

WHY CLIP over a custom model?
  - Zero-shot: works on any product category without fine-tuning
  - Multimodal: same embedding space for images AND text
  - Proven: battle-tested at scale by OpenAI and thousands of production systems
  - Cost: runs locally on CPU in ~500ms, no API calls needed

PERFORMANCE NOTES:
  - Model is loaded once via singleton pattern (~2GB memory)
  - Inference on CPU: ~300-500ms per image
  - Inference on GPU: ~50ms per image
  - We resize to 224x224 (CLIP's native resolution) before encoding
"""

from __future__ import annotations

import io
import threading
from typing import Any

import numpy as np
from loguru import logger
from PIL import Image

# ---------------------------------------------------------------------------
# Singleton Model Loader
# ---------------------------------------------------------------------------
# WHY a singleton?
#   CLIP's model weights are ~2GB. Loading them on every request would:
#   1. Add 5-10s latency
#   2. Cause memory thrashing under concurrent requests
#   3. Potentially OOM if multiple instances load simultaneously
#
# Thread-safe lazy loading ensures exactly one model instance exists.

_model_lock = threading.Lock()
_model: Any = None
_processor: Any = None
_tokenizer: Any = None


def _load_model() -> tuple[Any, Any, Any]:
    """Load CLIP model and processor (thread-safe, lazy, singleton).
    
    Returns:
        Tuple of (model, processor, tokenizer).
    
    The model is loaded on first call and cached globally.
    Subsequent calls return the cached instances immediately.
    """
    global _model, _processor, _tokenizer
    
    if _model is not None:
        return _model, _processor, _tokenizer

    with _model_lock:
        # Double-check after acquiring lock (another thread may have loaded)
        if _model is not None:
            return _model, _processor, _tokenizer

        logger.info("Loading CLIP model (clip-vit-large-patch14)...")
        try:
            import torch
            from transformers import CLIPModel, CLIPProcessor, CLIPTokenizer

            model_name = "openai/clip-vit-large-patch14"
            _model = CLIPModel.from_pretrained(model_name)
            _processor = CLIPProcessor.from_pretrained(model_name)
            _tokenizer = CLIPTokenizer.from_pretrained(model_name)

            # Move to GPU if available — significant speedup for batch processing
            device = "cuda" if torch.cuda.is_available() else "cpu"
            _model = _model.to(device)
            _model.eval()  # Disable dropout, BatchNorm in eval mode

            logger.info(
                "CLIP model loaded successfully on {device}",
                device=device,
            )
        except Exception as exc:
            logger.error("Failed to load CLIP model: {error}", error=str(exc))
            raise RuntimeError(f"CLIP model loading failed: {exc}") from exc

    return _model, _processor, _tokenizer


class CLIPEncoder:
    """Encodes images and text into CLIP's shared embedding space.
    
    Usage:
        encoder = CLIPEncoder()
        
        # Image embedding
        embedding = await encoder.encode_image(image_bytes)
        
        # Text embedding
        embedding = await encoder.encode_text("red Nike running shoes")
        
        # Similarity
        score = encoder.cosine_similarity(img_emb, txt_emb)
    """

    def __init__(self) -> None:
        self._log = logger.bind(component="clip_encoder")

    async def encode_image(self, image_data: bytes | str) -> list[float]:
        """Generate a CLIP embedding from image bytes or base64 string.
        
        Args:
            image_data: Raw image bytes or base64-encoded string.
        
        Returns:
            768-dimensional embedding vector as a list of floats.
        
        The image is resized to 224x224 (CLIP's native resolution)
        before encoding. This is handled by CLIPProcessor, but we
        pre-validate to fail fast on corrupt images.
        """
        import asyncio

        self._log.debug("Encoding image ({size} bytes)", size=len(image_data))
        
        try:
            # Handle base64 input
            if isinstance(image_data, str):
                import base64
                image_data = base64.b64decode(image_data)

            # Validate and open image
            image = Image.open(io.BytesIO(image_data)).convert("RGB")
            
            # Run CLIP inference in thread pool to avoid blocking event loop
            # WHY? CLIP inference is CPU-bound (~300ms). Running it on the
            # event loop would block all other async operations.
            embedding = await asyncio.to_thread(
                self._encode_image_sync, image
            )
            
            self._log.debug(
                "Image encoded to {dim}-dim vector",
                dim=len(embedding),
            )
            return embedding

        except Exception as exc:
            self._log.error("Image encoding failed: {error}", error=str(exc))
            raise

    def _encode_image_sync(self, image: Image.Image) -> list[float]:
        """Synchronous CLIP image encoding (runs in thread pool)."""
        import torch

        model, processor, _ = _load_model()
        device = next(model.parameters()).device

        inputs = processor(images=image, return_tensors="pt").to(device)
        
        with torch.no_grad():
            outputs = model.get_image_features(**inputs)
        
        # L2-normalize embeddings for cosine similarity
        embedding = outputs[0].cpu().numpy()
        embedding = embedding / np.linalg.norm(embedding)
        
        return embedding.tolist()

    async def encode_text(self, text: str) -> list[float]:
        """Generate a CLIP embedding from text.
        
        Args:
            text: Product description or search query.
        
        Returns:
            768-dimensional embedding vector as a list of floats.
        
        WHY text embeddings?
          CLIP maps images and text into the SAME vector space.
          This lets us find products by comparing text queries 
          against image embeddings, enabling cross-modal search.
        """
        import asyncio

        self._log.debug("Encoding text: '{text}'", text=text[:50])
        
        try:
            embedding = await asyncio.to_thread(
                self._encode_text_sync, text
            )
            return embedding
        except Exception as exc:
            self._log.error("Text encoding failed: {error}", error=str(exc))
            raise

    def _encode_text_sync(self, text: str) -> list[float]:
        """Synchronous CLIP text encoding (runs in thread pool)."""
        import torch

        model, _, tokenizer = _load_model()
        device = next(model.parameters()).device

        inputs = tokenizer(
            text,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=77,  # CLIP's max token length
        ).to(device)
        
        with torch.no_grad():
            outputs = model.get_text_features(**inputs)
        
        embedding = outputs[0].cpu().numpy()
        embedding = embedding / np.linalg.norm(embedding)
        
        return embedding.tolist()

    @staticmethod
    def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
        """Compute cosine similarity between two embedding vectors.
        
        Since CLIP embeddings are L2-normalized, cosine similarity
        is equivalent to dot product — but we keep this method for
        clarity and in case normalization is ever skipped.
        """
        a = np.array(vec_a)
        b = np.array(vec_b)
        dot = np.dot(a, b)
        norm = np.linalg.norm(a) * np.linalg.norm(b)
        if norm == 0:
            return 0.0
        return float(dot / norm)
