"""SHAP-based model interpretation for coding-potential predictions.

Interpretation contract
-----------------------
SHAP values decompose a model's output into per-feature contributions *for the
fitted model*. They describe the model, not biology. A large contribution from a
feature such as GC content means the model relies on that feature; it does not
establish that the feature is causal, or that the sequence is coding in vivo.
This caveat is attached to every response produced here.

Two explainer families are used, chosen from the fitted estimator:

* Tree models (Random Forest, Extra Trees, XGBoost, LightGBM) use
  ``shap.TreeExplainer``, which is exact and fast.
* Kernel models (SVM, logistic regression) use ``shap.LinearExplainer`` when the
  estimator is linear, otherwise ``shap.KernelExplainer`` on a bounded
  background sample.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np

try:
    import shap

    HAS_SHAP = True
except Exception:  # pragma: no cover
    HAS_SHAP = False

CAVEAT = (
    "SHAP values describe how the trained model combines features for a given input. "
    "They are not evidence of biological causality, and feature importance does not "
    "imply that a sequence is coding in vivo."
)


def _unwrap(pipeline: Any) -> tuple[Any, Any]:
    """Return ``(preprocessor, estimator)`` from a scikit-learn pipeline."""
    if hasattr(pipeline, "named_steps"):
        steps = pipeline.named_steps
        estimator = steps.get("classifier")
        preprocessors = [value for key, value in steps.items() if key != "classifier"]
        if len(preprocessors) == 1:
            return preprocessors[0], estimator
        if not preprocessors:
            return None, estimator
        from sklearn.pipeline import Pipeline as SkPipeline

        return SkPipeline([(k, v) for k, v in steps.items() if k != "classifier"]), estimator
    return None, pipeline


def _transform(preprocessor: Any, X: np.ndarray) -> np.ndarray:
    return preprocessor.transform(X) if preprocessor is not None else X


def _positive_class_shap(values: Any) -> np.ndarray:
    """Normalise SHAP output to a (n_samples, n_features) array for class 1."""
    if isinstance(values, list):
        # Older SHAP returns [class0, class1] arrays for classifiers.
        return np.asarray(values[1] if len(values) > 1 else values[0])
    values = np.asarray(values)
    if values.ndim == 3:  # (n_samples, n_features, n_classes)
        return values[:, :, -1]
    return values


def compute_shap_values(
    model: Any,
    X: np.ndarray,
    feature_names: list[str],
    background_size: int = 60,
    max_explain: int = 200,
    seed: int = 20251201,
) -> dict[str, Any]:
    """Compute global and per-sample SHAP explanations."""
    if not HAS_SHAP:
        return {
            "available": False,
            "reason": "The shap package is not installed in this environment.",
            "caveat": CAVEAT,
        }
    rng = np.random.default_rng(seed)
    if len(X) > max_explain:
        indices = rng.choice(len(X), size=max_explain, replace=False)
        X = X[np.sort(indices)]

    preprocessor, estimator = _unwrap(model)
    Xt = _transform(preprocessor, X)
    background = Xt[: min(background_size, len(Xt))]

    explainer_name = ""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if hasattr(estimator, "get_booster") or estimator.__class__.__name__ in {
                "RandomForestClassifier",
                "ExtraTreesClassifier",
                "DecisionTreeClassifier",
                "XGBClassifier",
                "LGBMClassifier",
                "GradientBoostingClassifier",
            }:
                explainer = shap.TreeExplainer(estimator)
                raw = explainer.shap_values(Xt)
                explainer_name = "TreeExplainer (exact)"
                # XGBoost/LightGBM return a single matrix; forests may return a list.
                values = _positive_class_shap(raw)
            elif estimator.__class__.__name__ in {"LogisticRegression", "LinearSVC", "SGDClassifier"}:
                explainer = shap.LinearExplainer(estimator, background)
                values = explainer.shap_values(Xt)
                explainer_name = "LinearExplainer"
            else:
                explainer = shap.KernelExplainer(estimator.predict_proba, background)
                raw = explainer.shap_values(Xt[: min(40, len(Xt))], nsamples=120)
                values = _positive_class_shap(raw)
                Xt = Xt[: min(40, len(Xt))]
                explainer_name = "KernelExplainer (model-agnostic, sampled)"
    except Exception as exc:  # pragma: no cover - depends on estimator/shap version
        return {
            "available": False,
            "reason": f"SHAP explanation failed: {type(exc).__name__}: {exc}",
            "caveat": CAVEAT,
        }

    values = np.asarray(values)
    if values.ndim != 2 or values.shape[1] != len(feature_names):
        return {
            "available": False,
            "reason": f"Unexpected SHAP output shape {values.shape}.",
            "caveat": CAVEAT,
        }

    mean_abs = np.abs(values).mean(axis=0)
    order = np.argsort(mean_abs)[::-1]
    global_importance = [
        {
            "feature": feature_names[index],
            "mean_abs_shap": round(float(mean_abs[index]), 6),
            "mean_shap": round(float(values[:, index].mean()), 6),
        }
        for index in order[:40]
    ]

    # Beeswarm-style summary: sampled values per top feature.
    sample_limit = 120
    if values.shape[0] > sample_limit:
        sample_idx = np.sort(rng.choice(values.shape[0], size=sample_limit, replace=False))
    else:
        sample_idx = np.arange(values.shape[0])
    summary = []
    for index in order[:15]:
        summary.append(
            {
                "feature": feature_names[index],
                "shap": [round(float(v), 6) for v in values[sample_idx, index]],
                "value": [round(float(v), 6) for v in Xt[sample_idx, index]],
            }
        )

    # Per-sample explanations (top contributions only, to bound payload size).
    per_sample = []
    for row in range(min(len(values), 40)):
        contributions = sorted(
            (
                {
                    "feature": feature_names[col],
                    "shap": round(float(values[row, col]), 6),
                    "value": round(float(Xt[row, col]), 6),
                }
                for col in range(values.shape[1])
            ),
            key=lambda item: abs(item["shap"]),
            reverse=True,
        )[:12]
        base = (
            float(explainer.expected_value)
            if np.isscalar(explainer.expected_value)
            else float(np.asarray(explainer.expected_value).ravel()[-1])
        )
        per_sample.append(
            {
                "index": int(row),
                "base_value": round(base, 6),
                "contributions": contributions,
            }
        )

    return {
        "available": True,
        "explainer": explainer_name,
        "samples_explained": int(values.shape[0]),
        "n_features": int(values.shape[1]),
        "global_importance": global_importance,
        "summary": summary,
        "per_sample": per_sample,
        "interaction_summary": {
            "top_feature": global_importance[0]["feature"] if global_importance else None,
            "top_feature_share": (
                round(
                    global_importance[0]["mean_abs_shap"]
                    / max(1e-12, float(mean_abs.sum())),
                    4,
                )
                if global_importance
                else None
            ),
        },
        "caveat": CAVEAT,
    }


def explain_single(
    model: Any, feature_vector: np.ndarray, feature_names: list[str], background: np.ndarray | None = None
) -> dict[str, Any]:
    """Explain a single prediction with SHAP contributions."""
    vector = np.asarray(feature_vector, dtype=float).reshape(1, -1)
    # A background drawn from the training distribution is required for meaningful
    # attribution. Falling back to the explained point would make every SHAP value
    # exactly zero, so the degenerate case is reported rather than silently used.
    if background is None or len(background) < 2:
        return {
            "available": False,
            "reason": (
                "No SHAP background sample is available. Attribution requires a reference "
                "distribution; run scripts/generate_shap.py to persist one."
            ),
            "caveat": CAVEAT,
        }
    result = compute_shap_values(
        model, np.vstack([vector, background[: min(60, len(background))]]),
        feature_names, max_explain=10,
    )
    if not result.get("available"):
        return result
    contributions = result["per_sample"][0]["contributions"]
    probability = float(model.predict_proba(vector)[0, 1])
    prediction = int(probability >= 0.5)
    return {
        "available": True,
        "probability": round(probability, 6),
        "prediction": prediction,
        "label": "coding" if prediction else "non-coding",
        "base_value": result["per_sample"][0]["base_value"],
        "top_contributions": contributions,
        "caveat": CAVEAT,
    }


__all__ = ["CAVEAT", "HAS_SHAP", "compute_shap_values", "explain_single"]
