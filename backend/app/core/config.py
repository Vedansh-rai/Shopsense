"""
Application Configuration — Single source of truth for all settings.

Uses Pydantic Settings v2 to:
  1. Load from .env files (local dev)
  2. Override with environment variables (Docker/production)
  3. Validate types at startup (fail fast, not at 2am)

WHY Pydantic Settings over dotenv + os.getenv()?
  - Type validation: catches "REDIS_PORT=abc" at startup, not runtime
  - Documentation: the class IS the docs — every setting has a description
  - IDE support: autocomplete and type checking on settings.OPENAI_API_KEY
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables.
    
    Precedence: env vars > .env file > defaults
    
    All secrets MUST be set via env vars or .env — no hardcoded defaults
    for sensitive values. Non-sensitive values get sensible defaults for
    local development.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",  # Don't fail on unknown env vars
    )

    # --- Application ---
    APP_NAME: str = "ShopSense"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    ENVIRONMENT: str = Field(
        default="development",
        description="development | staging | production",
    )

    # --- API Server ---
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:8000"],
        description="Allowed CORS origins. In production, set to your domain.",
    )

    # --- Security ---
    SECRET_KEY: str = Field(
        default="change-me-in-production-please",
        description="JWT signing key. MUST be changed in production.",
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    ALGORITHM: str = "HS256"

    # --- Database ---
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://shopsense:shopsense@localhost:5432/shopsense",
        description="Async PostgreSQL connection string",
    )
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10

    # --- Redis ---
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL for caching and Celery broker",
    )
    REDIS_CACHE_TTL: int = 3600  # 1 hour default

    # --- AI / ML ---
    OPENAI_API_KEY: str = Field(
        default="",
        description="OpenAI API key for GPT-4o and embeddings",
    )
    OPENAI_MODEL: str = "gpt-4o"
    OPENAI_MAX_TOKENS: int = 2000
    CLIP_MODEL_NAME: str = "openai/clip-vit-large-patch14"

    # --- Search / Scraping ---
    SERPAPI_KEY: str = Field(
        default="",
        description="SerpAPI key for Google Shopping results",
    )

    # --- Email (SendGrid) ---
    SENDGRID_API_KEY: str = ""
    SENDGRID_FROM_EMAIL: str = "alerts@shopsense.ai"

    # --- Monitoring ---
    SENTRY_DSN: str = ""
    PROMETHEUS_ENABLED: bool = True

    # --- Celery ---
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # --- Rate Limiting ---
    RATE_LIMIT_PER_MINUTE: int = 10


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance.
    
    WHY lru_cache?
      Settings don't change at runtime. Loading them once and caching
      avoids re-reading .env on every request. The cache is invalidated
      on process restart.
    """
    return Settings()


# Module-level convenience alias
settings = get_settings()
