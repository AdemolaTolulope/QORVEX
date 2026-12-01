"""Deterministic nucleotide sequence intelligence.

Composition statistics, GC skew, sliding-window GC, k-mer entropy, linguistic
complexity and a DUST-style low-complexity score. All computations operate on
unambiguous bases; IUPAC ambiguity symbols are excluded from composition
statistics rather than being silently collapsed to a concrete base.
"""

from __future__ import annotations

import math
from collections import Counter
from functools import lru_cache
from typing import Any

import numpy as np

from app.bioinformatics.sequence.iupac import (
    complement,
    reverse_complement,
    reverse_transcribe,
    transcribe,
)

# Byte-level encoding: A=0, C=1, G=2, T/U=3, everything else = 255 (invalid/ambiguous)
_ENCODE = np.full(256, 255, dtype=np.uint8)
for _index, _char in enumerate("ACGT"):
    _ENCODE[ord(_char)] = _index
for _index, _char in enumerate("ACGU"):
    _ENCODE[ord(_char)] = _index

_MAX_POINTS = 2000


def encode_sequence(sequence: str) -> np.ndarray:
    """Encode a nucleotide string as uint8 codes (255 = ambiguous/invalid)."""
    raw = np.frombuffer(sequence.upper().encode("ascii", errors="replace"), dtype=np.uint8)
    return _ENCODE[raw]


def nucleotide_counts(sequence: str) -> dict[str, int]:
    """Counts of unambiguous bases plus ambiguity symbols."""
    upper = sequence.upper().replace("U", "T")
    counts = Counter(upper)
    return dict(sorted(counts.items()))


def base_composition(sequence: str) -> dict[str, float]:
    """Fraction of each unambiguous base (A, C, G, T/U); sums to 1.0."""
    upper = sequence.upper().replace("U", "T")
    total = sum(upper.count(base) for base in "ACGT")
    if total == 0:
        return {base: 0.0 for base in "ACGT"}
    return {base: upper.count(base) / total for base in "ACGT"}


def gc_content(sequence: str) -> float:
    """GC percentage (0-100) over unambiguous bases."""
    upper = sequence.upper().replace("U", "T")
    gc = upper.count("G") + upper.count("C")
    total = gc + upper.count("A") + upper.count("T")
    return (gc / total * 100.0) if total else 0.0


def gc_skew(sequence: str) -> float:
    """(G - C) / (G + C); 0 when no G or C is present."""
    upper = sequence.upper().replace("U", "T")
    g = upper.count("G")
    c = upper.count("C")
    return (g - c) / (g + c) if (g + c) else 0.0


def at_skew(sequence: str) -> float:
    """(A - T) / (A + T); 0 when no A or T is present."""
    upper = sequence.upper().replace("U", "T")
    a = upper.count("A")
    t = upper.count("T")
    return (a - t) / (a + t) if (a + t) else 0.0


