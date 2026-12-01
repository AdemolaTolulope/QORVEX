"""Machine learning endpoints: prediction, model metadata, benchmarking, SHAP."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.schemas.models import SequenceClassificationRequest
from app.services import ml_service

router = APIRouter(prefix="/api/ml", tags=["machine learning"])


@router.get("/status", summary="Model availability and metadata")
def status() -> dict[str, Any]:
    return ml_service.model_info()


@router.get("/benchmark", summary="Benchmark results for every trained model")
def benchmark() -> dict[str, Any]:
    return ml_service.benchmark_results()


@router.get("/shap", summary="Global SHAP explanation artifact")
def shap_global() -> dict[str, Any]:
    return ml_service.shap_global()


@router.post("/predict", summary="Predict coding potential for a sequence")
def predict(payload: SequenceClassificationRequest) -> dict[str, Any]:
    return ml_service.predict_sequences([payload.sequence], explain=payload.explain)


@router.post("/features", summary="Expose the feature vector used for prediction")
def features(payload: SequenceClassificationRequest) -> dict[str, Any]:
    return ml_service.predict_features(payload.sequence)
