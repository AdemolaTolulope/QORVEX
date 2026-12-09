"""Serving layer for coding-potential predictions and benchmark metadata.

The service loads the artifacts produced by ``scripts/train_models.py``. If no
model artifact exists, it reports that state explicitly instead of returning a
fabricated prediction.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from app.core.config import get_settings
from app.core.errors import ArtifactMissingError, QorvexError
from app.machine_learning.explainability.shap_explainer import explain_single
from app.machine_learning.features.extract import FEATURE_SCHEMA_VERSION, extract_features

_lock = threading.Lock()
_cache: dict[str, Any] = {}


def artifacts_dir() -> Path:
    return get_settings().artifacts_dir


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def load_model() -> dict[str, Any]:
    """Load and cache the selected model plus its schema and metrics."""
    with _lock:
        if "model" in _cache:
            return _cache
        directory = artifacts_dir()
        model_path = directory / "model_selected.joblib"
        schema_path = directory / "feature_schema.json"
        metrics_path = directory / "training_metrics.json"
        if not model_path.exists() or not schema_path.exists():
            _cache["missing"] = {
                "model_path": str(model_path),
                "schema_path": str(schema_path),
            }
            return _cache
        schema = _load_json(schema_path) or {}
        _cache["model"] = joblib.load(model_path)
        _cache["schema"] = schema
        _cache["metrics"] = _load_json(metrics_path) or {}
        _cache["benchmark"] = _load_json(directory / "benchmark_results.json") or {}
        _cache["shap"] = _load_json(directory / "shap_global.json") or {}
        _cache["loaded_at"] = time.time()
        return _cache


def model_available() -> bool:
    return (artifacts_dir() / "model_selected.joblib").exists() and (
        artifacts_dir() / "feature_schema.json"
    ).exists()


def require_model() -> dict[str, Any]:
    state = load_model()
    if "model" not in state:
        raise ArtifactMissingError(
            "No trained coding-potential model is available. Run "
            "'python scripts/train_models.py' to train and save the models.",
            {"artifacts_dir": str(artifacts_dir())},
        )
    return state


def model_info() -> dict[str, Any]:
    """Metadata about the trained model, or an explicit unavailable state."""
    if not model_available():
        return {
            "available": False,
            "message": (
                "No trained model artifact was found. Train the models with "
                "'python scripts/train_models.py'."
            ),
            "artifacts_dir": str(artifacts_dir()),
            "expected_feature_schema_version": FEATURE_SCHEMA_VERSION,
        }
    state = require_model()
    schema = state.get("schema", {})
    metrics = state.get("metrics", {})
    benchmark = state.get("benchmark", {})
    models = metrics.get("models", {})
    selected = metrics.get("selected_model") or schema.get("selected_model")
    selected_metrics = models.get(selected, {}) if isinstance(models, dict) else {}
    return {
        "available": True,
        "selected_model": selected,
        "ranking": metrics.get("ranking", []),
        "selection_criterion": metrics.get("selection_criterion", ""),
        "n_features": schema.get("n_features"),
        "feature_schema_version": schema.get("feature_schema_version"),
        "trained_at": metrics.get("trained_at"),
        "dataset_records": metrics.get("dataset_records"),
        "dataset_class_counts": metrics.get("dataset_class_counts"),
        "dataset_class_names": metrics.get("dataset_class_names"),
        "environments": metrics.get("environments", {}),
        "seeds": metrics.get("seeds", {}),
        "balancing": metrics.get("balancing", {}),
        "split_summary": metrics.get("split_summary", {}),
        "selected_model_metrics": {
            "train": selected_metrics.get("train_metrics", {}),
            "validation": selected_metrics.get("validation_metrics", {}),
            "test": selected_metrics.get("test_metrics", {}),
            "cross_validation": selected_metrics.get("cv_metrics", {}),
        },
        "all_models": {
            name: {
                "validation": payload.get("validation_metrics", {}),
                "test": payload.get("test_metrics", {}),
                "train_seconds": payload.get("train_seconds"),
                "hyperparameters": payload.get("hyperparameters", {}),
            }
            for name, payload in (models.items() if isinstance(models, dict) else [])
        },
        "training_domain": metrics.get("training_domain"),
        "benchmark_available": bool(benchmark),
        "evaluation_audit": _load_json(artifacts_dir() / "evaluation_audit.json"),
        "fragment_holdout": _load_json(artifacts_dir() / "fragment_holdout_evaluation.json"),
    }


def benchmark_results() -> dict[str, Any]:
    path = artifacts_dir() / "benchmark_results.json"
    payload = _load_json(path)
    if payload is None:
        return {
            "available": False,
            "message": "No benchmark results were found. Run scripts/train_models.py first.",
        }
    payload["available"] = True
    for name, path_value in (
        ("shap_global", artifacts_dir() / "shap_global.json"),
        ("reproducibility", artifacts_dir() / "reproducibility.json"),
        ("evaluation_audit", artifacts_dir() / "evaluation_audit.json"),
        ("fragment_holdout", artifacts_dir() / "fragment_holdout_evaluation.json"),
    ):
        extra = _load_json(path_value)
        if extra:
            payload[name] = extra
    return payload


def shap_global() -> dict[str, Any]:
    payload = _load_json(artifacts_dir() / "shap_global.json")
    if payload is None:
        return {
            "available": False,
            "message": (
                "No SHAP explanation artifact was found. Run scripts/explain_model.py after training."
            ),
        }
    payload["available"] = True
    return payload


def _shap_background(names: list[str]) -> np.ndarray | None:
    """Load the persisted SHAP background sample, if one exists.

    Attribution is computed relative to a background drawn from the training
    distribution. Explaining a point against itself produces exact zeros, so this
    must never fall back to the prediction batch.
    """
    path = artifacts_dir() / "shap_background.npy"
    if not path.exists():
        return None
    try:
        background = np.load(path)
    except Exception:  # pragma: no cover - corrupt artifact
        return None
    if background.ndim != 2 or background.shape[1] != len(names):
        return None
    return background.astype(np.float64)


def predict_sequences(sequences: list[str], explain: bool = False) -> dict[str, Any]:
    """Predict coding potential for a batch of sequences."""
    state = require_model()
    model = state["model"]
    schema = state["schema"]
    names: list[str] = schema["feature_names"]

    rows: list[dict[str, Any]] = []
    matrix = np.zeros((len(sequences), len(names)), dtype=np.float64)
    for index, sequence in enumerate(sequences):
        features = extract_features(sequence)
        if list(features) != names:
            raise QorvexError(
                "Feature schema mismatch between the request and the trained model.",
                {"expected": schema.get("feature_schema_version")},
            )
        matrix[index] = [features[name] for name in names]

    domain = (state["metrics"].get("training_domain") or {})
    length_min = domain.get("length_min")
    length_max = domain.get("length_max")

    probabilities = model.predict_proba(matrix)[:, 1]
    for index, sequence in enumerate(sequences):
        probability = float(probabilities[index])
        length = len(sequence)
        out_of_domain = bool(
            (length_min is not None and length < int(length_min))
            or (length_max is not None and length > int(length_max))
        )
        rows.append(
            {
                "index": index,
                "length": length,
                "probability_coding": round(probability, 6),
                "prediction": "coding" if probability >= 0.5 else "non-coding",
                "confidence": round(max(probability, 1 - probability), 6),
                "model": state["metrics"].get("selected_model"),
                "out_of_domain": out_of_domain,
                "domain_note": (
                    f"Length {length} nt lies outside the training range "
                    f"[{length_min}, {length_max}] nt. This probability is an extrapolation."
                    if out_of_domain
                    else None
                ),
            }
        )
        if explain and index < 10:
            try:
                explanation = explain_single(
                    model, matrix[index], names, background=_shap_background(names)
                )
                # Flatten to the client contract: {feature, shap, value}[].
                top = (
                    explanation.get("top_contributions")
                    or explanation.get("contributions")
                    or []
                )[:12]
                rows[-1]["top_features"] = [
                    {
                        "feature": item.get("feature"),
                        "shap": float(item.get("shap", 0.0)),
                        "value": float(item.get("value", 0.0)),
                    }
                    for item in top
                ]
                rows[-1]["base_value"] = explanation.get("base_value")
                rows[-1]["explainer"] = explanation.get("explainer") or "shap"
                rows[-1]["explanation_caveat"] = explanation.get("caveat")
            except Exception as exc:  # pragma: no cover - SHAP is best-effort
                rows[-1]["explanation"] = {
                    "available": False,
                    "reason": f"SHAP explanation failed: {type(exc).__name__}: {exc}",
                }

    return {
        "predictions": rows,
        "model": state["metrics"].get("selected_model"),
        "feature_schema_version": schema.get("feature_schema_version"),
        "probability_threshold": 0.5,
        "disclaimer": (
            "Predicted probabilities are statistical outputs of the trained model. They do "
            "not prove that a sequence is translated, and they do not establish gene "
            "expression or biological function."
        ),
    }


def predict_features(sequence: str) -> dict[str, Any]:
    """Return the exact feature vector used for a prediction (for transparency)."""
    state = require_model()
    names: list[str] = state["schema"]["feature_names"]
    features = extract_features(sequence)
    return {
        "features": {name: features[name] for name in names},
        "n_features": len(names),
        "feature_schema_version": state["schema"].get("feature_schema_version"),
    }


__all__ = [
    "artifacts_dir",
    "benchmark_results",
    "load_model",
    "model_available",
    "model_info",
    "predict_features",
    "predict_sequences",
    "require_model",
    "shap_global",
]
