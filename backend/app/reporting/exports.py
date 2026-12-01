"""Machine-readable exports: CSV tables, FASTA sequences and a ZIP bundle.

Each export is a *separate* dataset with its own columns and types rather than a
dumped copy of a report. Numeric columns stay numeric, identifiers stay strings,
and every table records the parameters used to produce it.
"""

from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


def _write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str] | None = None) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return str(path)
    fieldnames = columns or list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return str(path)


def sequence_metadata_rows(sequence: dict[str, Any], analysis: dict[str, Any] | None) -> list[dict[str, Any]]:
    validation = sequence.get("validation") or {}
    counts = (analysis or {}).get("counts") or {}
    composition = (analysis or {}).get("composition") or {}
    return [
        {
            "sequence_id": sequence.get("record_id") or sequence.get("id"),
            "description": sequence.get("description", ""),
            "length": validation.get("length", sequence.get("length")),
            "molecule_type": validation.get("molecule_type", sequence.get("molecule_type", "")),
            "gc_content_percent": (analysis or {}).get("gc_content"),
            "at_content_percent": (analysis or {}).get("at_content"),
            "gc_skew": (analysis or {}).get("gc_skew"),
            "at_skew": (analysis or {}).get("at_skew"),
            "count_A": counts.get("A"),
            "count_C": counts.get("C"),
            "count_G": counts.get("G"),
            "count_T": counts.get("T"),
            "count_N": counts.get("N"),
            "freq_A": composition.get("A"),
            "freq_C": composition.get("C"),
            "freq_G": composition.get("G"),
            "freq_T": composition.get("T"),
            "invalid_characters": json.dumps(validation.get("invalid_characters", {})),
            "ambiguous_counts": json.dumps(validation.get("ambiguous_counts", {})),
            "sha256": sequence.get("sha256", ""),
        }
    ]


