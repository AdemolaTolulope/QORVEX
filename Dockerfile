# QORVEX — multi-stage build
#
# Stage 1 builds the React frontend. Stage 2 installs the Python runtime and serves
# the API and the built SPA from a single container on port 8000.

# ---------------------------------------------------------------- frontend build
FROM node:22-slim AS frontend-builder

WORKDIR /build/frontend

# Install dependencies first so the layer caches across source changes.
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
RUN npm run build


# ------------------------------------------------------------------- runtime image
FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    QORVEX_STORAGE_DIR=/data \
    QORVEX_ARTIFACTS_DIR=/app/backend/app/machine_learning/artifacts

WORKDIR /app

# libgomp is required by LightGBM/XGBoost at import time.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY scripts/ ./scripts/
COPY docs/ ./docs/

# Model artifacts and the persisted SHAP background travel with the image when present.
COPY frontend/dist/ ./frontend/dist/

# Writable state: SQLite database, uploaded structures, generated reports and exports.
RUN mkdir -p /data && chmod 777 /data

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
    CMD curl -fsS http://localhost:8000/api/system/health || exit 1

# A single worker keeps the in-process model cache warm; scale with a shared storage
# volume and an external database if horizontal scaling is required.
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
