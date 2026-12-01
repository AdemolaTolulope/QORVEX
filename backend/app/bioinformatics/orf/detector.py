"""Open reading frame (ORF) detection across all six reading frames.

Definitions used throughout QORVEX (documented so that results are
interpretable and reproducible):

* A reading frame is one of the six strand/offset combinations
  ``+1, +2, +3, -1, -2, -3``.
* A *segment* is a maximal run of codons in a frame that contains no stop
  codon. Segments are bounded by stop codons and/or sequence boundaries.
* An ORF is a segment (or a suffix of a segment) classified as one of:

  ``complete``
      begins with a start codon and ends with the first in-frame stop codon.
  ``partial_3prime``
      begins with a start codon and runs to the sequence boundary.
  ``partial_5prime``
      begins at the sequence boundary (no start codon) and ends with a stop.
  ``partial_both``
      begins and ends at sequence boundaries (no start, no stop).
  ``internal_no_start``
      bounded by stop codons on both sides but contains no start codon.

* *Nested* ORFs are (a) alternative in-frame start codons that share the stop
  codon of a longer ORF, and (b) ORFs in another frame that are fully
  contained within a longer ORF. ``nested_in_frame`` distinguishes case (a),
  which is only reported when ``include_nested`` is enabled, from case (b),
  which is a property of the reported segments and is always annotated.
* *Overlapping* ORFs share at least ``overlap_min_nt`` nucleotides with an
  ORF in a different reading frame.

Coordinates are 0-based, end-exclusive and always on the forward strand of
the input sequence.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

import numpy as np

from app.bioinformatics.sequence.analysis import decode_kmer, encode_sequence, gc_content
from app.bioinformatics.sequence.iupac import reverse_complement
from app.bioinformatics.translation.genetic_code import GeneticCode, get_genetic_code

ORF_TYPES = (
    "complete",
    "partial_3prime",
    "partial_5prime",
    "partial_both",
    "internal_no_start",
)


@dataclass
class ORFConfig:
    min_length_nt: int = 150
    table_id: int = 1
    start_codons: Literal["atg", "table"] = "atg"
    strands: tuple[str, ...] = ("+", "-")
    include_partial: bool = True
    include_nested: bool = True
    overlap_min_nt: int = 30
    max_orfs: int = 2000
    max_nested_per_segment: int = 5
    max_track_marks: int = 4000

    def validate(self) -> None:
        if self.min_length_nt < 1:
            raise ValueError("min_length_nt must be >= 1")
        if self.max_orfs < 1:
            raise ValueError("max_orfs must be >= 1")
        if self.start_codons not in ("atg", "table"):
            raise ValueError("start_codons must be 'atg' or 'table'")
        for strand in self.strands:
            if strand not in ("+", "-"):
                raise ValueError("strands may only contain '+' and '-'")


@dataclass
class ORFDetectionResult:
    orfs: list[dict[str, Any]]
    summary: dict[str, Any]
    frame_tracks: list[dict[str, Any]]
    config: dict[str, Any]
    sequence_length: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "orfs": self.orfs,
            "summary": self.summary,
            "frame_tracks": self.frame_tracks,
            "config": self.config,
            "sequence_length": self.sequence_length,
        }


def _codon_lut(code: GeneticCode) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return ``(amino_acids, stop_mask, start_mask)`` indexed by base-4 codon code."""
    amino = np.full(64, "X", dtype="<U1")
    stop = np.zeros(64, dtype=bool)
    start = np.zeros(64, dtype=bool)
    for index in range(64):
        codon = decode_kmer(index, 3)
        if codon in code.stop_codons:
            amino[index] = "*"
            stop[index] = True
        else:
            amino[index] = code.forward_table.get(codon, "X")
        if codon in code.start_codons:
            start[index] = True
    return amino, stop, start


