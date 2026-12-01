"""Generate the global SHAP explanation artifact for the selected model.

The model loader looks for ``shap_global.json`` next to the model artifacts. This
script fits nothing: it loads the already-trained selected model, extracts the
feature matrix for the evaluation records, and writes the attribution summary.

Usage
-----
    python scripts/generate_shap.py
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.machine_learning.explainability.shap_explainer import compute_shap_values  # noqa: E402
from app.machine_learning.features.extract import extract_features, feature_names  # noqa: E402


def main() -> int:
    settings = get_settings()
    artifacts = settings.artifacts_dir
    model_path = artifacts / "model_selected.joblib"
    if not model_path.exists():
        print(f"No selected model at {model_path}. Run scripts/train_models.py first.")
        return 1

    dataset_path = settings.datasets_dir / "processed" / "coding_noncoding_dataset.csv"
    if not dataset_path.exists():
        print(f"No dataset at {dataset_path}.")
        return 1

    with dataset_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    names = feature_names()
    print(f"Extracting {len(names)} features for {len(rows)} records ...")
    matrix = np.array(
        [[extract_features(row["sequence"])[name] for name in names] for row in rows],
        dtype=float,
    )

    # Persist a background sample from the training distribution. SHAP values are
    # relative to this reference: explaining a point against itself yields exact
    # zeros, so a genuine background is required for correct attribution.
    rng = np.random.default_rng(20251201)
    background_size = min(80, len(matrix))
    background_idx = rng.choice(len(matrix), size=background_size, replace=False)
    background_path = artifacts / "shap_background.npy"
    np.save(background_path, matrix[np.sort(background_idx)])
    print(f"Saved SHAP background sample: {background_size} rows -> {background_path.name}")

    print("Loading selected model ...")
    model = joblib.load(model_path)
    model_name = type(model).__name__
    if hasattr(model, "named_steps"):
        model_name = type(model.named_steps.get("classifier", model)).__name__

    print(f"Computing SHAP values ({model_name}) ...")
    result = compute_shap_values(model, matrix, names, max_explain=120)

    if not result.get("available"):
        print(f"SHAP unavailable: {result.get('message')}")
        return 1

    result["model"] = model_name
    result["generated_at"] = datetime.now(timezone.utc).isoformat()
    result["dataset_path"] = str(dataset_path)
    result["records"] = len(rows)

    target = artifacts / "shap_global.json"
    target.write_text(json.dumps(result, indent=2), encoding="utf-8")

    print(f"\nexplainer        : {result['explainer']}")
    print(f"samples explained: {result['samples_explained']}")
    print(f"top features     :")
    for item in result["global_importance"][:10]:
        print(f"  {item['feature']:32} mean|SHAP| = {item['mean_abs_shap']:.5f}")
    print(f"\nWritten -> {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
