"""Global nucleotide alignment for variant analysis.

The aligner is designed for the variant-analysis use case: two sequences that
are expected to be highly similar. It combines

1. unique k-mer anchoring (exact k-mers that occur exactly once in both
   sequences, chained by a longest increasing subsequence), and
2. affine-gap global alignment (Needleman-Wunsch with Gotoh affine gaps) of
   the regions between anchors using Biopython's ``PairwiseAligner``.

This keeps runtime and memory bounded for long sequences while still giving a
true global alignment with biologically meaningful gap placement in the
divergent regions.
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field
from typing import Any

from Bio.Align import PairwiseAligner

MAX_DP_CELLS = 4_000_000


@dataclass
class AlignmentResult:
    ref_aligned: str
    alt_aligned: str
    ref_length: int
    alt_length: int
    method: str
    anchors: int = 0
    block_replacements: int = 0
    warnings: list[str] = field(default_factory=list)

    @property
    def columns(self) -> int:
        return len(self.ref_aligned)

    def to_dict(self, include_sequences: bool = True) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "columns": self.columns,
            "ref_length": self.ref_length,
            "alt_length": self.alt_length,
            "method": self.method,
            "anchors": self.anchors,
            "block_replacements": self.block_replacements,
            "warnings": self.warnings,
        }
        if include_sequences:
            payload["ref_aligned"] = self.ref_aligned
            payload["alt_aligned"] = self.alt_aligned
        return payload


def _make_aligner() -> PairwiseAligner:
    aligner = PairwiseAligner()
    aligner.mode = "global"
    aligner.match_score = 2.0
    aligner.mismatch_score = -1.0
    aligner.open_gap_score = -6.0
    aligner.extend_gap_score = -1.0
    return aligner


def _longest_increasing_subsequence(pairs: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Longest chain of ``(ref_pos, alt_pos)`` pairs increasing in both coordinates."""
    if not pairs:
        return []
    tails: list[int] = []
    tail_index: list[int] = []
    previous = [-1] * len(pairs)
    for index, (_, alt_pos) in enumerate(pairs):
        position = bisect.bisect_left(tails, alt_pos)
        if position == len(tails):
            tails.append(alt_pos)
            tail_index.append(index)
        else:
            tails[position] = alt_pos
            tail_index[position] = index
        previous[index] = tail_index[position - 1] if position > 0 else -1
    chain: list[tuple[int, int]] = []
    index = tail_index[-1]
    while index != -1:
        chain.append(pairs[index])
        index = previous[index]
    chain.reverse()
    return chain


def find_anchors(ref: str, alt: str, k: int = 16) -> list[tuple[int, int]]:
    """Return a collinear chain of unique exact k-mer matches."""
    if len(ref) < k or len(alt) < k:
        return []
    ref_positions: dict[str, list[int]] = {}
    for index in range(len(ref) - k + 1):
        ref_positions.setdefault(ref[index : index + k], []).append(index)
    alt_positions: dict[str, list[int]] = {}
    for index in range(len(alt) - k + 1):
        alt_positions.setdefault(alt[index : index + k], []).append(index)
    pairs: list[tuple[int, int]] = []
    for kmer, positions in ref_positions.items():
        if len(positions) != 1:
            continue
        other = alt_positions.get(kmer)
        if other is not None and len(other) == 1:
            pairs.append((positions[0], other[0]))
    pairs.sort()
    return _longest_increasing_subsequence(pairs)


def _align_region(
    ref_segment: str, alt_segment: str, aligner: PairwiseAligner
) -> tuple[str, str, bool]:
    """Align two short regions; returns ``(ref_aligned, alt_aligned, is_block)``."""
    if not ref_segment:
        return "-" * len(alt_segment), alt_segment, False
    if not alt_segment:
        return ref_segment, "-" * len(ref_segment), False
    if len(ref_segment) * len(alt_segment) > MAX_DP_CELLS:
        # Too large for an exact affine-gap alignment; emit a block replacement.
        if len(ref_segment) >= len(alt_segment):
            return ref_segment, alt_segment + "-" * (len(ref_segment) - len(alt_segment)), True
        return ref_segment + "-" * (len(alt_segment) - len(ref_segment)), alt_segment, True
    alignment = aligner.align(ref_segment, alt_segment)[0]
    return str(alignment[0]), str(alignment[1]), False