def _choose_step(length: int, window: int, step: int | None) -> int:
    if step is not None and step > 0:
        return step
    if length <= window:
        return max(1, window)
    natural = max(1, window // 5)
    max_step = max(1, (length - window) // _MAX_POINTS)
    return max(natural, max_step)


def sliding_window_gc(
    sequence: str, window: int = 100, step: int | None = None
) -> list[dict[str, float]]:
    """Sliding-window GC content.

    Windows containing no unambiguous base report ``gc=None``. The number of
    returned points is capped so that very long sequences remain plottable.
    """
    encoded = encode_sequence(sequence)
    length = len(encoded)
    if length == 0:
        return []
    window = max(1, min(window, length))
    step = _choose_step(length, window, step)

    is_gc = ((encoded == 1) | (encoded == 2)).astype(np.int64)
    is_at = ((encoded == 0) | (encoded == 3)).astype(np.int64)
    gc_cum = np.concatenate(([0], np.cumsum(is_gc)))
    at_cum = np.concatenate(([0], np.cumsum(is_at)))

    starts = np.arange(0, max(1, length - window + 1), step)
    ends = np.minimum(starts + window, length)
    gc = gc_cum[ends] - gc_cum[starts]
    at = at_cum[ends] - at_cum[starts]
    total = gc + at

    results: list[dict[str, float]] = []
    for start, end, gc_count, at_count, tot in zip(starts, ends, gc, at, total):
        results.append(
            {
                "start": int(start),
                "end": int(end),
                "center": float((start + end) / 2.0),
                "gc": float(gc_count / tot * 100.0) if tot else None,  # type: ignore[arg-type]
                "gc_count": int(gc_count),
                "at_count": int(at_count),
                "unambiguous": int(tot),
            }
        )
    return results


def kmer_index_array(sequence: str, k: int) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(indices, valid_mask)`` for all k-mers of a sequence.

    ``indices`` are base-4 integers; ``valid_mask`` is False where the k-mer
    spans an ambiguous or invalid symbol.
    """
    if k < 1 or k > 8:
        raise ValueError("k must be between 1 and 8")
    encoded = encode_sequence(sequence)
    n = len(encoded)
    if n < k:
        return np.empty(0, dtype=np.int64), np.empty(0, dtype=bool)
    idx = np.zeros(n - k + 1, dtype=np.int64)
    valid = np.ones(n - k + 1, dtype=bool)
    for offset in range(k):
        part = encoded[offset : n - k + 1 + offset].astype(np.int64)
        valid &= part < 4
        idx = (idx << 2) | np.where(part < 4, part, 0)
    return idx, valid


def kmer_counts(sequence: str, k: int) -> dict[str, int]:
    """Counts of each valid k-mer (ambiguous k-mers are ignored)."""
    idx, valid = kmer_index_array(sequence, k)
    if idx.size == 0:
        return {}
    counts = np.bincount(idx[valid], minlength=4**k)
    return {decode_kmer(i, k): int(c) for i, c in enumerate(counts) if c}


@lru_cache(maxsize=4096)
def decode_kmer(index: int, k: int) -> str:
    bases = "ACGT"
    chars = []
    value = int(index)
    for _ in range(k):
        chars.append(bases[value & 3])
        value >>= 2
    return "".join(reversed(chars))


def kmer_entropy(sequence: str, k: int = 1) -> float:
    """Shannon entropy (bits) of the k-mer distribution."""
    idx, valid = kmer_index_array(sequence, k)
    total = int(valid.sum())
    if total == 0:
        return 0.0
    counts = np.bincount(idx[valid], minlength=4**k).astype(np.float64)
    probabilities = counts[counts > 0] / total
    return float(-(probabilities * np.log2(probabilities)).sum())


def shannon_entropy_from_counts(counts: dict[str, int]) -> float:
    total = sum(counts.values())
    if total == 0:
        return 0.0
    entropy = 0.0
    for count in counts.values():
        if count > 0:
            p = count / total
            entropy -= p * math.log2(p)
    return entropy


def _possible_distinct_kmers(base_counts: list[int], k: int) -> int:
    """Maximum number of distinct k-mers obtainable from the given base counts.

    For every base composition ``(a, c, g, t)`` with ``a + c + g + t = k`` that
    is compatible with the available base counts, the number of distinct
    k-mers is the multinomial ``k! / (a! c! g! t!)``.
    """
    if k <= 0:
        return 0
    fact = [math.factorial(i) for i in range(k + 1)]
    total = 0
    for a in range(min(k, base_counts[0]) + 1):
        for c in range(min(k - a, base_counts[1]) + 1):
            for g in range(min(k - a - c, base_counts[2]) + 1):
                t = k - a - c - g
                if t < 0 or t > base_counts[3]:
                    continue
                total += fact[k] // (fact[a] * fact[c] * fact[g] * fact[t])
    return total


def linguistic_complexity(sequence: str, max_k: int = 6) -> float:
    """Linguistic complexity normalised by observed k-mer counts.

    For each k, the entropy of the observed k-mer distribution is divided by
    the entropy of a uniform distribution over the k-mers that the base
    composition can actually form. Complexity is ``exp(mean_k(H_k))`` scaled by
    the maximum attainable value, which yields a 0-1 statistic where a
    homopolymer is 1/k and a maximally diverse sequence approaches 1.

    This follows the information-theoretic construction of Trifonov (1990)
    and Gusev, Nemytikova & Chuzhanova (1999). It is a re-implementation of
    the published statistic, not a port of any specific existing software.
    """
    upper = sequence.upper().replace("U", "T")
    n = len(upper)
    if n < 2:
        return 0.0
    max_k = max(1, min(max_k, n))
    counts = [upper.count(base) for base in "ACGT"]
    ratio_sum = 0.0
    used = 0
    for k in range(1, max_k + 1):
        idx, valid = kmer_index_array(upper, k)
        windows = int(valid.sum()) if idx.size else 0
        if windows < 2:
            continue
        observed = np.unique(idx[valid])
        if observed.size < 2:
            # A single distinct k-mer across every window is the least
            # complex case possible at this k.
            ratio = 1.0 / max(2, observed.size)
        else:
            observed_frequency = np.bincount(idx[valid], minlength=64**min(k, 3))[: 64 ** min(k, 3)]
            observed_frequency = observed_frequency[observed_frequency > 0]
            entropy = shannon_entropy_from_counts(
                {str(i): int(c) for i, c in enumerate(observed_frequency.tolist())}
            )
            possible = max(2, min(_possible_distinct_kmers(counts, k), windows))
            uniform_entropy = math.log2(possible)
            ratio = entropy / uniform_entropy if uniform_entropy > 0 else 0.0
        ratio_sum += min(1.0, max(0.0, ratio))
        used += 1
    if used == 0:
        return 0.0
    return ratio_sum / used


def dust_score(sequence: str, window: int = 64, step: int | None = None) -> dict[str, float]:
    """DUST-style triplet self-similarity score.

    For a window of length ``L`` with triplet counts ``c_t`` the window score
    is ``S = sum_t c_t (c_t - 1) / 2 / (L - 3)`` (Morgulis et al., 2006). The
    reported low-complexity fraction is the proportion of windows with
    ``S >= 2.0``. This is a QORVEX re-implementation of the published
    statistic, not a bit-exact port of NCBI DUST.
    """
    idx, valid = kmer_index_array(sequence, 3)
    n = len(sequence)
    if n < 3 or idx.size == 0:
        return {"mean": 0.0, "max": 0.0, "low_complexity_fraction": 0.0, "windows": 0}

    window = max(4, min(window, n))
    triplets_per_window = window - 2
    step = step or max(1, window // 4)
    if n - window > 0:
        step = max(step, (n - window) // 20000)
    starts = np.arange(0, max(1, n - window + 1), step)
    idx_valid = np.where(valid, idx, 64)  # bin 64 collects invalid triplets

    scores: list[float] = []
    for start in starts:
        end = min(start + triplets_per_window, idx_valid.size)
        if end - start < 1:
            continue
        window_slice = idx_valid[start:end]
        counts = np.bincount(window_slice, minlength=65)[:64].astype(np.float64)
        valid_triplets = int((window_slice < 64).sum())
        denominator = max(1, valid_triplets - 1)
        scores.append(float((counts * (counts - 1) / 2.0).sum() / denominator))

    if not scores:
        return {"mean": 0.0, "max": 0.0, "low_complexity_fraction": 0.0, "windows": 0}
    array = np.asarray(scores)
    return {
        "mean": float(array.mean()),
        "max": float(array.max()),
        "low_complexity_fraction": float((array >= 2.0).mean()),
        "windows": int(array.size),
    }


def analyze_sequence(
    sequence: str, molecule: str = "DNA", gc_window: int = 100
) -> dict[str, Any]:
    """Comprehensive sequence intelligence summary for a single sequence."""
    upper = sequence.upper()
    length = len(upper)
    counts = nucleotide_counts(upper)
    composition = base_composition(upper)

    mono_entropy = kmer_entropy(upper, 1)
    di_entropy = kmer_entropy(upper, 2)
    tri_entropy = kmer_entropy(upper, 3)
    dust = dust_score(upper)

    return {
        "length": length,
        "molecule_type": molecule,
        "counts": counts,
        "composition": composition,
        "gc_content": gc_content(upper),
        "at_content": 100.0 - gc_content(upper) if length else 0.0,
        "gc_skew": gc_skew(upper),
        "at_skew": at_skew(upper),
        "entropy": {
            "mononucleotide_bits": mono_entropy,
            "dinucleotide_bits": di_entropy,
            "trinucleotide_bits": tri_entropy,
            "mononucleotide_max_bits": 2.0,
            "dinucleotide_max_bits": 4.0,
            "trinucleotide_max_bits": 6.0,
        },
        "complexity": {
            "linguistic_complexity": linguistic_complexity(upper),
            "dust_mean": dust["mean"],
            "dust_max": dust["max"],
            "low_complexity_fraction": dust["low_complexity_fraction"],
        },
        "dinucleotide_counts": kmer_counts(upper, 2) if length >= 2 else {},
        "trinucleotide_counts": kmer_counts(upper, 3) if length >= 3 else {},
        "gc_window": sliding_window_gc(upper, window=gc_window),
        "reverse_complement": reverse_complement(upper, molecule) if length <= 200_000 else None,
        "transcript": transcribe(upper)
        if molecule == "DNA" and length <= 200_000
        else (reverse_transcribe(upper) if molecule == "RNA" and length <= 200_000 else None),
    }


__all__ = [
    "analyze_sequence",
    "at_skew",
    "base_composition",
    "complement",
    "dust_score",
    "gc_content",
    "gc_skew",
    "kmer_counts",
    "kmer_entropy",
    "linguistic_complexity",
    "nucleotide_counts",
    "reverse_complement",
    "reverse_transcribe",
    "sliding_window_gc",
    "transcribe",
]
