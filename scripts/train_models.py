#!/usr/bin/env python
"""Train and benchmark the QORVEX coding-potential models.

Usage
-----
    python scripts/train_models.py \
        --dataset datasets/processed/coding_noncoding_dataset.csv \
        --output backend/app/machine_learning/artifacts \
        --quick

Writes model artifacts, the feature schema, training metrics and the benchmark
JSON. All numbers written are produced by the run; none are hard-coded.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.machine_learning.features.extract import (  # noqa: E402
    FEATURE_SCHEMA_VERSION,
    extract_feature_matrix,
    feature_names,
)
from app.machine_learning.training.trainer import (  # noqa: E402
    SEED,
    build_groups,
    save_artifacts,
    train_and_evaluate,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=ROOT / "datasets" / "processed" / "coding_noncoding_dataset.csv",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "backend" / "app" / "machine_learning" / "artifacts",
    )
    parser.add_argument("--quick", action="store_true", help="smaller ensembles for fast runs")
    parser.add_argument("--cv-folds", type=int, default=4)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument(
        "--models",
        default="",
        help="comma-separated subset of models (default: all available)",
    )
    args = parser.parse_args()

    if not args.dataset.exists():
        print(f"ERROR: dataset not found: {args.dataset}", file=sys.stderr)
        return 1

    frame = pd.read_csv(args.dataset)
    required = {"record_id", "gene_id", "label", "sequence"}
    missing = required - set(frame.columns)
    if missing:
        print(f"ERROR: dataset is missing columns: {sorted(missing)}", file=sys.stderr)
        return 1

    frame = frame.dropna(subset=["sequence", "label"]).reset_index(drop=True)
    frame["label"] = frame["label"].astype(int)
    print(f"Loaded {len(frame)} records ({int(frame['label'].sum())} coding, "
          f"{int((1 - frame['label']).sum())} non-coding)")

    sequences = frame["sequence"].astype(str).tolist()
    gene_ids = frame["gene_id"].astype(str).tolist()
    y = frame["label"].to_numpy(dtype=int)

    print("Extracting features ...")
    started = time.perf_counter()
    X, names = extract_feature_matrix(sequences)
    print(f"Feature matrix: {X.shape} in {time.perf_counter() - started:.1f}s")

    groups = build_groups(sequences, gene_ids)
    print(f"Homology-aware groups: {len(np.unique(groups))} for {len(sequences)} records")

    model_names = [name for name in args.models.split(",") if name] or None
    print("Training models ...")
    output = train_and_evaluate(
        X,
        y,
        groups,
        names,
        model_names=model_names,
        cv_folds=args.cv_folds,
        quick=args.quick,
        seed=args.seed,
        progress=lambda message: print(f"  {message}"),
    )

    extra = {
        "dataset_path": str(args.dataset),
        "dataset_records": int(len(frame)),
        "dataset_class_counts": {
            "coding": int(y.sum()),
            "non_coding": int((1 - y).sum()),
        },
        "dataset_class_names": (
            frame.groupby("class_name").size().to_dict() if "class_name" in frame else {}
        ),
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
    }

    # Record the training domain. Predictions outside this range are
    # extrapolations and are flagged as such rather than silently scored.
    lengths = frame["sequence"].str.len().to_numpy()
    extra["training_domain"] = {
        "length_min": int(lengths.min()),
        "length_max": int(lengths.max()),
        "length_median": float(np.median(lengths)),
        "length_p05": float(np.percentile(lengths, 5)),
        "length_p95": float(np.percentile(lengths, 95)),
        "note": (
            "Sequences outside [length_min, length_max] were never represented in training. "
            "Probability estimates there are extrapolations and are reported with an "
            "out_of_domain flag."
        ),
    }
    paths = save_artifacts(output, args.output, extra_metrics=extra)

    benchmark = {
        "generated_at": output["trained_at"],
        "selected_model": output["selected_model"],
        "ranking": output["ranking"],
        "selection_criterion": output["selection_criterion"],
        "split_summary": output["split_summary"],
        "environments": output["environments"],
        "seeds": output["seeds"],
        "n_features": output["n_features"],
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "models": {
            name: {
                "train": result.train_metrics,
                "validation": result.validation_metrics,
                "test": result.test_metrics,
                "cross_validation": result.cv_metrics,
                "train_seconds": result.train_seconds,
                "predict_seconds_per_call": result.predict_seconds,
                "milliseconds_per_1000_rows": result.milliseconds_per_1k_rows,
                "hyperparameters": result.hyperparameters,
            }
            for name, result in output["results"].items()
        },
    }
    benchmark_path = args.output / "benchmark_results.json"
    benchmark_path.write_text(json.dumps(benchmark, indent=2), encoding="utf-8")
    paths["benchmark"] = str(benchmark_path)

    print("\n=== Model comparison (validation / test) ===")
    header = f"{'model':22s} {'val PR-AUC':>11s} {'val ROC-AUC':>12s} {'test PR-AUC':>12s} {'test ROC-AUC':>13s} {'test F1':>8s}"
    print(header)
    print("-" * len(header))
    for name in output["ranking"]:
        result = output["results"][name]
        val = result.validation_metrics
        test = result.test_metrics
        print(
            f"{name:22s} {val['pr_auc'] or 0:11.4f} {val['roc_auc'] or 0:12.4f} "
            f"{test['pr_auc'] or 0:12.4f} {test['roc_auc'] or 0:13.4f} {test['f1']:8.4f}"
        )
    print(f"\nSelected model: {output['selected_model']}")
    print("\nArtifacts:")
    for name, path in paths.items():
        print(f"  {name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
