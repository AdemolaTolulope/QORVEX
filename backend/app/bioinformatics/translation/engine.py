"""Transcription and translation engine.

Implements DNA -> mRNA transcription, mRNA -> protein translation in any of
the NCBI genetic codes, six-frame translation, start/stop codon
identification, incomplete-codon handling and ambiguous-codon handling.

Coordinates are always reported on the *forward* strand of the input sequence
(0-based, end-exclusive) so that results from all six frames are directly
comparable.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from app.bioinformatics.sequence.iupac import reverse_complement, transcribe
from app.bioinformatics.translation.genetic_code import get_genetic_code

IncompleteCodonPolicy = Literal["drop", "X", "keep"]


@dataclass
class TranslationResult:
    frame: int
    strand: str
    frame_offset: int
    table_id: int
    dna_length: int
    protein: str
    raw_protein: str
    codons: int
    incomplete_codon: str
    has_start: bool
    start_codon: str | None
    start_position: int | None
    has_terminal_stop: bool
    stop_codon: str | None
    stop_position: int | None
    internal_stops: list[int] = field(default_factory=list)
    ambiguous_codons: int = 0
    status: str = "open"
    to_stop: bool = False

    @property
    def protein_length(self) -> int:
        return len(self.protein)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["protein_length"] = self.protein_length
        payload["frame_label"] = f"{self.strand}{abs(self.frame)}"
        return payload


def transcribe_to_mrna(dna: str) -> str:
    """Transcribe a DNA sequence to mRNA (T -> U), preserving ambiguity codes."""
    return transcribe(dna)


def mrna_to_cdna(mrna: str) -> str:
    """Convert mRNA back to coding DNA (U -> T)."""
    return mrna.upper().replace("U", "T")


def _oriented_sequence(sequence: str, frame: int) -> tuple[str, int, str]:
    """Return ``(sequence_in_translation_order, frame_offset, strand)``."""
    if frame in (1, 2, 3):
        return sequence.upper(), frame - 1, "+"
    if frame in (-1, -2, -3):
        return reverse_complement(sequence), (-frame) - 1, "-"
    raise ValueError(f"Invalid reading frame {frame}; expected one of +1,+2,+3,-1,-2,-3")


def _codon_forward_start(n: int, offset: int, codon_index: int, strand: str) -> int:
    position = offset + 3 * codon_index
    return position if strand == "+" else n - position - 3


def translate(
    sequence: str,
    frame: int = 1,
    table_id: int = 1,
    to_stop: bool = False,
    trim_stop: bool = True,
    incomplete_codon: IncompleteCodonPolicy = "drop",
    start_codons: Literal["table", "atg"] = "table",
    orf_mode: bool = False,
) -> TranslationResult:
    """Translate a nucleotide sequence in a single reading frame.

    Parameters
    ----------
    sequence:
        DNA or RNA nucleotide sequence. RNA is converted to DNA coordinates
        for table lookup.
    frame:
        ``+1``, ``+2``, ``+3`` for the forward strand or ``-1``, ``-2``, ``-3``
        for the reverse-complement strand.
    table_id:
        NCBI genetic code table identifier.
    to_stop:
        Stop translation at the first stop codon.
    trim_stop:
        Remove a terminal ``*`` from :attr:`TranslationResult.protein`.
    incomplete_codon:
        How to treat 1-2 trailing nucleotides: ``"drop"`` (default),
        ``"X"`` (append an unknown residue) or ``"keep"`` (report only).
    start_codons:
        Which codons count as start codons for start-codon identification:
        all start codons of the genetic code (``"table"``) or only ``ATG``.
    orf_mode:
        When ``True``, translation stops at the first in-frame stop codon even
        if it is not the final codon of the frame. This is the CDS/ORF
        interpretation used by the ORF explorer: downstream sequence in the
        same frame (for example a 3' UTR) is not translated.
    """
    if incomplete_codon not in ("drop", "X", "keep"):
        raise ValueError("incomplete_codon must be 'drop', 'X' or 'keep'")
    code = get_genetic_code(table_id)
    oriented, offset, strand = _oriented_sequence(sequence, frame)
    n = len(sequence)
    usable = n - offset
    if usable < 0:
        usable = 0
    n_codons = usable // 3
    leftover = oriented[offset + 3 * n_codons : offset + usable]

    forward = code.forward_table
    stops = code.stop_codons
    starts = frozenset({"ATG"}) if start_codons == "atg" else code.start_codons
    translate_codon = code.translate_codon

    amino_acids: list[str] = []
    for index in range(n_codons):
        position = offset + 3 * index
        codon = oriented[position : position + 3]
        amino_acid = forward.get(codon)
        if amino_acid is None:
            amino_acid = "*" if codon in stops else translate_codon(codon)
        amino_acids.append(amino_acid)

    truncated_at_stop = False
    if to_stop or orf_mode:
        try:
            first_stop = amino_acids.index("*")
        except ValueError:
            first_stop = -1
        if first_stop >= 0:
            amino_acids = amino_acids[: first_stop + 1]
            truncated_at_stop = True

    raw_protein = "".join(amino_acids)
    ambiguous_codons = raw_protein.count("X")

    start_index: int | None = None
    start_codon: str | None = None
    for index, amino_acid in enumerate(amino_acids):
        position = offset + 3 * index
        codon = oriented[position : position + 3]
        if codon in starts:
            start_index = index
            start_codon = codon
            break

    internal_stops = [i for i, aa in enumerate(amino_acids) if aa == "*"]
    has_terminal_stop = bool(amino_acids) and amino_acids[-1] == "*"
    stop_codon: str | None = None
    stop_position: int | None = None
    if has_terminal_stop:
        stop_index = len(amino_acids) - 1
        position = offset + 3 * stop_index
        stop_codon = oriented[position : position + 3]
        stop_position = _codon_forward_start(n, offset, stop_index, strand)
    if has_terminal_stop:
        internal_stops = internal_stops[:-1]

    protein = raw_protein
    if trim_stop and has_terminal_stop:
        protein = protein[:-1]
    if incomplete_codon == "X" and leftover:
        protein += "X"
        raw_protein += "X"

    if start_index is not None and has_terminal_stop:
        status = "complete"
    elif start_index is not None:
        status = "partial_3prime"
    elif has_terminal_stop:
        status = "partial_5prime"
    else:
        status = "open"

    return TranslationResult(
        frame=frame,
        strand=strand,
        frame_offset=offset,
        table_id=table_id,
        dna_length=n,
        protein=protein,
        raw_protein=raw_protein,
        codons=n_codons,
        incomplete_codon=leftover,
        has_start=start_index is not None,
        start_codon=start_codon,
        start_position=(
            _codon_forward_start(n, offset, start_index, strand) if start_index is not None else None
        ),
        has_terminal_stop=has_terminal_stop,
        stop_codon=stop_codon,
        stop_position=stop_position,
        internal_stops=internal_stops,
        ambiguous_codons=ambiguous_codons,
        status=status,
        to_stop=truncated_at_stop,
    )


def six_frame_translation(
    sequence: str,
    table_id: int = 1,
    to_stop: bool = False,
    trim_stop: bool = True,
    incomplete_codon: IncompleteCodonPolicy = "drop",
    start_codons: Literal["table", "atg"] = "table",
    orf_mode: bool = False,
) -> list[TranslationResult]:
    """Translate a sequence in all six reading frames.

    ``orf_mode=True`` applies the CDS/ORF interpretation (stop at the first
    in-frame stop codon) in every frame.
    """
    return [
        translate(
            sequence,
            frame=frame,
            table_id=table_id,
            to_stop=to_stop,
            trim_stop=trim_stop,
            incomplete_codon=incomplete_codon,
            start_codons=start_codons,
            orf_mode=orf_mode,
        )
        for frame in (1, 2, 3, -1, -2, -3)
    ]


def find_codons(
    sequence: str,
    frame: int,
    table_id: int = 1,
    kind: Literal["start", "stop"] = "start",
    start_codons: Literal["table", "atg"] = "table",
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Locate start or stop codons in a reading frame.

    Each hit reports forward-strand coordinates (``start``/``end``), the codon
    and its index within the frame. Ambiguous codons are never reported.
    """
    code = get_genetic_code(table_id)
    oriented, offset, strand = _oriented_sequence(sequence, frame)
    n = len(sequence)
    n_codons = max(0, (n - offset) // 3)
    if kind == "start":
        targets = frozenset({"ATG"}) if start_codons == "atg" else code.start_codons
    elif kind == "stop":
        targets = code.stop_codons
    else:
        raise ValueError("kind must be 'start' or 'stop'")

    hits: list[dict[str, Any]] = []
    for index in range(n_codons):
        position = offset + 3 * index
        codon = oriented[position : position + 3]
        if codon in targets:
            start = _codon_forward_start(n, offset, index, strand)
            hits.append(
                {
                    "codon_index": index,
                    "codon": codon,
                    "start": start,
                    "end": start + 3,
                    "strand": strand,
                    "frame": frame,
                }
            )
            if limit is not None and len(hits) >= limit:
                break
    return hits


__all__ = [
    "TranslationResult",
    "find_codons",
    "mrna_to_cdna",
    "six_frame_translation",
    "transcribe_to_mrna",
    "translate",
]
