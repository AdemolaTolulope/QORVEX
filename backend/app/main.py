"""QORVEX FastAPI application.

Run locally with:
    uvicorn app.main:app --host 0.0.0.0 --port 8000

The application serves the API under ``/api`` and, when a built frontend exists
at ``frontend/dist``, serves the static single-page application at ``/``.
"""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import routes_analysis, routes_ml, routes_projects, routes_reports, routes_system
from app.core.config import get_settings
from app.core.errors import NotFoundError, QorvexError, register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.database.db import get_database

configure_logging()
logger = get_logger(__name__)

VERSION = "1.0.0"
REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.ensure_directories()
    get_database()
    logger.info(
        "qorvex_startup version=%s storage=%s artifacts=%s frontend=%s",
        VERSION,
        settings.storage_dir,
        settings.artifacts_dir,
        FRONTEND_DIST if FRONTEND_DIST.exists() else "not-built",
    )
    yield
    logger.info("qorvex_shutdown")


app = FastAPI(
    title="QORVEX API",
    description=(
        "Quality-aware Open Reading Frame and Variant Exploration Engine. "
        "Computational biology platform for nucleotide sequence analysis, ORF discovery, "
        "protein characterisation, variant interpretation and machine-learning-assisted "
        "coding-potential assessment."
    ),
    version=VERSION,
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except QorvexError:
        raise
    except Exception as exc:  # pragma: no cover - last-resort safety net
        logger.exception("unhandled_error request_id=%s path=%s", request_id, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "An unexpected error occurred while processing the request.",
                    "details": {"exception": type(exc).__name__},
                },
                "request_id": request_id,
            },
        )
    duration_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time-ms"] = f"{duration_ms:.1f}"
    if request.url.path.startswith("/api") and duration_ms > 2000:
        logger.warning("slow_request path=%s duration_ms=%.1f", request.url.path, duration_ms)
    return response


register_exception_handlers(app)

app.include_router(routes_system.router)
app.include_router(routes_projects.router)
app.include_router(routes_analysis.router)
app.include_router(routes_ml.router)
app.include_router(routes_reports.router)


@app.get("/api", tags=["system"], summary="API root")
def api_root() -> dict[str, Any]:
    return {
        "name": "QORVEX API",
        "version": VERSION,
        "tagline": "Beyond Sequence Translation. Toward Intelligent Molecular Interpretation.",
        "documentation": "/api/docs",
        "modules": [
            "Sequence Intelligence",
            "Transcription & Translation",
            "ORF Explorer",
            "Protein Intelligence",
            "Variant Analysis",
            "Machine Learning Intelligence",
            "Model Benchmarking",
            "Research Reporting",
        ],
    }


if FRONTEND_DIST.exists():
    # Hashed build assets are served from disk; every other non-API path returns
    # index.html so client-side routes survive a hard refresh.
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        # Unknown API routes must produce a JSON 404, never the SPA shell: a client
        # calling a mistyped endpoint should not receive HTML with status 200.
        if full_path.startswith("api/") or full_path == "api":
            raise NotFoundError(
                f"No API route matches '/{full_path}'.",
                {"path": f"/{full_path}", "hint": "See /api/openapi.json for available routes."},
            )
        candidate = (FRONTEND_DIST / full_path).resolve()
        # Guard against path traversal outside the build directory.
        if full_path and candidate.is_file() and FRONTEND_DIST.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
else:

    @app.get("/", tags=["system"], summary="Landing (frontend build not present)")
    def root() -> dict[str, Any]:
        return {
            "name": "QORVEX",
            "message": (
                "The API is running, but the frontend has not been built. Run "
                "'npm install && npm run build' in the frontend directory, or use the "
                "development server with 'npm run dev'."
            ),
            "api": "/api",
            "docs": "/api/docs",
        }


__all__ = ["app", "VERSION"]
