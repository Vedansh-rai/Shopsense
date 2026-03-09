"""
Analyze Routes — Product analysis pipeline endpoints.

These are the primary endpoints that trigger the ShopSense pipeline:
  POST /analyze/image  → Upload image, start analysis
  POST /analyze/text   → Text query, start analysis
  POST /analyze/url    → URL input, start analysis
  GET  /results/{id}   → Poll for async results

WHY async with polling?
  The full pipeline takes 5-30 seconds (CLIP + GPT-4 + SerpAPI).
  Keeping a long-running HTTP connection would timeout on most
  load balancers (30s default). Instead:
  1. POST returns a job_id immediately
  2. Frontend polls GET /results/{job_id} with React Query
  3. Pipeline runs in background (Celery or in-process for dev)
"""

from __future__ import annotations

import base64
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from loguru import logger

from backend.app.core.deps import get_optional_user
from backend.app.schemas.schemas import (
    AnalyzeResponse,
    AnalyzeTextRequest,
    AnalyzeURLRequest,
    APIResponse,
    JobStatusResponse,
)

router = APIRouter(prefix="/analyze", tags=["Analysis"])

# In-memory job storage for development
# In production, this moves to Redis for cross-process access
_jobs: dict[str, dict[str, Any]] = {}


@router.post(
    "/text",
    response_model=APIResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Analyze a product by text query",
)
async def analyze_text(
    request: AnalyzeTextRequest,
    user: dict | None = Depends(get_optional_user),
) -> APIResponse:
    """Start a product analysis pipeline from a text query.
    
    The pipeline runs asynchronously. Use the returned job_id
    to poll for results at GET /results/{job_id}.
    
    Example:
        POST /api/v1/analyze/text
        {"query": "Apple AirPods Pro 2nd generation"}
    """
    job_id = str(uuid.uuid4())
    logger.info(
        "Starting text analysis job={job_id} query='{query}'",
        job_id=job_id,
        query=request.query[:80],
    )

    # Initialize job tracking
    _jobs[job_id] = {
        "status": "processing",
        "progress": 0.0,
        "result": None,
        "error": None,
    }

    # Run pipeline (in production, this would be a Celery task)
    try:
        result = await _run_pipeline(
            input_type="text",
            raw_input=request.query,
            job_id=job_id,
        )
        _jobs[job_id] = {
            "status": "completed",
            "progress": 1.0,
            "result": result,
            "error": None,
        }
    except Exception as exc:
        logger.error("Pipeline failed for job {job_id}: {error}", job_id=job_id, error=str(exc))
        _jobs[job_id] = {
            "status": "failed",
            "progress": 0.0,
            "result": None,
            "error": str(exc),
        }

    return APIResponse(
        data={"job_id": job_id, "status": _jobs[job_id]["status"]},
        metadata={"input_type": "text", "query": request.query},
    )


@router.post(
    "/image",
    response_model=APIResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Analyze a product by image upload",
)
async def analyze_image(
    file: UploadFile = File(..., description="Product image (JPEG, PNG, WebP)"),
    user: dict | None = Depends(get_optional_user),
) -> APIResponse:
    """Start a product analysis pipeline from an uploaded image.
    
    Accepts JPEG, PNG, and WebP images up to 10MB.
    The image is resized to 224×224 for CLIP processing.
    """
    # Validate file type
    allowed_types = {"image/jpeg", "image/png", "image/webp", "image/jpg"}
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported image type: {file.content_type}. Allowed: {allowed_types}",
        )

    # Read and encode image
    image_bytes = await file.read()
    if len(image_bytes) > 10 * 1024 * 1024:  # 10MB
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image too large. Maximum size is 10MB.",
        )

    image_b64 = base64.b64encode(image_bytes).decode("utf-8")
    job_id = str(uuid.uuid4())

    logger.info(
        "Starting image analysis job={job_id} size={size}KB",
        job_id=job_id,
        size=len(image_bytes) // 1024,
    )

    _jobs[job_id] = {"status": "processing", "progress": 0.0, "result": None, "error": None}

    try:
        result = await _run_pipeline(
            input_type="image",
            raw_input=image_b64,
            job_id=job_id,
        )
        _jobs[job_id] = {"status": "completed", "progress": 1.0, "result": result, "error": None}
    except Exception as exc:
        logger.error("Pipeline failed for job {job_id}: {error}", job_id=job_id, error=str(exc))
        _jobs[job_id] = {"status": "failed", "progress": 0.0, "result": None, "error": str(exc)}

    return APIResponse(
        data={"job_id": job_id, "status": _jobs[job_id]["status"]},
        metadata={"input_type": "image", "filename": file.filename},
    )