def orf_rows(orf_result: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for orf in orf_result.get("orfs", []):
        rows.append(
            {
                "orf_id": orf["orf_id"],
                "rank": orf["rank"],
                "strand": orf["strand"],
                "frame": orf["frame"],
                "start_1based": orf["start"] + 1,
                "end_1based": orf["end"],
                "length_nt": orf["length_nt"],
                "coding_length_nt": orf["coding_length_nt"],
                "protein_length_aa": orf["protein_length"],
                "orf_type": orf["orf_type"],
                "is_complete": orf["is_complete"],
                "start_codon": orf.get("start_codon") or "",
                "stop_codon": orf.get("stop_codon") or "",
                "gc_content_percent": orf["gc_content"],
                "ambiguous_bases": orf["ambiguous_bases"],
                "score": orf["score"],
                "score_length": orf["score_components"]["length"],
                "score_start": orf["score_components"]["start_codon"],
                "score_completeness": orf["score_components"]["completeness"],
                "score_unambiguous": orf["score_components"]["unambiguous"],
                "is_nested": orf["is_nested"],
                "nested_in_frame": orf.get("nested_in_frame", False),
                "parent_orf_id": orf.get("parent_orf_id") or "",
                "nested_count": orf.get("nested_count", 0),
                "overlap_count": len(orf.get("overlaps", [])),
                "max_overlap_fraction": orf.get("max_overlap_fraction", 0.0),
                "protein_sequence": orf["protein"],
                "nucleotide_sequence": orf["nucleotide_sequence"],
            }
        )
    return rows


def protein_rows(protein: dict[str, Any]) -> list[dict[str, Any]]:
    if not protein or not protein.get("length"):
        return []
    extinction = protein.get("extinction_coefficient", {})
    charged = protein.get("charged_composition", {})
    classes = protein.get("residue_classes", {})
    propensity = protein.get("secondary_structure_propensity", {})
    validation = protein.get("biopython_validation", {})
    return [
        {
            "protein_length_aa": protein["length"],
            "molecular_weight_da": protein.get("molecular_weight_da"),
            "monoisotopic_mass_da": protein.get("monoisotopic_mass_da"),
            "isoelectric_point": protein.get("isoelectric_point"),
            "instability_index": protein.get("instability_index"),
            "instability_interpretation": protein.get("instability_interpretation", ""),
            "gravy": protein.get("gravy"),
            "aromaticity": protein.get("aromaticity"),
            "aliphatic_index": protein.get("aliphatic_index"),
            "extinction_reduced_m_per_cm": extinction.get("reduced_m_per_cm"),
            "extinction_oxidized_m_per_cm": extinction.get("oxidized_m_per_cm"),
            "tryptophan_count": extinction.get("tryptophan"),
            "tyrosine_count": extinction.get("tyrosine"),
            "cysteine_count": extinction.get("cysteine"),
            "net_charge_ph7_4": charged.get("net_charge_ph7_4"),
            "positive_residues": charged.get("positive_residues"),
            "negative_residues": charged.get("negative_residues"),
            "hydrophobic_fraction": classes.get("hydrophobic"),
            "polar_fraction": classes.get("polar"),
            "charged_fraction": classes.get("charged"),
            "helix_propensity": propensity.get("helix"),
            "turn_propensity": propensity.get("turn"),
            "sheet_propensity": propensity.get("sheet"),
            "biopython_mw_abs_diff": (validation.get("absolute_difference") or {}).get("molecular_weight_da"),
            "biopython_pi_abs_diff": (validation.get("absolute_difference") or {}).get("isoelectric_point"),
            "biopython_instability_abs_diff": (validation.get("absolute_difference") or {}).get("instability_index"),
            "sequence": protein.get("sequence", ""),
        }
    ]


def variant_rows(variant_result: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for variant in variant_result.get("variants", []):
        rows.append(
            {
                "variant_id": variant["variant_id"],
                "variant_type": variant["variant_type"],
                "position_0based": variant["position"],
                "position_1based": variant.get("display_position"),
                "ref_allele": variant["ref"],
                "alt_allele": variant["alt"],
                "ref_length": variant["length"],
                "consequence": variant.get("consequence", ""),
                "location": variant.get("location", ""),
                "hgvs_genomic": variant.get("hgvs_genomic", ""),
                "hgvs_coding": variant.get("hgvs_coding", ""),
                "protein_notation": variant.get("protein_notation") or "",
                "ref_codon": variant.get("ref_codon") or "",
                "alt_codon": variant.get("alt_codon") or "",
                "ref_amino_acid": variant.get("ref_aa") or "",
                "alt_amino_acid": variant.get("alt_aa") or "",
                "protein_position": variant.get("protein_position"),
                "grantham_distance": variant.get("grantham_distance"),
                "premature_stop": variant.get("premature_stop", False),
                "premature_stop_position": variant.get("premature_stop_position"),
                "boundary_spanning": variant.get("boundary_spanning", False),
            }
        )
    return rows


def feature_rows(sequence: str, features: dict[str, float], label: Any = None) -> list[dict[str, Any]]:
    row: dict[str, Any] = {"feature": None}  # placeholder to satisfy typing
    row = {}
    if label is not None:
        row["label"] = label
    row.update({name: value for name, value in features.items()})
    return [row]


def benchmark_rows(benchmark: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for name, payload in (benchmark.get("models") or {}).items():
        test = payload.get("test", {})
        train = payload.get("train", {})
        validation = payload.get("validation", {})
        cv = payload.get("cross_validation", {})
        rows.append(
            {
                "model": name,
                "train_accuracy": train.get("accuracy"),
                "train_f1": train.get("f1"),
                "train_roc_auc": train.get("roc_auc"),
                "train_pr_auc": train.get("pr_auc"),
                "validation_accuracy": validation.get("accuracy"),
                "validation_precision": validation.get("precision"),
                "validation_recall": validation.get("recall"),
                "validation_specificity": validation.get("specificity"),
                "validation_f1": validation.get("f1"),
                "validation_mcc": validation.get("mcc"),
                "validation_roc_auc": validation.get("roc_auc"),
                "validation_pr_auc": validation.get("pr_auc"),
                "validation_brier": validation.get("brier_score"),
                "test_accuracy": test.get("accuracy"),
                "test_precision": test.get("precision"),
                "test_recall": test.get("recall"),
                "test_specificity": test.get("specificity"),
                "test_f1": test.get("f1"),
                "test_mcc": test.get("mcc"),
                "test_roc_auc": test.get("roc_auc"),
                "test_pr_auc": test.get("pr_auc"),
                "test_brier": test.get("brier_score"),
                "cv_mean_pr_auc": (cv.get("mean") or {}).get("pr_auc"),
                "cv_std_pr_auc": (cv.get("std") or {}).get("pr_auc"),
                "cv_folds": cv.get("folds"),
                "train_seconds": payload.get("train_seconds"),
                "milliseconds_per_1000_rows": payload.get("milliseconds_per_1000_rows"),
            }
        )
    return rows


def shap_rows(shap: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "rank": index + 1,
            "feature": item["feature"],
            "mean_abs_shap": item["mean_abs_shap"],
            "mean_shap": item["mean_shap"],
        }
        for index, item in enumerate(shap.get("global_importance", []))
    ]


def write_exports(
    output_dir: Path,
    *,
    sequence: dict[str, Any] | None = None,
    sequence_analysis: dict[str, Any] | None = None,
    orf_result: dict[str, Any] | None = None,
    protein: dict[str, Any] | None = None,
    variant_result: dict[str, Any] | None = None,
    benchmark: dict[str, Any] | None = None,
    shap: dict[str, Any] | None = None,
    predictions: list[dict[str, Any]] | None = None,
    features: dict[str, float] | None = None,
    label: Any = None,
) -> dict[str, str]:
    """Write every available table as CSV plus FASTA and a ZIP bundle."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, str] = {}
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    if sequence:
        written["sequence_metadata"] = _write_csv(
            output_dir / "sequence_metadata.csv",
            sequence_metadata_rows(sequence, sequence_analysis),
        )
        # Nucleotide FASTA
        fasta_path = output_dir / "sequence.fasta"
        identifier = sequence.get("record_id") or sequence.get("id") or "sequence"
        content = sequence.get("normalized_sequence") or sequence.get("sequence") or ""
        with fasta_path.open("w", encoding="utf-8") as handle:
            handle.write(f">{identifier} {sequence.get('description', '')}\n")
            for start in range(0, len(content), 70):
                handle.write(content[start : start + 70] + "\n")
        written["sequence_fasta"] = str(fasta_path)

    if orf_result:
        rows = orf_rows(orf_result)
        written["orf_results"] = _write_csv(output_dir / "orf_results.csv", rows)
        nucleotide_path = output_dir / "orfs_nucleotide.fasta"
        protein_path = output_dir / "orfs_protein.fasta"
        with nucleotide_path.open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(
                    f">{row['orf_id']}_frame={row['strand']}{abs(row['frame'])} "
                    f"start={row['start_1based']} end={row['end_1based']} type={row['orf_type']}\n"
                )
                sequence_value = row["nucleotide_sequence"]
                for start in range(0, len(sequence_value), 70):
                    handle.write(sequence_value[start : start + 70] + "\n")
        with protein_path.open("w", encoding="utf-8") as handle:
            for row in rows[:200]:
                handle.write(
                    f">{row['orf_id']}_aa_length={row['protein_length_aa']} score={row['score']}\n"
                )
                value = row["protein_sequence"]
                for start in range(0, len(value), 70):
                    handle.write(value[start : start + 70] + "\n")
        written["orfs_nucleotide_fasta"] = str(nucleotide_path)
        written["orfs_protein_fasta"] = str(protein_path)

    if protein:
        written["protein_properties"] = _write_csv(
            output_dir / "protein_properties.csv", protein_rows(protein)
        )
        composition = protein.get("composition") or {}
        if composition:
            frequency = protein.get("frequency") or {}
            rows = [
                {
                    "amino_acid": amino_acid,
                    "count": count,
                    "frequency": frequency.get(amino_acid),
                    "percent": round(frequency.get(amino_acid, 0.0) * 100, 4),
                }
                for amino_acid, count in composition.items()
            ]
            written["protein_composition"] = _write_csv(
                output_dir / "protein_composition.csv", rows
            )
        profile = protein.get("hydropathy_profile") or []
        if profile:
            written["hydropathy_profile"] = _write_csv(
                output_dir / "protein_hydropathy_profile.csv", profile
            )

    if variant_result:
        written["variant_consequences"] = _write_csv(
            output_dir / "variant_consequences.csv", variant_rows(variant_result)
        )

    if benchmark:
        rows = benchmark_rows(benchmark)
        if rows:
            written["model_benchmark"] = _write_csv(
                output_dir / "model_benchmark_metrics.csv", rows
            )

    if shap:
        rows = shap_rows(shap)
        if rows:
            written["shap_importance"] = _write_csv(
                output_dir / "shap_feature_importance.csv", rows
            )

    if predictions:
        written["model_predictions"] = _write_csv(
            output_dir / "model_predictions.csv",
            [
                {
                    key: value
                    for key, value in prediction.items()
                    if key != "explanation"
                }
                for prediction in predictions
            ],
        )

    if features:
        written["ml_features"] = _write_csv(
            output_dir / "ml_feature_vector.csv",
            feature_rows("", features, label=label),
        )

    # Bundle everything into a single ZIP for download.
    zip_path = output_dir / f"qorvex_export_{timestamp}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, path in written.items():
            archive.write(path, arcname=Path(path).name)
        manifest = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "application": "QORVEX",
            "files": {name: Path(path).name for name, path in written.items()},
            "notes": [
                "Numeric columns are numeric; identifiers are strings.",
                "Coordinates in orf_results.csv are 1-based inclusive on the forward strand.",
                "Variant positions are reported both 0-based and 1-based for clarity.",
            ],
        }
        archive.writestr("manifest.json", json.dumps(manifest, indent=2))
    written["zip_bundle"] = str(zip_path)
    return written


def dataframe_from_csv(path: Path) -> pd.DataFrame:
    """Load an exported CSV with pandas (used by the API download layer)."""
    return pd.read_csv(path)


__all__ = [
    "benchmark_rows",
    "dataframe_from_csv",
    "orf_rows",
    "protein_rows",
    "sequence_metadata_rows",
    "shap_rows",
    "variant_rows",
    "write_exports",
]
