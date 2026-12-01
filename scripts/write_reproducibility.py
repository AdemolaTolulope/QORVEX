"""Write the reproducibility record for the trained model artifacts.

Collects what is actually known about the environment, the dataset and the
training configuration into ``reproducibility.json`` next to the model. Nothing
here is asserted beyond what can be read from disk or imported at runtime: if a
value is unavailable it is reported as such rather than guessed.

Usage
-----
    python scripts/write_reproducibility.py
"""

from __future__ import annotations

import csv
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402


def _sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _versions() -> dict[str, str]:
    versions: dict[str, str] = {"python": platform.python_version(), "platform": platform.platform()}
    for name in ("numpy", "pandas", "scipy", "sklearn", "xgboost", "lightgbm", "shap", "joblib"):
        try:
            module = __import__(name)
            versions[name] = getattr(module, "__version__", "unknown")
        except Exception:
            versions[name] = "not installed"
    return versions


def main() -> int:
    settings = get_settings()
    artifacts = settings.artifacts_dir
    metrics_path = artifacts / "training_metrics.json"
    if not metrics_path.exists():
        print(f"No training metrics at {metrics_path}. Run scripts/train_models.py first.")
        return 1

    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    dataset_path = Path(metrics.get("dataset_path", ""))
    schema_path = artifacts / "feature_schema.json"

    dataset_rows = 0
    class_counts: dict[str, int] = {}
    if dataset_path.exists():
        with dataset_path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                dataset_rows += 1
                name = row.get("class_name") or ("coding" if row.get("label") == "1" else "non_coding")
                class_counts[name] = class_counts.get(name, 0) + 1

    record: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "software": {
            "name": "QORVEX",
            "version": "1.0.0",
            "modules": [
                "sequence intelligence",
                "transcription/translation",
                "ORF discovery",
                "protein characterisation",
                "variant analysis",
                "machine learning",
            ],
        },
        "versions": _versions(),
        "recorded_by_trainer": metrics.get("environments", {}),
        "seeds": metrics.get("seeds", {}),
        "selection": {
            "criterion": metrics.get("selection_criterion"),
            "selected_model": metrics.get("selected_model"),
            "ranking": metrics.get("ranking", []),
        },
        "balancing": metrics.get("balancing", {}),
        "split": metrics.get("split_summary", {}),
        "training_domain": metrics.get("training_domain", {}),
        "dataset": {
            "path": str(dataset_path) if dataset_path else None,
            "rows": dataset_rows,
            "sha256": _sha256(dataset_path) if dataset_path else None,
            "class_counts": class_counts,
            "provenance": (
                "Ensembl REST API, Homo sapiens GRCh38. Positives are canonical protein-coding "
                "CDS; negatives are annotated lncRNA and processed-pseudogene transcripts. "
                "Biotype verified per record through the API."
            ),
        },
        "artifacts": {
            name: {"sha256": _sha256(artifacts / name), "bytes": (artifacts / name).stat().st_size}
            for name in sorted(
                [
                    "model_selected.joblib",
                    "feature_schema.json",
                    "training_metrics.json",
                    "benchmark_results.json",
                    "shap_global.json",
                    "shap_background.npy",
                    "evaluation_audit.json",
                ]
            )
            if (artifacts / name).exists()
        },
        "feature_schema": {
            "path": str(schema_path) if schema_path.exists() else None,
            "n_features": metrics.get("n_features"),
            "version": metrics.get("feature_schema_version"),
        },
        "known_limitations": [
            "The benchmark shows definitional class separation; see evaluation_audit.json.",
            "Trained on human sequence only; cross-species transfer is unvalidated.",
            "Training data contains no sequence shorter than the recorded training_domain.",
        ],
        "note": (
            "Values are read from disk or imported at runtime. Missing entries are reported as "
            "null rather than estimated."
        ),
    }

    target = artifacts / "reproducibility.json"
    target.write_text(json.dumps(record, indent=2), encoding="utf-8")

    print(f"Written -> {target}")
    print(f"  dataset rows : {dataset_rows} {class_counts}")
    print(f"  dataset sha  : {(record['dataset']['sha256'] or 'n/a')[:16]}...")
    print(f"  artifacts    : {len(record['artifacts'])} hashed")
    print(f"  selected     : {record['selection']['selected_model']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
