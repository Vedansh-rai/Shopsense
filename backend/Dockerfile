# ═══════════════════════════════════════════════════════════════
# Backend Dockerfile — Multi-stage build for Python FastAPI
#
# Stage 1: Builder — installs dependencies
# Stage 2: Runtime — copies only what's needed (smaller image)
#
# WHY multi-stage?
#   - Final image is ~500MB smaller (no build tools, pip cache)
#   - Faster deploys (smaller layers to push/pull)
#   - Smaller attack surface (no gcc, make, etc. in production)
# ═══════════════════════════════════════════════════════════════

# ── Stage 1: Builder ──
FROM python:3.11-slim AS builder

WORKDIR /app

# System dependencies for building Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ── Stage 2: Runtime ──
FROM python:3.11-slim

WORKDIR /app

# Runtime-only system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from builder
COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH

# Copy application code
COPY . .

# Create logs directory
RUN mkdir -p /app/logs

# Expose port
EXPOSE 8000

# Default command (overridden in docker-compose for worker/beat)
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