def _frame_arrays(sequence: str, frame: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    """Return ``(codon_codes, valid_mask, forward_starts, offset)`` for a frame.

    ``codon_codes`` are base-4 integers in translation order; ``forward_starts``
    gives the forward-strand start coordinate of each codon.
    """
    n = len(sequence)
    if frame > 0:
        oriented = sequence.upper()
        offset = frame - 1
        strand = "+"
    else:
        oriented = reverse_complement(sequence)
        offset = (-frame) - 1
        strand = "-"
    encoded = encode_sequence(oriented)
    usable = n - offset
    if usable < 3:
        return (
            np.empty(0, dtype=np.int64),
            np.empty(0, dtype=bool),
            np.empty(0, dtype=np.int64),
            offset,
        )
    codes = np.zeros((usable - 2), dtype=np.int64)
    valid = np.ones((usable - 2), dtype=bool)
    for shift in range(3):
        part = encoded[offset + shift : offset + shift + usable - 2].astype(np.int64)
        valid &= part < 4
        codes = (codes << 2) | np.where(part < 4, part, 0)
    codes = codes[::3]
    valid = valid[::3]
    positions = offset + 3 * np.arange(codes.size)
    starts = positions if strand == "+" else (n - positions - 3)
    return codes, valid, starts, offset


def _score_components(
    length_nt: int, start_codon: str | None, orf_type: str, ambiguous_fraction: float
) -> dict[str, float]:
    """Transparent, documented ORF prioritisation score.

    The score is a weighted sum of four deterministic components:

    * ``length`` (weight 0.45): log-scaled length, saturating at 3000 nt.
    * ``start_codon`` (weight 0.20): 1.0 for ATG, 0.6 for an alternative
      start codon of the genetic code, 0.0 when no start codon is present.
    * ``completeness`` (weight 0.20): 1.0 complete, 0.6 single-sided partial,
      0.3 otherwise.
    * ``unambiguous`` (weight 0.15): 1 - fraction of ambiguous bases.

    The score orders candidates for inspection. It is *not* evidence that an
    ORF is a biological gene.
    """
    length_score = min(1.0, math.log10(max(length_nt, 1)) / math.log10(3000))
    if start_codon is None:
        start_score = 0.0
    elif start_codon == "ATG":
        start_score = 1.0
    else:
        start_score = 0.6
    if orf_type == "complete":
        completeness = 1.0
    elif orf_type in ("partial_3prime", "partial_5prime"):
        completeness = 0.6
    else:
        completeness = 0.3
    unambiguous = max(0.0, 1.0 - ambiguous_fraction)
    total = (
        0.45 * length_score
        + 0.20 * start_score
        + 0.20 * completeness
        + 0.15 * unambiguous
    )
    return {
        "length": round(length_score, 4),
        "start_codon": round(start_score, 4),
        "completeness": round(completeness, 4),
        "unambiguous": round(unambiguous, 4),
        "total": round(total, 4),
    }


def _frame_orfs(
    sequence: str,
    frame: int,
    config: ORFConfig,
    amino_lut: np.ndarray,
    stop_lut: np.ndarray,
    start_lut: np.ndarray,
) -> list[dict[str, Any]]:
    n = len(sequence)
    codes, valid, starts, offset = _frame_arrays(sequence, frame)
    n_codons = codes.size
    if n_codons == 0:
        return []
    strand = "+" if frame > 0 else "-"
    is_stop = np.where(valid, stop_lut[codes], False)
    is_start = np.where(valid, start_lut[codes], False) & ~is_stop
    amino = np.where(valid, amino_lut[codes], "X")

    def coord_start(index: int) -> int:
        return int(starts[index])

    def coord_end(index: int) -> int:
        return int(starts[index]) + 3

    def build(
        first: int, last: int, has_stop: bool, parent_start: int | None, is_nested: bool
    ) -> dict[str, Any]:
        if strand == "+":
            start = coord_start(first)
            end = coord_end(last)
            five_prime = start
            three_prime = end - 1
        else:
            start = coord_start(last)
            end = coord_end(first)
            five_prime = end - 1
            three_prime = start
        length_nt = end - start
        residues = "".join(amino[first : last + 1].tolist())
        if has_stop:
            residues = residues[:-1]
        start_codon = decode_kmer(int(codes[first]), 3) if is_start[first] else None
        stop_codon = decode_kmer(int(codes[last]), 3) if has_stop else None
        if start_codon is not None and has_stop:
            orf_type = "complete"
        elif start_codon is not None:
            orf_type = "partial_3prime"
        elif has_stop and first == 0:
            orf_type = "partial_5prime"
        elif not has_stop and first == 0:
            orf_type = "partial_both"
        else:
            orf_type = "internal_no_start"
        nucleotide = sequence[start:end]
        if strand == "-":
            nucleotide = reverse_complement(nucleotide)
        ambiguous = sum(1 for ch in nucleotide.upper() if ch not in "ACGT")
        return {
            "strand": strand,
            "frame": frame,
            "start": start,
            "end": end,
            "five_prime": five_prime,
            "three_prime": three_prime,
            "length_nt": length_nt,
            "coding_length_nt": length_nt - (3 if has_stop else 0),
            "start_codon": start_codon,
            "stop_codon": stop_codon,
            "orf_type": orf_type,
            "is_complete": orf_type == "complete",
            "has_start": start_codon is not None,
            "has_stop": has_stop,
            "protein": residues,
            "protein_length": len(residues),
            "protein_incomplete": orf_type != "complete",
            "nucleotide_sequence": nucleotide,
            "gc_content": round(gc_content(nucleotide), 3),
            "ambiguous_bases": ambiguous,
            "is_nested": is_nested,
            "nested_in_frame": is_nested,
            "parent_start": parent_start,
            "codon_index_start": first,
            "codon_index_end": last,
            "upstream_extension_nt": 0,
        }

    stop_indices = np.flatnonzero(is_stop).tolist()
    orfs: list[dict[str, Any]] = []
    previous = -1
    for position, stop_index in enumerate(stop_indices + [n_codons]):
        seg_start = previous + 1
        seg_end = stop_index  # exclusive; equals the stop codon index when present
        has_stop = position < len(stop_indices)
        previous = stop_index
        if seg_end <= seg_start:
            continue
        start_positions = np.flatnonzero(is_start[seg_start:seg_end]) + seg_start
        if start_positions.size:
            first_start = int(start_positions[0])
            last = seg_end if has_stop else seg_end - 1
            length = (last - first_start + 1) * 3
            if length >= config.min_length_nt:
                orf = build(first_start, last, has_stop, None, False)
                orf["upstream_extension_nt"] = (first_start - seg_start) * 3
                orfs.append(orf)
            if config.include_nested:
                nested_added = 0
                for candidate in start_positions[1:]:
                    candidate = int(candidate)
                    nested_length = (last - candidate + 1) * 3
                    if nested_length < config.min_length_nt:
                        continue
                    if nested_added >= config.max_nested_per_segment:
                        break
                    orfs.append(build(candidate, last, has_stop, first_start, True))
                    nested_added += 1
        elif config.include_partial:
            last = seg_end if has_stop else seg_end - 1
            length = (last - seg_start + 1) * 3
            if length >= config.min_length_nt:
                orfs.append(build(seg_start, last, has_stop, None, False))
    return orfs


def _annotate_relations(orfs: list[dict[str, Any]], overlap_min_nt: int) -> None:
    """Compute overlaps, containment and nested relationships in place."""
    if not orfs:
        return
    for uid, orf in enumerate(orfs):
        orf["_uid"] = uid
    order = sorted(range(len(orfs)), key=lambda i: (orfs[i]["start"], orfs[i]["end"]))
    starts = np.array([orfs[i]["start"] for i in order], dtype=np.int64)
    ends = np.array([orfs[i]["end"] for i in order], dtype=np.int64)
    for position, index in enumerate(order):
        orf = orfs[index]
        orf["overlaps"] = []
        max_fraction = 0.0
        contained_in: list[int] = []
        # Earlier ORFs (start <= this start) that end after this start.
        if position > 0:
            earlier = np.flatnonzero(ends[:position] > orf["start"])
            for other_pos in earlier.tolist():
                other = orfs[order[other_pos]]
                if other["frame"] == orf["frame"]:
                    if orf["is_nested"] and orf.get("parent_start") == other["start"]:
                        contained_in.append(other["_uid"])
                    continue
                overlap = int(min(orf["end"], other["end"]) - max(orf["start"], other["start"]))
                if overlap >= overlap_min_nt:
                    orf["overlaps"].append(
                        {
                            "orf_uid": other["_uid"],
                            "overlap_nt": overlap,
                            "frame": other["frame"],
                            "strand": other["strand"],
                        }
                    )
                    max_fraction = max(
                        max_fraction, overlap / max(1, min(orf["length_nt"], other["length_nt"]))
                    )
                if other["start"] <= orf["start"] and other["end"] >= orf["end"]:
                    contained_in.append(other["_uid"])
        # Later ORFs that start before this end.
        later = position + 1 + np.flatnonzero(starts[position + 1 :] < orf["end"])
        for other_pos in later.tolist():
            other = orfs[order[other_pos]]
            if other["frame"] == orf["frame"]:
                continue
            overlap = int(min(orf["end"], other["end"]) - max(orf["start"], other["start"]))
            if overlap >= overlap_min_nt:
                orf["overlaps"].append(
                    {
                        "orf_uid": other["_uid"],
                        "overlap_nt": overlap,
                        "frame": other["frame"],
                        "strand": other["strand"],
                    }
                )
                max_fraction = max(
                    max_fraction, overlap / max(1, min(orf["length_nt"], other["length_nt"]))
                )
        orf["overlaps"].sort(key=lambda item: -item["overlap_nt"])
        orf["overlaps"] = orf["overlaps"][:5]
        orf["max_overlap_fraction"] = round(max_fraction, 4)
        orf["contained_in"] = contained_in
        if contained_in and not orf["is_nested"]:
            orf["is_nested"] = True


def detect_orfs(sequence: str, config: ORFConfig | None = None) -> ORFDetectionResult:
    """Detect open reading frames in all requested reading frames."""
    config = config or ORFConfig()
    config.validate()
    code = get_genetic_code(config.table_id)
    amino_lut, stop_lut, start_lut = _codon_lut(code)
    start_codes = (
        frozenset({"ATG"}) if config.start_codons == "atg" else frozenset(code.start_codons)
    )
    if config.start_codons == "atg":
        start_lut = np.array(
            [decode_kmer(i, 3) in start_codes for i in range(64)], dtype=bool
        )

    frames: list[int] = []
    if "+" in config.strands:
        frames.extend([1, 2, 3])
    if "-" in config.strands:
        frames.extend([-1, -2, -3])

    raw: list[dict[str, Any]] = []
    for frame in frames:
        raw.extend(
            _frame_orfs(sequence, frame, config, amino_lut, stop_lut, start_lut)
        )

    # Cap the set used for relation analysis to keep the sweep bounded.
    if len(raw) > 5000:
        raw.sort(key=lambda o: (-o["length_nt"], o["start"]))
        raw = raw[:5000]
    _annotate_relations(raw, config.overlap_min_nt)

    for orf in raw:
        ambiguous_fraction = orf["ambiguous_bases"] / max(1, orf["length_nt"])
        orf["score_components"] = _score_components(
            orf["length_nt"], orf["start_codon"], orf["orf_type"], ambiguous_fraction
        )
        orf["score"] = orf["score_components"]["total"]

    raw.sort(key=lambda o: (-o["score"], -o["length_nt"], o["start"], o["frame"]))
    truncated = len(raw) > config.max_orfs
    selected = raw[: config.max_orfs]

    for rank, orf in enumerate(selected, start=1):
        orf["orf_id"] = f"ORF_{rank:04d}"
        orf["rank"] = rank
        orf["parent_orf_id"] = None
        orf["nested_count"] = 0
    id_by_uid = {o["_uid"]: o["orf_id"] for o in selected}
    id_by_start = {(o["start"], o["end"], o["frame"]): o["orf_id"] for o in selected}
    by_id = {o["orf_id"]: o for o in selected}
    for orf in selected:
        if orf.get("parent_start") is not None:
            parent_id = id_by_start.get((orf["parent_start"], orf["end"], orf["frame"]))
            orf["parent_orf_id"] = parent_id
            if parent_id:
                by_id[parent_id]["nested_count"] += 1
        for overlap in orf.get("overlaps", []):
            overlap["orf_id"] = id_by_uid.get(overlap.pop("orf_uid"))
        orf["overlaps"] = [o for o in orf.get("overlaps", []) if o.get("orf_id")]
        containers = []
        for uid in orf.get("contained_in", []):
            container_id = id_by_uid.get(uid)
            if container_id and container_id != orf["orf_id"] and container_id not in containers:
                containers.append(container_id)
        orf["contained_in"] = containers
        if not orf["parent_orf_id"] and containers:
            orf["parent_orf_id"] = containers[0]
            by_id[containers[0]]["nested_count"] += 1
        # Cross-frame spatial containment makes an ORF nested, but it is not an
        # in-frame alternative-start nesting.
        if not orf.get("nested_in_frame"):
            orf["is_nested"] = bool(containers) or orf["is_nested"]
        orf.pop("parent_start", None)
        orf.pop("_uid", None)
        orf["score_rationale"] = (
            f"length={orf['score_components']['length']:.3f} (w0.45), "
            f"start={orf['score_components']['start_codon']:.3f} (w0.20), "
            f"completeness={orf['score_components']['completeness']:.3f} (w0.20), "
            f"unambiguous={orf['score_components']['unambiguous']:.3f} (w0.15)"
        )

    # Frame tracks for the six-frame visualisation.
    tracks: list[dict[str, Any]] = []
    for frame in (1, 2, 3, -1, -2, -3):
        if frame not in frames:
            continue
        codes, valid, starts, offset = _frame_arrays(sequence, frame)
        if codes.size == 0:
            tracks.append(
                {
                    "frame": frame,
                    "strand": "+" if frame > 0 else "-",
                    "offset": offset,
                    "stops": [],
                    "starts": [],
                    "stop_count": 0,
                    "start_count": 0,
                    "truncated": False,
                }
            )
            continue
        is_stop = np.where(valid, stop_lut[codes], False)
        is_start = np.where(valid, start_lut[codes], False) & ~is_stop
        stop_positions = starts[is_stop].tolist()
        start_positions = starts[is_start].tolist()
        tracks.append(
            {
                "frame": frame,
                "strand": "+" if frame > 0 else "-",
                "offset": offset,
                "stops": stop_positions[: config.max_track_marks],
                "starts": start_positions[: config.max_track_marks],
                "stop_count": len(stop_positions),
                "start_count": len(start_positions),
                "truncated": len(stop_positions) > config.max_track_marks
                or len(start_positions) > config.max_track_marks,
            }
        )

    lengths = [o["length_nt"] for o in selected]
    by_type: dict[str, int] = {}
    by_frame: dict[str, int] = {}
    for orf in selected:
        by_type[orf["orf_type"]] = by_type.get(orf["orf_type"], 0) + 1
        label = f"{orf['strand']}{abs(orf['frame'])}"
        by_frame[label] = by_frame.get(label, 0) + 1
    longest = selected[0] if selected else None
    for orf in selected:
        if longest is None or orf["length_nt"] > longest["length_nt"]:
            longest = orf
    summary = {
        "total_orfs": len(selected),
        "total_detected": len(raw),
        "truncated": truncated,
        "by_type": by_type,
        "by_frame": by_frame,
        "complete_orfs": sum(1 for o in selected if o["is_complete"]),
        "nested_orfs": sum(1 for o in selected if o["is_nested"]),
        "longest_orf_nt": longest["length_nt"] if longest else 0,
        "longest_orf_id": longest["orf_id"] if longest else None,
        "median_length_nt": float(np.median(lengths)) if lengths else 0.0,
        "mean_gc_content": float(np.mean([o["gc_content"] for o in selected])) if selected else 0.0,
    }

    return ORFDetectionResult(
        orfs=selected,
        summary=summary,
        frame_tracks=tracks,
        config=asdict(config),
        sequence_length=len(sequence),
    )


def orfs_to_fasta(orfs: list[dict[str, Any]], kind: Literal["nucleotide", "protein"] = "nucleotide") -> str:
    """Serialise ORFs as FASTA text."""
    lines: list[str] = []
    for orf in orfs:
        identifier = f"{orf['orf_id']}_{orf['strand']}{abs(orf['frame'])}"
        description = (
            f"frame={orf['strand']}{abs(orf['frame'])} start={orf['start'] + 1} end={orf['end']} "
            f"type={orf['orf_type']} score={orf['score']:.3f}"
        )
        sequence = orf["nucleotide_sequence"] if kind == "nucleotide" else orf["protein"]
        lines.append(f">{identifier} {description}")
        for position in range(0, len(sequence), 70):
            lines.append(sequence[position : position + 70])
    return "\n".join(lines) + ("\n" if lines else "")


__all__ = ["ORFConfig", "ORFDetectionResult", "ORF_TYPES", "detect_orfs", "orfs_to_fasta"]
