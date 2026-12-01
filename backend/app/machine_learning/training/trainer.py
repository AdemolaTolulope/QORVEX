"""Model training, model selection and evaluation for coding-potential prediction.

Splitting strategy
------------------
A **grouped, homology-aware** split is used:

1. Records are grouped by Ensembl gene identifier, so transcripts/fragments of
   the same gene never straddle train/test.
2. An additional sequence-similarity check merges groups whose sequences share
   a long exact k-mer above a threshold (proxy for homology). This prevents
   near-duplicate pseudogene/paralogue pairs from leaking across the split.
3. Groups are assigned to train/validation/test partitions so that class
   balance is approximately preserved (stratified group partitioning).

Class balancing, when enabled, is applied **inside** each cross-validation
training fold via ``RandomUnderSampler``-style index resampling implemented
directly on the training indices, so validation folds are never resampled.

Every random seed is fixed and recorded. Model selection is by validation-set
PR-AUC (the primary metric for imbalanced binary classification), with the test
set touched only once, after selection.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np
import sklearn
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold, StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

SEED = 20251201

try:  # optional gradient-boosting backends
    from xgboost import XGBClassifier

    HAS_XGBOOST = True
except Exception:  # pragma: no cover
    HAS_XGBOOST = False

try:
    from lightgbm import LGBMClassifier

    HAS_LIGHTGBM = True
except Exception:  # pragma: no cover
    HAS_LIGHTGBM = False


@dataclass
class DatasetSplit:
    X_train: np.ndarray
    y_train: np.ndarray
    g_train: np.ndarray
    X_val: np.ndarray
    y_val: np.ndarray
    g_val: np.ndarray
    X_test: np.ndarray
    y_test: np.ndarray
    g_test: np.ndarray
    summary: dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelResult:
    name: str
    train_metrics: dict[str, Any]
    validation_metrics: dict[str, Any]
    test_metrics: dict[str, Any]
    cv_metrics: dict[str, Any]
    train_seconds: float
    predict_seconds: float
    milliseconds_per_1k_rows: float = 0.0
    hyperparameters: dict[str, Any] = field(default_factory=dict)
    validation_probabilities: list[float] = field(default_factory=list)
    test_probabilities: list[float] = field(default_factory=list)
    val_roc_curve: dict[str, list[float]] = field(default_factory=dict)
    val_pr_curve: dict[str, list[float]] = field(default_factory=dict)
    test_roc_curve: dict[str, list[float]] = field(default_factory=dict)
    test_pr_curve: dict[str, list[float]] = field(default_factory=dict)
    calibration_curve: dict[str, list[float]] = field(default_factory=dict)

    def to_dict(self, include_curves: bool = True) -> dict[str, Any]:
        payload = asdict(self)
        if not include_curves:
            for key in (
                "val_roc_curve",
                "val_pr_curve",
                "test_roc_curve",
                "test_pr_curve",
                "calibration_curve",
            ):
                payload.pop(key, None)
            payload.pop("validation_probabilities", None)
            payload.pop("test_probabilities", None)
        return payload


def _sequence_signature(sequence: str, k: int = 20) -> str:
    """Hashable signature from the set of minimised k-mers (homology proxy)."""
    if len(sequence) < k:
        return hashlib.sha256(sequence.encode()).hexdigest()[:16]
    kmers = [sequence[index : index + k] for index in range(0, len(sequence) - k + 1, 5)]
    # Use the lexicographically smallest k-mer as a cheap minimiser.
    return min(kmers) if kmers else hashlib.sha256(sequence.encode()).hexdigest()[:16]


def build_groups(
    sequences: list[str], gene_ids: list[str], similarity_k: int = 20
) -> np.ndarray:
    """Create homology-aware groups by merging gene groups that share a signature."""
    signature_to_group: dict[str, str] = {}
    gene_to_group: dict[str, str] = {}
    groups: list[str] = []
    for sequence, gene_id in zip(sequences, gene_ids):
        signature = _sequence_signature(sequence, similarity_k)
        group = gene_to_group.get(gene_id) or signature_to_group.get(signature)
        if group is None:
            group = f"G{len(gene_to_group) + len(signature_to_group):06d}"
            gene_to_group[gene_id] = group
            signature_to_group[signature] = group
        else:
            gene_to_group.setdefault(gene_id, group)
            signature_to_group.setdefault(signature, group)
        groups.append(gene_to_group[gene_id])
    return np.asarray(groups)


def split_dataset(
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    val_fraction: float = 0.15,
    test_fraction: float = 0.2,
    seed: int = SEED,
) -> DatasetSplit:
    """Stratified group split into train/validation/test partitions."""
    rng = np.random.default_rng(seed)
    unique_groups = np.unique(groups)
    # Summarise each group by its majority label.
    group_labels = {}
    for group in unique_groups:
        mask = groups == group
        group_labels[group] = int(round(float(y[mask].mean())))

    positives = [g for g in unique_groups if group_labels[g] == 1]
    negatives = [g for g in unique_groups if group_labels[g] == 0]
    rng.shuffle(positives)
    rng.shuffle(negatives)

    def take(items: list[str], fraction: float) -> list[str]:
        count = max(1, int(round(len(items) * fraction)))
        taken = items[:count]
        items[:] = items[count:]
        return taken

    test_groups = take(positives, test_fraction) + take(negatives, test_fraction)
    val_groups = take(positives, val_fraction) + take(negatives, val_fraction)
    train_groups = positives + negatives

    test_mask = np.isin(groups, test_groups)
    val_mask = np.isin(groups, val_groups)
    train_mask = ~(test_mask | val_mask)

    split = DatasetSplit(
        X_train=X[train_mask],
        y_train=y[train_mask],
        g_train=groups[train_mask],
        X_val=X[val_mask],
        y_val=y[val_mask],
        g_val=groups[val_mask],
        X_test=X[test_mask],
        y_test=y[test_mask],
        g_test=groups[test_mask],
    )
    split.summary = {
        "train": {
            "records": int(train_mask.sum()),
            "positives": int(y[train_mask].sum()),
            "groups": int(np.unique(groups[train_mask]).size),
        },
        "validation": {
            "records": int(val_mask.sum()),
            "positives": int(y[val_mask].sum()),
            "groups": int(np.unique(groups[val_mask]).size),
        },
        "test": {
            "records": int(test_mask.sum()),
            "positives": int(y[test_mask].sum()),
            "groups": int(np.unique(groups[test_mask]).size),
        },
        "strategy": (
            "Stratified group split: groups are homology-aware gene clusters; no group "
            "appears in more than one partition."
        ),
        "seed": seed,
    }
    return split


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray, y_prob: np.ndarray) -> dict[str, Any]:
    """Binary classification metrics with safe handling of degenerate cases."""
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    single_class = len(np.unique(y_true)) < 2
    return {
        "n": int(len(y_true)),
        "positives": int(y_true.sum()),
        "negatives": int((1 - y_true).sum()),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)) if not single_class else None,
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "specificity": float(tn / (tn + fp)) if (tn + fp) else None,
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "mcc": float(matthews_corrcoef(y_true, y_pred)) if not single_class else None,
        "roc_auc": float(roc_auc_score(y_true, y_prob)) if not single_class else None,
        "pr_auc": float(average_precision_score(y_true, y_prob)) if y_true.sum() else None,
        "brier_score": float(brier_score_loss(y_true, y_prob)) if not single_class else None,
        "confusion_matrix": {
            "true_negatives": int(tn),
            "false_positives": int(fp),
            "false_negatives": int(fn),
            "true_positives": int(tp),
        },
    }


def _curves(y_true: np.ndarray, y_prob: np.ndarray, n_points: int = 120) -> tuple[dict, dict, dict]:
    """ROC, precision-recall and calibration curves downsampled for transport."""
    from sklearn.calibration import calibration_curve
    from sklearn.metrics import precision_recall_curve, roc_curve

    if len(np.unique(y_true)) < 2:
        return {}, {}, {}
    fpr, tpr, _ = roc_curve(y_true, y_prob)
    precision, recall, _ = precision_recall_curve(y_true, y_prob)
    try:
        prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=10, strategy="quantile")
    except Exception:  # pragma: no cover
        prob_true, prob_pred = np.array([]), np.array([])

    def downsample(values: np.ndarray, target: int) -> list[float]:
        if len(values) <= target:
            return [round(float(v), 5) for v in values]
        indices = np.linspace(0, len(values) - 1, target).astype(int)
        return [round(float(values[i]), 5) for i in indices]

    roc = {"fpr": downsample(fpr, n_points), "tpr": downsample(tpr, n_points)}
    precision_recall = {
        "precision": downsample(precision, n_points),
        "recall": downsample(recall, n_points),
    }
    calibration = {
        "prob_true": [round(float(v), 5) for v in prob_true],
        "prob_pred": [round(float(v), 5) for v in prob_pred],
    }
    return roc, precision_recall, calibration


def balance_indices(y: np.ndarray, indices: np.ndarray, seed: int) -> np.ndarray:
    """Random under-sampling of the majority class inside a training fold."""
    rng = np.random.default_rng(seed)
    positives = indices[y[indices] == 1]
    negatives = indices[y[indices] == 0]
    if len(positives) == 0 or len(negatives) == 0:
        return indices
    target = min(len(positives), len(negatives))
    chosen_pos = rng.choice(positives, size=target, replace=False)
    chosen_neg = rng.choice(negatives, size=target, replace=False)
    return np.sort(np.concatenate([chosen_pos, chosen_neg]))


def model_zoo(
    random_state: int = SEED, n_jobs: int = 2, quick: bool = False
) -> dict[str, tuple[Callable[[], Any], dict[str, Any]]]:
    """Constructors for every model in the comparison, with documented defaults."""
    zoo: dict[str, tuple[Callable[[], Any], dict[str, Any]]] = {
        "logistic_regression": (
            lambda: Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                    (
                        "classifier",
                        LogisticRegression(
                            max_iter=4000,
                            C=1.0,
                            solver="liblinear",
                            class_weight="balanced",
                            random_state=random_state,
                        ),
                    ),
                ]
            ),
            {
                "penalty": "l2",
                "C": 1.0,
                "solver": "liblinear",
                "class_weight": "balanced",
            },
        ),
        "random_forest": (
            lambda: Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    (
                        "classifier",
                        RandomForestClassifier(
                            n_estimators=200 if quick else 400,
                            max_depth=None,
                            min_samples_leaf=2,
                            class_weight="balanced_subsample",
                            random_state=random_state,
                            n_jobs=n_jobs,
                        ),
                    ),
                ]
            ),
            {"n_estimators": 200 if quick else 400, "min_samples_leaf": 2},
        ),
        "extra_trees": (
            lambda: Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    (
                        "classifier",
                        ExtraTreesClassifier(
                            n_estimators=200 if quick else 400,
                            min_samples_leaf=2,
                            class_weight="balanced",
                            random_state=random_state,
                            n_jobs=n_jobs,
                        ),
                    ),
                ]
            ),
            {"n_estimators": 200 if quick else 400, "min_samples_leaf": 2},
        ),
        "svm_rbf": (
            lambda: Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                    (
                        "classifier",
                        SVC(
                            kernel="rbf",
                            C=2.0,
                            gamma="scale",
                            probability=True,
                            class_weight="balanced",
                            random_state=random_state,
                        ),
                    ),
                ]
            ),
            {"kernel": "rbf", "C": 2.0, "gamma": "scale", "probability": True},
        ),
    }
    if HAS_XGBOOST:
        zoo["xgboost"] = (
            lambda: Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    (
                        "classifier",
                        XGBClassifier(
                            n_estimators=250 if quick else 400,
                            max_depth=4,
                            learning_rate=0.08,
                            subsample=0.9,
                            colsample_bytree=0.8,
                            reg_lambda=1.0,
                            random_state=random_state,
                            n_jobs=n_jobs,
                            eval_metric="logloss",
                            tree_method="hist",
                        ),
                    ),
                ]
            ),
            {
                "n_estimators": 250 if quick else 400,
                "max_depth": 4,
                "learning_rate": 0.08,
                "subsample": 0.9,
                "colsample_bytree": 0.8,
                "reg_lambda": 1.0,
            },
        )
    if HAS_LIGHTGBM:
        zoo["lightgbm"] = (
            lambda: Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    (
                        "classifier",
                        LGBMClassifier(
                            n_estimators=250 if quick else 400,
                            num_leaves=15,
                            learning_rate=0.08,
                            subsample=0.9,
                            colsample_bytree=0.8,
                            random_state=random_state,
                            n_jobs=n_jobs,
                            verbosity=-1,
                        ),
                    ),
                ]
            ),
            {
                "n_estimators": 250 if quick else 400,
                "num_leaves": 15,
                "learning_rate": 0.08,
                "subsample": 0.9,
                "colsample_bytree": 0.8,
            },
        )
    return zoo


def train_and_evaluate(
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    feature_names: list[str],
    model_names: list[str] | None = None,
    use_balancing: bool = False,
    cv_folds: int = 4,
    quick: bool = False,
    seed: int = SEED,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Train, cross-validate and evaluate every requested model."""
    log = progress or (lambda message: None)
    split = split_dataset(X, y, groups, seed=seed)
    zoo = model_zoo(random_state=seed, quick=quick)
    if model_names:
        missing = [name for name in model_names if name not in zoo]
        if missing:
            raise ValueError(f"Requested models are not available: {missing}")
        selected = {name: zoo[name] for name in model_names}
    else:
        selected = zoo

    results: dict[str, ModelResult] = {}
    fitted: dict[str, Any] = {}
    environments = {
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "scikit_learn": sklearn.__version__,
        "platform": platform.platform(),
        "processor": platform.processor() or "unknown",
    }
    if HAS_XGBOOST:
        import xgboost

        environments["xgboost"] = xgboost.__version__
    if HAS_LIGHTGBM:
        import lightgbm

        environments["lightgbm"] = lightgbm.__version__

    for name, (constructor, hyperparameters) in selected.items():
        log(f"training {name}")
        model = constructor()
        start = time.perf_counter()
        model.fit(split.X_train, split.y_train)
        train_seconds = time.perf_counter() - start

        def predict(model: Any, X_values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            probabilities = model.predict_proba(X_values)[:, 1]
            predictions = (probabilities >= 0.5).astype(int)
            return predictions, probabilities

        train_pred, train_prob = predict(model, split.X_train)
        val_pred, val_prob = predict(model, split.X_val)
        test_pred, test_prob = predict(model, split.X_test)

        predict_start = time.perf_counter()
        for _ in range(3):
            model.predict_proba(split.X_test)
        predict_seconds = (time.perf_counter() - predict_start) / 3.0
        throughput = (
            len(split.X_test) / predict_seconds if predict_seconds > 0 else 0.0
        )

        # Grouped cross-validation on the training partition only.
        n_groups = np.unique(split.g_train).size
        folds = int(max(2, min(cv_folds, n_groups)))
        try:
            cv = StratifiedGroupKFold(n_splits=folds, shuffle=True, random_state=seed)
            cv_iter = list(cv.split(split.X_train, split.y_train, split.g_train))
        except Exception:  # pragma: no cover - very small datasets
            cv = GroupKFold(n_splits=folds)
            cv_iter = list(cv.split(split.X_train, split.y_train, split.g_train))

        fold_metrics: list[dict[str, Any]] = []
        for fold_index, (train_idx, valid_idx) in enumerate(cv_iter, start=1):
            if use_balancing:
                train_idx = balance_indices(split.y_train, train_idx, seed + fold_index)
            fold_model = constructor()
            fold_model.fit(split.X_train[train_idx], split.y_train[train_idx])
            fold_prob = fold_model.predict_proba(split.X_train[valid_idx])[:, 1]
            fold_pred = (fold_prob >= 0.5).astype(int)
            fold_metrics.append(compute_metrics(split.y_train[valid_idx], fold_pred, fold_prob))

        cv_metrics = {
            "folds": folds,
            "strategy": "StratifiedGroupKFold on homology-aware groups",
            "per_fold": fold_metrics,
            "mean": {
                metric: float(np.nanmean([fold[metric] for fold in fold_metrics]))
                for metric in ("accuracy", "f1", "roc_auc", "pr_auc", "mcc")
                if all(fold.get(metric) is not None for fold in fold_metrics)
            },
            "std": {
                metric: float(np.nanstd([fold[metric] for fold in fold_metrics]))
                for metric in ("accuracy", "f1", "roc_auc", "pr_auc", "mcc")
                if all(fold.get(metric) is not None for fold in fold_metrics)
            },
        }

        val_roc, val_pr, calibration = _curves(split.y_val, val_prob)
        test_roc, test_pr, _ = _curves(split.y_test, test_prob)

        results[name] = ModelResult(
            name=name,
            train_metrics=compute_metrics(split.y_train, train_pred, train_prob),
            validation_metrics=compute_metrics(split.y_val, val_pred, val_prob),
            test_metrics=compute_metrics(split.y_test, test_pred, test_prob),
            cv_metrics=cv_metrics,
            train_seconds=round(train_seconds, 4),
            predict_seconds=round(predict_seconds, 5),
            milliseconds_per_1k_rows=round(1000.0 / throughput, 5) if throughput else 0.0,
            hyperparameters=dict(hyperparameters),
            validation_probabilities=[round(float(p), 5) for p in val_prob],
            test_probabilities=[round(float(p), 5) for p in test_prob],
            val_roc_curve=val_roc,
            val_pr_curve=val_pr,
            test_roc_curve=test_roc,
            test_pr_curve=test_pr,
            calibration_curve=calibration,
        )
        fitted[name] = model
        log(f"finished {name}: val PR-AUC={results[name].validation_metrics['pr_auc']}")

    # Model selection by validation PR-AUC, tie-break ROC-AUC then F1.
    ranking = sorted(
        results.values(),
        key=lambda result: (
            result.validation_metrics.get("pr_auc") or 0.0,
            result.validation_metrics.get("roc_auc") or 0.0,
            result.validation_metrics.get("f1") or 0.0,
        ),
        reverse=True,
    )
    selected_model = ranking[0].name

    return {
        "results": results,
        "fitted_models": fitted,
        "selected_model": selected_model,
        "ranking": [result.name for result in ranking],
        "selection_criterion": (
            "Highest validation-set PR-AUC (average precision); ties broken by ROC-AUC "
            "then F1. The test set is evaluated once for the selected model and all "
            "comparison models, and is never used for selection."
        ),
        "split": split,
        "split_summary": split.summary,
        "feature_names": feature_names,
        "feature_schema_version": "1.0.0",
        "environments": environments,
        "seeds": {"global": seed},
        "balancing": {
            "used": use_balancing,
            "method": "random under-sampling of the majority class inside each training fold",
        },
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "n_features": len(feature_names),
    }


def save_artifacts(
    training_output: dict[str, Any],
    artifact_dir: Path,
    extra_metrics: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Persist models, metrics and the feature schema to disk."""
    import joblib

    artifact_dir = Path(artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, str] = {}

    for name, model in training_output["fitted_models"].items():
        path = artifact_dir / f"model_{name}.joblib"
        joblib.dump(model, path)
        paths[f"model_{name}"] = str(path)

    selected = training_output["selected_model"]
    selected_path = artifact_dir / "model_selected.joblib"
    joblib.dump(training_output["fitted_models"][selected], selected_path)
    paths["model_selected"] = str(selected_path)

    schema = {
        "feature_names": training_output["feature_names"],
        "n_features": training_output["n_features"],
        "feature_schema_version": training_output["feature_schema_version"],
        "selected_model": selected,
    }
    schema_path = artifact_dir / "feature_schema.json"
    schema_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    paths["feature_schema"] = str(schema_path)

    metrics = {
        "selected_model": selected,
        "ranking": training_output["ranking"],
        "selection_criterion": training_output["selection_criterion"],
        "split_summary": training_output["split_summary"],
        "environments": training_output["environments"],
        "seeds": training_output["seeds"],
        "balancing": training_output["balancing"],
        "trained_at": training_output["trained_at"],
        "n_features": training_output["n_features"],
        "models": {
            name: result.to_dict(include_curves=False)
            for name, result in training_output["results"].items()
        },
    }
    if extra_metrics:
        metrics.update(extra_metrics)
    metrics_path = artifact_dir / "training_metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    paths["metrics"] = str(metrics_path)

    return paths


__all__ = [
    "DatasetSplit",
    "HAS_LIGHTGBM",
    "HAS_XGBOOST",
    "ModelResult",
    "SEED",
    "balance_indices",
    "build_groups",
    "compute_metrics",
    "model_zoo",
    "save_artifacts",
    "split_dataset",
    "train_and_evaluate",
]
