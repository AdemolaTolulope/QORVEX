"""System endpoints: health, version, storage statistics and dataset metadata."""

from __future__ import annotations

import platform
import time
from typing import Any

import psutil
from fastapi import APIRouter

from app.core.config import get_settings
from app.database.db import get_database
from app.machine_learning.features.extract import FEATURE_SCHEMA_VERSION, feature_names
from app.services import ml_service

router = APIRouter(prefix="/api/system", tags=["system"])

STARTED_AT = time.time()
VERSION = "1.0.0"


@router.get("/health", summary="Health check")
def health() -> dict[str, Any]:
    settings = get_settings()
    database = get_database()
    checks: dict[str, Any] = {}
    try:
        database.connection.execute("SELECT 1").fetchone()
        checks["database"] = {"ok": True, "path": str(database.path)}
    except Exception as exc:  # pragma: no cover
        checks["database"] = {"ok": False, "error": str(exc)}
    checks["model"] = {
        "ok": ml_service.model_available(),
        "artifacts_dir": str(settings.artifacts_dir),
    }
    checks["storage"] = {"ok": settings.storage_dir.exists(), "path": str(settings.storage_dir)}
    return {
        "status": "ok" if all(check["ok"] for check in checks.values()) else "degraded",
        "version": VERSION,
        "uptime_seconds": round(time.time() - STARTED_AT, 2),
        "checks": checks,
    }


@router.get("/version", summary="Build and environment information")
def version() -> dict[str, Any]:
    return {
        "name": "QORVEX",
        "version": VERSION,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "n_features": len(feature_names()),
    }


@router.get("/status", summary="Aggregated application status for the overview page")
def status() -> dict[str, Any]:
    database = get_database()
    stats = database.stats()
    memory = psutil.virtual_memory()
    return {
        "version": VERSION,
        "uptime_seconds": round(time.time() - STARTED_AT, 2),
        "storage": stats,
        "model": {
            "available": ml_service.model_available(),
        },
        "system": {
            "cpu_count": psutil.cpu_count(logical=True),
            "memory_total_mb": round(memory.total / (1024 * 1024), 1),
            "memory_used_mb": round(memory.used / (1024 * 1024), 1),
            "memory_percent": memory.percent,
        },
        "features": {"n_features": len(feature_names()), "schema_version": FEATURE_SCHEMA_VERSION},
    }


@router.get("/dataset", summary="Dataset metadata produced during acquisition")
def dataset() -> dict[str, Any]:
    import json

    settings = get_settings()
    metadata_path = settings.datasets_dir / "processed" / "dataset_metadata.json"
    if not metadata_path.exists():
        return {
            "available": False,
            "message": "No dataset metadata was found. Run scripts/acquire_dataset.py first.",
        }
    payload = json.loads(metadata_path.read_text(encoding="utf-8"))
    payload["available"] = True
    return payload
