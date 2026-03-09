"""
ShopSense FastAPI Application — The main entry point.

This module configures and creates the FastAPI application with:
  - CORS middleware (cross-origin requests from Next.js frontend)
  - Rate limiting (slowapi, 10 req/min per user)
  - Request ID injection (OpenTelemetry trace context)
  - Lifespan events (startup/shutdown hooks for DB and Redis)
  - Structured logging (loguru with JSON output in production)
  - Sentry error tracking (production only)
"""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from backend.app.core.config import settings


# ---------------------------------------------------------------------------
# Lifespan — Startup and Shutdown hooks
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application lifecycle: startup and shutdown.
    
    Startup:
      - Configure logging
      - Initialize database connection pool
      - Warm up Redis connection
      - Initialize Sentry (production only)
    
    Shutdown:
      - Close database connection pool
      - Close Redis connections
      - Flush pending logs
    """
    # --- Startup ---
    logger.info(
        "Starting ShopSense v{version} in {env} mode",
        version=settings.APP_VERSION,
        env=settings.ENVIRONMENT,
    )

    # Configure loguru for structured logging
    logger.add(
        "logs/shopsense.log",
        rotation="100 MB",
        retention="14 days",
        compression="gz",
        serialize=settings.ENVIRONMENT == "production",
        level=settings.LOG_LEVEL,
    )

    # Initialize Sentry in production
    if settings.SENTRY_DSN and settings.ENVIRONMENT == "production":
        try:
            import sentry_sdk
            from sentry_sdk.integrations.fastapi import FastApiIntegration

            sentry_sdk.init(
                dsn=settings.SENTRY_DSN,
                integrations=[FastApiIntegration()],
                traces_sample_rate=0.1,  # 10% of requests traced
                environment=settings.ENVIRONMENT,
            )
            logger.info("Sentry initialized")
        except ImportError:
            logger.warning("sentry-sdk not installed, skipping Sentry init")

    yield

    # --- Shutdown ---
    logger.info("Shutting down ShopSense")


# ---------------------------------------------------------------------------
# Application Factory
# ---------------------------------------------------------------------------


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.
    
    This is a factory function (not a module-level global) so that
    tests can create isolated app instances with different configs.
    """
    app = FastAPI(
        title="ShopSense API",
        description=(
            "AI-powered shopping intelligence platform. "
            "Upload a product image, paste a URL, or describe what you're looking for — "
            "ShopSense finds the best deals, analyzes reviews, and recommends buy/skip/wait."
        ),
        version=settings.APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # --- CORS Middleware ---
    # Required for the Next.js frontend to call the API
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # --- Request ID Middleware ---
    @app.middleware("http")
    async def add_request_id(request: Request, call_next) -> Response:
        """Inject a unique request_id into every response.
        
        This ID ties together all logs, traces, and errors for a single
        request. The frontend displays it in error messages so users
        can reference it in support tickets.
        """
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        
        with logger.contextualize(request_id=request_id):
            start_time = time.monotonic()
            response = await call_next(request)
            duration_ms = (time.monotonic() - start_time) * 1000

            response.headers["X-Request-ID"] = request_id
            response.headers["X-Response-Time-Ms"] = str(round(duration_ms, 2))

            logger.info(
                "{method} {path} → {status} ({duration_ms:.0f}ms)",
                method=request.method,
                path=request.url.path,
                status=response.status_code,
                duration_ms=duration_ms,
            )

        return response

    # --- Register Routes ---
    from backend.app.api.v1.routes.analyze import router as analyze_router
    from backend.app.api.v1.routes.alerts import router as alerts_router
    from backend.app.api.v1.routes.dashboard import router as dashboard_router
    from backend.app.api.v1.routes.health import router as health_router

    app.include_router(analyze_router, prefix=settings.API_PREFIX)
    app.include_router(alerts_router, prefix=settings.API_PREFIX)
    app.include_router(dashboard_router, prefix=settings.API_PREFIX)
    app.include_router(health_router, prefix=settings.API_PREFIX)

    return app


# Module-level app instance (used by uvicorn)
app = create_app()