def align_sequences(ref: str, alt: str, k: int = 16) -> AlignmentResult:
    """Compute a global alignment of two nucleotide sequences."""
    ref = ref.upper()
    alt = alt.upper()
    warnings: list[str] = []
    if ref == alt:
        return AlignmentResult(ref, alt, len(ref), len(alt), "identical")

    aligner = _make_aligner()
    anchors: list[tuple[int, int]] = []
    if len(ref) * len(alt) > MAX_DP_CELLS:
        for candidate_k in (k, 12, 8):
            anchors = find_anchors(ref, alt, candidate_k)
            if anchors:
                break
        if not anchors:
            warnings.append(
                "No unique sequence anchors were found; the sequences are too divergent "
                "for a reliable global alignment."
            )

    ref_parts: list[str] = []
    alt_parts: list[str] = []
    block_replacements = 0
    ref_cursor = 0
    alt_cursor = 0

    def flush_gap(ref_end: int, alt_end: int) -> None:
        nonlocal block_replacements
        if ref_end == ref_cursor and alt_end == alt_cursor:
            return
        r_aln, a_aln, is_block = _align_region(
            ref[ref_cursor:ref_end], alt[alt_cursor:alt_end], aligner
        )
        if is_block:
            block_replacements += 1
        ref_parts.append(r_aln)
        alt_parts.append(a_aln)

    for ref_pos, alt_pos in anchors:
        flush_gap(ref_pos, alt_pos)
        ref_parts.append(ref[ref_pos : ref_pos + k])
        alt_parts.append(alt[alt_pos : alt_pos + k])
        ref_cursor = ref_pos + k
        alt_cursor = alt_pos + k
    flush_gap(len(ref), len(alt))

    ref_aligned = "".join(ref_parts)
    alt_aligned = "".join(alt_parts)

    if block_replacements:
        warnings.append(
            f"{block_replacements} region(s) exceeded the exact-alignment size limit and "
            "were represented as block replacements."
        )
    if len(anchors) == 0 and len(ref) * len(alt) <= MAX_DP_CELLS:
        method = "needleman-wunsch-affine"
    else:
        method = f"anchored-needleman-wunsch-affine(k={k})"

    return AlignmentResult(
        ref_aligned=ref_aligned,
        alt_aligned=alt_aligned,
        ref_length=len(ref),
        alt_length=len(alt),
        method=method,
        anchors=len(anchors),
        block_replacements=block_replacements,
        warnings=warnings,
    )


def alignment_window(
    alignment: AlignmentResult, start: int, end: int
) -> dict[str, Any]:
    """Return a display window of an alignment with a match line."""
    start = max(0, start)
    end = min(alignment.columns, end)
    ref = alignment.ref_aligned[start:end]
    alt = alignment.alt_aligned[start:end]
    match = "".join(
        "|" if r == a and r != "-" else ("." if r != "-" and a != "-" else " ")
        for r, a in zip(ref, alt)
    )
    return {
        "start": start,
        "end": end,
        "columns": alignment.columns,
        "ref": ref,
        "alt": alt,
        "match": match,
    }


def identity(alignment: AlignmentResult) -> float:
    """Fraction of alignment columns that are identical matches."""
    if alignment.columns == 0:
        return 0.0
    matches = sum(
        1
        for r, a in zip(alignment.ref_aligned, alignment.alt_aligned)
        if r == a and r != "-"
    )
    return matches / alignment.columns


__all__ = [
    "AlignmentResult",
    "align_sequences",
    "alignment_window",
    "find_anchors",
    "identity",
]
