"""Reproducible sequence-derived feature extraction for coding potential.

Leakage controls
----------------
* No feature uses a database identifier, biotype, annotation, gene name or an
  external label. Every feature is computed from the nucleotide string alone.
* Features are deterministic functions of the input, so refitting on the same
  sequence always yields the same vector.
* The feature schema is versioned (:data:`FEATURE_SCHEMA_VERSION`) and stored
  alongside every trained model, so a model can never be scored with a
  mismatched feature vector.

Feature families
----------------
1. Length and composition (length, GC, AT, per-base frequencies).
2. Dinucleotide and trinucleotide frequencies (16 + 64 dimensions).
3. Codon usage summary derived from the six-frame codon profile.
4. ORF statistics from the QORVEX ORF engine (longest ORF, complete ORF count,
   reading-frame strand distribution).
5. Sequence complexity (linguistic complexity, triplet self-similarity,
   entropy, homopolymer runs).
6. Frame statistics (stop-codon density per frame, frame balance), which
   capture the three-base periodicity that distinguishes coding from
   non-coding sequence.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Any

import numpy as np

from app.bioinformatics.orf.detector import ORFConfig, detect_orfs
from app.bioinformatics.sequence.analysis import (
    dust_score,
    linguistic_complexity,
    shannon_entropy_from_counts,
)
from app.bioinformatics.translation.genetic_code import get_genetic_code

FEATURE_SCHEMA_VERSION = "1.0.0"

BASES = "ACGT"
DINUCLEOTIDES = [a + b for a in BASES for b in BASES]
TRINUCLEOTIDES = [a + b + c for a in BASES for b in BASES for c in BASES]
AMINO_ACIDS = "ACDEFGHIKLMNPQRSTVWY"

STOP_CODONS = ("TAA", "TAG", "TGA")
START_CODONS = ("ATG",)


def _safe_div(numerator: float, denominator: float) -> float:
    return float(numerator) / float(denominator) if denominator else 0.0


def feature_names() -> list[str]:
    """Return the ordered feature names of the current schema."""
    names: list[str] = []
    names += ["length", "log_length", "gc_content", "at_content", "gc_skew", "at_skew"]
    names += [f"base_freq_{base.lower()}" for base in BASES]
    names += [f"dinuc_{d.lower()}" for d in DINUCLEOTIDES]
    names += [f"trinuc_{t.lower()}" for t in TRINUCLEOTIDES]
    names += [
        "codon_stop_fraction",
        "codon_start_fraction",
        "codon_distinct_fraction",
        "amino_acid_entropy",
        "amino_acid_distinct_fraction",
    ]
    names += [
        "longest_orf_nt",
        "longest_orf_aa",
        "longest_orf_log_nt",
        "complete_orf_count",
        "complete_orf_fraction",
        "orf_count_per_kb",
        "longest_orf_gc",
        "longest_orf_start_present",
        "longest_orf_has_stop",
        "longest_orf_length_fraction",
        "plus_strand_orf_fraction",
        "orf_score_max",
    ]
    names += [
        "linguistic_complexity",
        "dust_mean",
        "dust_max",
        "nucleotide_entropy",
        "dinucleotide_entropy",
        "homopolymer_max_run",
        "homopolymer_mean_run",
        "n_content",
        "max_kmer_repeat_fraction",
    ]
    names += [
        "frame_stop_density_plus_1",
        "frame_stop_density_plus_2",
        "frame_stop_density_plus_3",
        "frame_stop_density_minus_1",
        "frame_stop_density_minus_2",
        "frame_stop_density_minus_3",
        "frame_stop_asymmetry",
        "plus_minus_stop_ratio",
        "frame_3periodicity_score",
        "gc_position_1",
        "gc_position_2",
        "gc_position_3",
        "gc_position_phase_variance",
        "atg_density",
        "stop_density",
    ]
    return names


def _kmer_frequencies(sequence: str, k: int, vocabulary: list[str]) -> dict[str, float]:
    n = len(sequence) - k + 1
    counts = Counter(sequence[index : index + k] for index in range(max(0, n)))
    total = sum(counts.values())
    return {word: _safe_div(counts.get(word, 0), total) for word in vocabulary}


def _homopolymer_runs(sequence: str) -> list[int]:
    if not sequence:
        return []
    runs: list[int] = []
    current = 1
    for previous, current_base in zip(sequence, sequence[1:]):
        if current_base == previous:
            current += 1
        else:
            runs.append(current)
            current = 1
    runs.append(current)
    return runs


def _max_kmer_repeat_fraction(sequence: str, k: int = 6) -> float:
    if len(sequence) < k:
        return 0.0
    counts = Counter(sequence[index : index + k] for index in range(len(sequence) - k + 1))
    if not counts:
        return 0.0
    return max(counts.values()) / sum(counts.values())


def _frame_features(sequence: str) -> dict[str, float]:
    """Stop-codon density per reading frame and phase-specific GC."""
    length = len(sequence)
    frame_features: dict[str, float] = {}
    for frame in (1, 2, 3):
        offset = frame - 1
        codons = [
            sequence[start : start + 3]
            for start in range(offset, length - 2, 3)
        ]
        stop_count = sum(1 for codon in codons if codon in STOP_CODONS)
        frame_features[f"frame_stop_density_plus_{frame}"] = _safe_div(
            stop_count, len(codons)
        )
        if frame > 1:
            frame_features[f"frame_stop_density_minus_{frame}"] = 0.0
    # Reverse frames are computed on the reverse complement for strand symmetry.
    complement = {"A": "T", "C": "G", "G": "C", "T": "A"}
    reversed_sequence = "".join(complement.get(base, "N") for base in reversed(sequence))
    for frame in (-1, -2, -3):
        offset = (-frame) - 1
        codons = [
            reversed_sequence[start : start + 3]
            for start in range(offset, length - 2, 3)
        ]
        stop_count = sum(1 for codon in codons if codon in STOP_CODONS)
        key = f"frame_stop_density_minus_{-frame}"
        frame_features[key] = _safe_div(stop_count, len(codons))

    plus_densities = [frame_features[f"frame_stop_density_plus_{f}"] for f in (1, 2, 3)]
    minus_densities = [frame_features[f"frame_stop_density_minus_{f}"] for f in (1, 2, 3)]
    frame_features["frame_stop_asymmetry"] = _safe_div(sum(plus_densities), 3.0) - _safe_div(
        sum(minus_densities), 3.0
    )
    frame_features["plus_minus_stop_ratio"] = _safe_div(
        sum(plus_densities) + 1e-9, sum(minus_densities) + 1e-9
    )
    # Coding sequences suppress stops in the coding frame relative to the others.
    mean_density = _safe_div(sum(plus_densities), 3.0) + 1e-9
    frame_features["frame_3periodicity_score"] = (
        max(plus_densities) - min(plus_densities)
    ) / mean_density + max(0.0, mean_density - (1 / 21.0)) * 10.0

    # Phase-specific GC (codon position bias is a hallmark of coding sequence).
    phase_gc: dict[int, float] = {}
    for phase in range(3):
        positions = sequence[phase::3]
        gc = sum(1 for base in positions if base in "GC")
        phase_gc[phase] = _safe_div(gc, len(positions))
    frame_features["gc_position_1"] = phase_gc[0]
    frame_features["gc_position_2"] = phase_gc[1]
    frame_features["gc_position_3"] = phase_gc[2]
    values = [phase_gc[0], phase_gc[1], phase_gc[2]]
    mean = sum(values) / 3.0
    frame_features["gc_position_phase_variance"] = sum((v - mean) ** 2 for v in values) / 3.0

    frame_features["atg_density"] = sequence.count("ATG") / max(1, length)
    frame_features["stop_density"] = sum(sequence.count(c) for c in STOP_CODONS) / max(
        1, length
    )
    return frame_features


def extract_features(sequence: str, include_orf_features: bool = True) -> dict[str, float]:
    """Extract the full, versioned feature vector for one nucleotide sequence."""
    sequence = sequence.upper()
    sequence = "".join(base for base in sequence if base in BASES)
    length = len(sequence)
    if length == 0:
        return {name: 0.0 for name in feature_names()}

    counts = Counter(sequence)
    features: dict[str, float] = {
        "length": float(length),
        "log_length": math.log10(length + 1),
        "gc_content": _safe_div(counts["G"] + counts["C"], length),
        "at_content": _safe_div(counts["A"] + counts["T"], length),
        "gc_skew": _safe_div(counts["G"] - counts["C"], counts["G"] + counts["C"]),
        "at_skew": _safe_div(counts["A"] - counts["T"], counts["A"] + counts["T"]),
    }
    for base in BASES:
        features[f"base_freq_{base.lower()}"] = _safe_div(counts[base], length)
    features.update(_kmer_frequencies(sequence, 2, DINUCLEOTIDES))
    features.update(_kmer_frequencies(sequence, 3, TRINUCLEOTIDES))

    # Codon-level summary over all three forward frames.
    code = get_genetic_code(1)
    codons: list[str] = []
    for offset in range(3):
        codons.extend(
            sequence[start : start + 3] for start in range(offset, length - 2, 3)
        )
    n_codons = len(codons) or 1
    stop_fraction = sum(1 for codon in codons if codon in code.stop_codons) / n_codons
    start_fraction = sum(1 for codon in codons if codon in START_CODONS) / n_codons
    distinct = len(set(codons))
    features["codon_stop_fraction"] = stop_fraction
    features["codon_start_fraction"] = start_fraction
    features["codon_distinct_fraction"] = distinct / n_codons

    amino_counts = Counter()
    for codon in codons:
        residue = code.forward_table.get(codon)
        if residue:
            amino_counts[residue] += 1
    total_aa = sum(amino_counts.values()) or 1
    probabilities = [count / total_aa for count in amino_counts.values()]
    features["amino_acid_entropy"] = (
        -sum(p * math.log2(p) for p in probabilities) if probabilities else 0.0
    )
    features["amino_acid_distinct_fraction"] = len(amino_counts) / 20.0

    # ORF statistics.
    if include_orf_features and length >= 90:
        orf_config = ORFConfig(
            min_length_nt=90,
            start_codons="atg",
            include_partial=True,
            include_nested=False,
            max_orfs=300,
            strands=("+", "-"),
        )
        try:
            orf_result = detect_orfs(sequence, orf_config)
            orfs = orf_result.orfs
        except Exception:  # pragma: no cover - defensive
            orfs = []
        if orfs:
            longest = max(orfs, key=lambda orf: orf["length_nt"])
            complete = [orf for orf in orfs if orf["is_complete"]]
            features["longest_orf_nt"] = float(longest["length_nt"])
            features["longest_orf_aa"] = float(longest["protein_length"])
            features["longest_orf_log_nt"] = math.log10(longest["length_nt"] + 1)
            features["complete_orf_count"] = float(len(complete))
            features["complete_orf_fraction"] = len(complete) / len(orfs)
            features["orf_count_per_kb"] = len(orfs) / (length / 1000.0)
            features["longest_orf_gc"] = float(longest["gc_content"]) / 100.0
            features["longest_orf_start_present"] = 1.0 if longest["has_start"] else 0.0
            features["longest_orf_has_stop"] = 1.0 if longest["has_stop"] else 0.0
            features["longest_orf_length_fraction"] = longest["length_nt"] / length
            features["plus_strand_orf_fraction"] = sum(
                1 for orf in orfs if orf["strand"] == "+"
            ) / len(orfs)
            features["orf_score_max"] = max(orf["score"] for orf in orfs)
        else:
            for key in (
                "longest_orf_nt",
                "longest_orf_aa",
                "longest_orf_log_nt",
                "complete_orf_count",
                "complete_orf_fraction",
                "orf_count_per_kb",
                "longest_orf_gc",
                "longest_orf_start_present",
                "longest_orf_has_stop",
                "longest_orf_length_fraction",
                "plus_strand_orf_fraction",
                "orf_score_max",
            ):
                features[key] = 0.0
    else:
        for key in (
            "longest_orf_nt",
            "longest_orf_aa",
            "longest_orf_log_nt",
            "complete_orf_count",
            "complete_orf_fraction",
            "orf_count_per_kb",
            "longest_orf_gc",
            "longest_orf_start_present",
            "longest_orf_has_stop",
            "longest_orf_length_fraction",
            "plus_strand_orf_fraction",
            "orf_score_max",
        ):
            features[key] = 0.0

    # Complexity features.
    features["linguistic_complexity"] = linguistic_complexity(sequence)
    dust = dust_score(sequence)
    features["dust_mean"] = dust["mean"]
    features["dust_max"] = dust["max"]
    features["nucleotide_entropy"] = shannon_entropy_from_counts(dict(counts))
    kmer_counts = Counter(
        sequence[index : index + 2] for index in range(max(0, length - 1))
    )
    features["dinucleotide_entropy"] = shannon_entropy_from_counts(dict(kmer_counts))
    runs = _homopolymer_runs(sequence)
    features["homopolymer_max_run"] = float(max(runs) if runs else 0)
    features["homopolymer_mean_run"] = float(np.mean(runs) if runs else 0.0)
    features["n_content"] = _safe_div(counts.get("N", 0), length)
    features["max_kmer_repeat_fraction"] = _max_kmer_repeat_fraction(sequence)

    features.update(_frame_features(sequence))

    schema = feature_names()
    return {name: float(features.get(name, 0.0)) for name in schema}


def extract_feature_matrix(
    sequences: list[str], include_orf_features: bool = True, progress: bool = False
) -> tuple[np.ndarray, list[str]]:
    """Extract a dense feature matrix in the canonical feature order."""
    names = feature_names()
    matrix = np.zeros((len(sequences), len(names)), dtype=np.float64)
    for index, sequence in enumerate(sequences):
        vector = extract_features(sequence, include_orf_features=include_orf_features)
        matrix[index] = [vector[name] for name in names]
        if progress and (index + 1) % 25 == 0:
            print(f"  features: {index + 1}/{len(sequences)}", flush=True)
    return matrix, names


def feature_families() -> dict[str, list[str]]:
    """Group the current schema into families for reporting and plotting."""
    names = feature_names()
    families: dict[str, list[str]] = {
        "Composition": [n for n in names if n.startswith(("base_freq", "gc_", "at_"))]
        + ["length", "log_length"],
        "K-mer usage": [n for n in names if n.startswith(("dinuc_", "trinuc_"))],
        "Codon usage": [n for n in names if n.startswith(("codon_", "amino_"))],
        "ORF structure": [n for n in names if "orf" in n],
        "Complexity": [
            n
            for n in names
            if n
            in {
                "linguistic_complexity",
                "dust_mean",
                "dust_max",
                "nucleotide_entropy",
                "dinucleotide_entropy",
                "homopolymer_max_run",
                "homopolymer_mean_run",
                "n_content",
                "max_kmer_repeat_fraction",
            }
        ],
        "Reading-frame periodicity": [n for n in names if n.startswith("frame_")],
        "Phase-specific composition": [n for n in names if n.startswith("gc_position")],
        "Motif density": ["atg_density", "stop_density"],
    }
    return families


__all__ = [
    "FEATURE_SCHEMA_VERSION",
    "extract_feature_matrix",
    "extract_features",
    "feature_families",
    "feature_names",
]