@router.post(
    "/url",
    response_model=APIResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Analyze a product by URL",
)
async def analyze_url(
    request: AnalyzeURLRequest,
    user: dict | None = Depends(get_optional_user),
) -> APIResponse:
    """Start a product analysis pipeline from a product page URL.
    
    The system will fetch the page, extract the product title and image,
    then run the full analysis pipeline.
    """
    job_id = str(uuid.uuid4())
    logger.info("Starting URL analysis job={job_id} url='{url}'", job_id=job_id, url=request.url[:100])

    _jobs[job_id] = {"status": "processing", "progress": 0.0, "result": None, "error": None}

    try:
        result = await _run_pipeline(
            input_type="url",
            raw_input=request.url,
            job_id=job_id,
        )
        _jobs[job_id] = {"status": "completed", "progress": 1.0, "result": result, "error": None}
    except Exception as exc:
        logger.error("Pipeline failed for job {job_id}: {error}", job_id=job_id, error=str(exc))
        _jobs[job_id] = {"status": "failed", "progress": 0.0, "result": None, "error": str(exc)}

    return APIResponse(
        data={"job_id": job_id, "status": _jobs[job_id]["status"]},
        metadata={"input_type": "url", "url": request.url},
    )


@router.get(
    "/results/{job_id}",
    response_model=APIResponse,
    summary="Get analysis results by job ID",
)
async def get_results(job_id: str) -> APIResponse:
    """Poll for analysis pipeline results.
    
    The frontend calls this endpoint with React Query's polling mode
    (refetchInterval: 2000) until status is "completed" or "failed".
    
    Returns:
      - pending: pipeline not started yet
      - processing: pipeline running (check progress field)
      - completed: full results available in data.result
      - failed: error details in data.error
    """
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job {job_id} not found. Jobs expire after 1 hour.",
        )

    return APIResponse(
        data=JobStatusResponse(
            job_id=job_id,
            status=job["status"],
            progress=job.get("progress", 0.0),
            result=job.get("result"),
            error=job.get("error"),
        ).model_dump(),
    )


# ---------------------------------------------------------------------------
# Pipeline Runner
# ---------------------------------------------------------------------------


async def _run_pipeline(
    input_type: str,
    raw_input: str,
    job_id: str,
) -> dict[str, Any]:
    """Run the ShopSense LangGraph pipeline.
    
    In production, this would be dispatched as a Celery task.
    For development, it runs inline (async).
    """
    from backend.ai.workflows.shopsense_graph import shopsense_graph

    # Construct initial state
    initial_state = {
        "input_type": input_type,
        "raw_input": raw_input,
        "product_name": None,
        "product_category": None,
        "product_brand": None,
        "clip_embedding": None,
        "similar_products": [],
        "search_queries": [],
        "raw_results": [],
        "normalized_prices": [],
        "best_price": None,
        "price_trend": None,
        "price_stats": None,
        "reviews": [],
        "review_summary": None,
        "recommendation": None,
        "errors": [],
        "metadata": {"request_id": job_id},
    }

    # Run the graph
    result = await shopsense_graph.ainvoke(initial_state)

    # Extract the formatted response from the formatter agent
    metadata = result.get("metadata", {})
    formatted = metadata.get("formatted_response")

    if formatted:
        return formatted

    # Fallback: return raw state if formatter didn't produce output
    return {
        "product": {
            "name": result.get("product_name"),
            "category": result.get("product_category"),
            "brand": result.get("product_brand"),
        },
        "prices": {
            "normalized": result.get("normalized_prices", []),
            "best_price": result.get("best_price"),
            "stats": result.get("price_stats"),
        },
        "recommendation": result.get("recommendation"),
        "errors": result.get("errors", []),
    }
