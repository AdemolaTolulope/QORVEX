"""Transcription engine and RNA secondary-structure prediction.

Transcription is a deterministic base conversion (T <-> U). Structural
predictions use a Nussinov-style dynamic program, a classical RNA folding
heuristic. The prediction is a *computational model* with a simplified energy
function (weighted base-pair maximisation with a minimum hairpin-loop
constraint); it is not a thermodynamic minimum-free-energy prediction and must
not be interpreted as a validated structure.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from app.bioinformatics.sequence.iupac import (
    gc_fraction,
    reverse_complement,
    reverse_transcribe,
    transcribe,
)

#: Watson-Crick and wobble pairs recognised by the folding model.
PAIR_ENERGIES: dict[frozenset[str], float] = {
    frozenset("AU"): -2.0,
    frozenset("UA"): -2.0,
    frozenset("GC"): -3.0,
    frozenset("CG"): -3.0,
    frozenset("GU"): -1.0,
    frozenset("UG"): -1.0,
}
MIN_HAIRPIN_LOOP = 3

_SPLIT, _PAIR, _SKIP_I, _SKIP_J = 1, 2, 3, 4


@dataclass
class TranscriptionResult:
    dna: str
    mrna: str
    coding_dna: str
    template_dna: str
    length: int
    gc_content: float
    reverse_complement: str
    source_molecule: str = "DNA"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def transcribe_sequence(dna: str) -> TranscriptionResult:
    """Produce all standard representations of a nucleotide sequence.

    * ``dna`` - the coding strand (RNA input is converted to DNA first).
    * ``mrna`` - the transcribed messenger RNA (T -> U).
    * ``template_dna`` - the template strand (reverse complement).
    * ``reverse_complement`` - reverse complement of the input.
    * ``gc_content`` - GC percentage of the coding strand.
    """
    upper = dna.upper()
    source = "RNA" if "U" in upper else "DNA"
    if "U" in upper:
        upper = reverse_transcribe(upper)
    mrna = transcribe(upper)
    return TranscriptionResult(
        dna=upper,
        mrna=mrna,
        coding_dna=upper,
        template_dna=reverse_complement(upper),
        length=len(upper),
        gc_content=gc_fraction(upper) * 100.0,
        reverse_complement=reverse_complement(upper),
        source_molecule=source,
    )


@dataclass
class RNAStructure:
    sequence: str
    structure: str
    pair_count: int
    paired_fraction: float
    mfe_proxy: float
    pairs: list[tuple[int, int]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "sequence": self.sequence,
            "structure": self.structure,
            "dot_bracket": self.structure,
            "pair_count": self.pair_count,
            "paired_fraction": self.paired_fraction,
            "mfe_proxy_kcal": self.mfe_proxy,
            "pairs": [list(pair) for pair in self.pairs],
            "algorithm": "Nussinov-style weighted base-pair maximisation",
            "method_note": (
                "Heuristic structure prediction (maximises weighted base pairs with a "
                "minimum hairpin loop). This is not a thermodynamic minimum-free-energy "
                "prediction and is not an experimentally determined structure."
            ),
        }


def _pair_energy(first: str, second: str) -> float | None:
    return PAIR_ENERGIES.get(frozenset((first, second)))


def predict_rna_structure(sequence: str, max_length: int = 400) -> RNAStructure | None:
    """Predict an RNA secondary structure with a Nussinov-style DP.

    Returns ``None`` for sequences longer than ``max_length``, because the
    dynamic program is O(n^2) in memory and O(n^3) in time.
    """
    rna = sequence.upper().replace("T", "U")
    n = len(rna)
    if n == 0 or n > max_length:
        return None

    score = [[0.0] * n for _ in range(n)]
    choice = [[0] * n for _ in range(n)]
    split = [[0] * n for _ in range(n)]

    for span in range(1, n):
        for i in range(0, n - span):
            j = i + span
            best = score[i][j - 1]
            best_choice = _SKIP_J
            if score[i + 1][j] < best:
                best = score[i + 1][j]
                best_choice = _SKIP_I
            best_split = 0
            for k in range(i + 1, j):
                value = score[i][k] + score[k + 1][j]
                if value < best:
                    best = value
                    best_choice = _SPLIT
                    best_split = k
            energy = _pair_energy(rna[i], rna[j])
            if energy is not None and span > MIN_HAIRPIN_LOOP:
                inner = score[i + 1][j - 1] if span > MIN_HAIRPIN_LOOP + 1 else 0.0
                value = energy + inner
                if value < best:
                    best = value
                    best_choice = _PAIR
            score[i][j] = best
            choice[i][j] = best_choice
            split[i][j] = best_split

    pairs: list[tuple[int, int]] = []
    structure = ["."] * n
    stack: list[tuple[int, int]] = [(0, n - 1)] if n > 1 else []
    guard = 0
    limit = 4 * n * n + 16
    while stack and guard < limit:
        guard += 1
        i, j = stack.pop()
        if i >= j:
            continue
        entry = choice[i][j]
        if entry == _PAIR:
            pairs.append((i, j))
            structure[i] = "("
            structure[j] = ")"
            stack.append((i + 1, j - 1))
        elif entry == _SPLIT:
            k = split[i][j]
            if not (i < k < j):
                continue
            stack.append((i, k))
            stack.append((k + 1, j))
        elif entry == _SKIP_I:
            stack.append((i + 1, j))
        elif entry == _SKIP_J:
            stack.append((i, j - 1))

    pairs.sort()
    paired = 2 * len(pairs)
    return RNAStructure(
        sequence=rna,
        structure="".join(structure),
        pair_count=len(pairs),
        paired_fraction=paired / n,
        mfe_proxy=score[0][n - 1] if n > 1 else 0.0,
        pairs=pairs,
    )


def mrna_composition(mrna: str) -> dict[str, Any]:
    """Basic mRNA composition summary used by the transcription view."""
    rna = mrna.upper().replace("T", "U")
    length = len(rna)
    counts = {base: rna.count(base) for base in "ACGU"}
    return {
        "length": length,
        "base_counts": counts,
        "base_frequencies": {base: (counts[base] / length if length else 0.0) for base in counts},
        "gc_content": (
            (counts["G"] + counts["C"])
            / max(1, counts["A"] + counts["C"] + counts["G"] + counts["U"])
            * 100.0
        ),
        "codons": length // 3,
        "trailing_bases": length % 3,
    }


__all__ = [
    "PAIR_ENERGIES",
    "RNAStructure",
    "TranscriptionResult",
    "mrna_composition",
    "predict_rna_structure",
    "transcribe_sequence",
]
