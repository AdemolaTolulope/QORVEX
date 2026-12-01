"""Evaluation audit: quantify circularity in the coding-potential benchmark.

This script exists because a perfect score is not evidence of a good model. It
asks a specific falsifiable question:

    Can the label be recovered from a single definitional statistic?

The coding class is, by construction, Ensembl canonical CDS — one uninterrupted
open reading frame spanning essentially the whole record. The negative class is
annotated lncRNA / processed-pseudogene transcript sequence, which has no such
single long ORF. If ``longest_orf_nt / length`` separates the classes with no
overlap, then the benchmark is partly definitional and any model that can learn
that ratio will score perfectly without learning anything transferable.

The audit writes ``evaluation_audit.json`` next to the model artifacts so the
finding travels with the model into the API and the interface, rather than
living only in a notebook.

Usage
-----
    python scripts/audit_models.py
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.machine_learning.features.extract import FEATURE_SCHEMA_VERSION, extract_features  # noqa: E402


def load_dataset(path: Path) -> tuple[list[str], np.ndarray, np.ndarray, list[str]]:
    """Return sequences, labels, lengths and class names."""
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    sequences = [row["sequence"].upper() for row in rows]
    labels = np.array([int(row["label"]) for row in rows], dtype=int)
    lengths = np.array([len(sequence) for sequence in sequences], dtype=int)
    class_names = [row.get("class_name") or ("coding" if row["label"] == "1" else "non_coding") for row in rows]
    return sequences, labels, lengths, class_names


def longest_orf_fraction(sequence: str, features: dict[str, float]) -> float:
    """ORF coverage: the longest single ORF divided by record length."""
    longest = float(features.get("longest_orf_nt", 0.0))
    return longest / max(1, len(sequence))


def describe(values: np.ndarray) -> dict[str, float]:
    return {
        "min": round(float(np.min(values)), 4),
        "q1": round(float(np.percentile(values, 25)), 4),
        "median": round(float(np.median(values)), 4),
        "q3": round(float(np.percentile(values, 75)), 4),
        "max": round(float(np.max(values)), 4),
    }


def best_threshold_rule(values: np.ndarray, labels: np.ndarray) -> dict[str, Any]:
    """Find the single cut-point on ORF coverage that maximises accuracy."""
    candidates = np.unique(np.round(values, 4))
    best: dict[str, Any] = {"threshold": None, "accuracy": 0.0}
    for threshold in candidates:
        predicted = (values >= threshold).astype(int)
        accuracy = float(np.mean(predicted == labels))
        if accuracy > best["accuracy"]:
            best = {"threshold": float(threshold), "accuracy": accuracy}
    return best


def fragment_evaluation(
    sequences: list[str],
    labels: np.ndarray,
    window: int = 300,
    min_fragment: int = 200,
    seed: int = 20251201,
) -> dict[str, Any]:
    """Score fixed-length fragments as a harder, less definitional test.

    Whole CDS records are definitionally single-ORF. A 300-nt interior window is
    still usually in-frame stop-free, so this does not fully remove the
    definitional signal — it measures how the model degrades when the record
    boundary cue is destroyed, and is reported with that caveat.
    """
    from app.machine_learning.training.trainer import compute_metrics
    from app.services import ml_service

    if not ml_service.model_available():
        return {"available": False, "message": "No trained model artifact found."}

    rng = np.random.default_rng(seed)
    fragments: list[str] = []
    fragment_labels: list[int] = []
    for sequence, label in zip(sequences, labels):
        if len(sequence) < min_fragment:
            continue
        starts = list(range(0, max(1, len(sequence) - window + 1), window))
        if not starts:
            continue
        for start in starts:
            fragment = sequence[start : start + window]
            if len(fragment) >= min_fragment:
                fragments.append(fragment)
                fragment_labels.append(int(label))

    if not fragments:
        return {"available": False, "message": "No fragments long enough to evaluate."}

    result = ml_service.predict_sequences(fragments, explain=False)
    probabilities = np.array([item["probability_coding"] for item in result["predictions"]], dtype=float)
    y_true = np.array(fragment_labels, dtype=int)
    threshold = float(result.get("probability_threshold", 0.5))
    y_pred = (probabilities >= threshold).astype(int)

    if len(np.unique(y_true)) < 2:
        return {"available": False, "message": "Fragments contain a single class."}

    metrics = compute_metrics(y_true, y_pred, probabilities)
    metrics.update(
        {
            "window_nt": window,
            "fragments": len(fragments),
            "records_used": int(len(set(range(len(fragments))))),
            "caveat": (
                f"Fixed {window}-nt windows destroy the whole-record boundary cue, but CDS windows "
                "remain largely in-frame stop-free, so residual definitional signal remains. These "
                "numbers are a stress test, not a field-validated performance estimate."
            ),
        }
    )
    return {"available": True, **metrics}


def main() -> int:
    settings = get_settings()
    dataset_path = settings.datasets_dir / "processed" / "coding_noncoding_dataset.csv"
    if not dataset_path.exists():
        print(f"Dataset not found at {dataset_path}. Run scripts/acquire_dataset.py first.")
        return 1

    sequences, labels, lengths, class_names = load_dataset(dataset_path)
    print(f"Loaded {len(sequences)} records from {dataset_path.name}")

    features = [extract_features(sequence) for sequence in sequences]
    coverage = np.array([longest_orf_fraction(s, f) for s, f in zip(sequences, features)], dtype=float)

    coding = coverage[labels == 1]
    non_coding = coverage[labels == 0]

    overlap_low = float(np.max(non_coding)) if len(non_coding) else None
    overlap_high = float(np.min(coding)) if len(coding) else None
    gap = (overlap_high - overlap_low) if (overlap_low is not None and overlap_high is not None) else None

    rule = best_threshold_rule(coverage, labels)

    # Length balance, because length is a classic shortcut feature.
    coding_lengths = lengths[labels == 1]
    non_coding_lengths = lengths[labels == 0]

    audit: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_path": str(dataset_path),
        "records": int(len(sequences)),
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "question": (
            "Can the label be recovered from a single definitional statistic, independent of any "
            "learned model?"
        ),
        "probe": {
            "name": "orf_coverage",
            "definition": "longest_orf_nt / record_length",
            "coding": describe(coding),
            "non_coding": describe(non_coding),
            "max_non_coding": round(overlap_low, 4) if overlap_low is not None else None,
            "min_coding": round(overlap_high, 4) if overlap_high is not None else None,
            "separation_gap": round(gap, 4) if gap is not None else None,
            "perfectly_separable": bool(gap is not None and gap > 0),
        },
        "trivial_baseline": {
            "rule": f"predict coding if orf_coverage >= {rule['threshold']}",
            "accuracy": round(rule["accuracy"], 4),
            "note": (
                "A single-threshold rule on one derived statistic reproduces the label. Any model "
                "reaching comparable accuracy on this dataset has not necessarily learned more than "
                "this ratio."
            ),
        },
        "length_balance": {
            "coding": describe(coding_lengths.astype(float)),
            "non_coding": describe(non_coding_lengths.astype(float)),
            "relative_median_difference": round(
                float(
                    abs(np.median(coding_lengths) - np.median(non_coding_lengths))
                    / max(1.0, np.median(coding_lengths))
                ),
                4,
            ),
            "note": (
                "Lengths overlap substantially between classes, so length alone is not the driver; "
                "ORF coverage is."
            ),
        },
        "interpretation": {
            "verdict": (
                "definitional_separation"
                if gap is not None and gap > 0.05
                else "partial_or_no_separation"
            ),
            "explanation": (
                "Ensembl canonical CDS records are constructed as a single uninterrupted open "
                "reading frame, so they span essentially the whole record by definition. Annotated "
                "lncRNA and processed-pseudogene transcripts lack such a frame. The classification "
                "task therefore partly restates how the training data was built rather than "
                "estimating biological coding potential de novo."
            ),
            "consequences": [
                "Perfect held-out metrics on this dataset must not be read as field performance.",
                "The model is a reliable ORF-coverage-based discriminator for annotation-grade input.",
                "Applying it to unannotated, divergent, or fragmented sequence is outside the "
                "conditions the benchmark covers, and no accuracy claim transfers there.",
                "A defensible coding-potential benchmark requires sequences where ORF structure is "
                "not definitional, e.g. unannotated genomic windows with independent experimental "
                "evidence (Ribo-seq, proteomics, mass spectrometry).",
            ],
        },
    }

    print("Fragment-level stress test ...")
    audit["fragment_stress_test"] = fragment_evaluation(sequences, labels)

    artifacts_dir = settings.artifacts_dir
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    target = artifacts_dir / "evaluation_audit.json"
    target.write_text(json.dumps(audit, indent=2), encoding="utf-8")

    print()
    print("=== EVALUATION AUDIT ===")
    print(f"probe               : {audit['probe']['definition']}")
    print(f"coding  coverage    : {audit['probe']['coding']}")
    print(f"non-coding coverage : {audit['probe']['non_coding']}")
    print(f"separation gap      : {audit['probe']['separation_gap']}")
    print(f"perfectly separable : {audit['probe']['perfectly_separable']}")
    print(f"trivial rule        : {audit['trivial_baseline']['rule']}")
    print(f"trivial accuracy    : {audit['trivial_baseline']['accuracy']}")
    if audit["fragment_stress_test"].get("available"):
        fragment = audit["fragment_stress_test"]
        print(
            f"fragment stress     : n={fragment['fragments']} "
            f"PR-AUC={fragment['pr_auc']:.4f} ROC-AUC={fragment['roc_auc']:.4f} F1={fragment['f1']:.4f}"
        )
    print(f"verdict             : {audit['interpretation']['verdict']}")
    print(f"\nWritten -> {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
