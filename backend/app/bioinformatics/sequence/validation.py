"""Sequence ingestion, parsing and validation.

Design principles:

* The original input is always preserved. Normalisation (upper-casing,
  whitespace removal, explicit U/T conversion) produces a *separate*
  representation and is reported as a transformation.
* Invalid characters are never silently removed or replaced; they are
  reported with counts and positions.
* IUPAC ambiguity symbols are recognised and quantified.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Literal

from app.bioinformatics.sequence.iupac import (
    AMBIGUOUS_CODES,
    DNA_BASES,
    IUPAC_DNA,
    IUPAC_RNA,
    RNA_BASES,
)
from app.core.errors import SequenceInputError

MoleculeType = Literal["DNA", "RNA"]

_WHITESPACE_RE = re.compile(r"\s+")
_N_RUN_RE = re.compile(r"N+")


@dataclass
class SequenceRecord:
    """A single sequence as supplied by the user."""

    id: str
    description: str
    sequence: str
    source: str = "paste"

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.sequence.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "sequence": self.sequence,
            "source": self.source,
            "length": len(self.sequence),
            "sha256": self.sha256,
        }


@dataclass
class SequenceValidation:
    molecule_type: str
    is_valid: bool
    length: int
    invalid_characters: dict[str, int] = field(default_factory=dict)
    invalid_positions: list[int] = field(default_factory=list)
    ambiguous_counts: dict[str, int] = field(default_factory=dict)
    ambiguous_fraction: float = 0.0
    lowercase_count: int = 0
    n_run_count: int = 0
    longest_n_run: int = 0
    gc_content: float | None = None
    at_content: float | None = None
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_fasta(text: str) -> list[SequenceRecord]:
    """Parse one or more FASTA records.

    Raises :class:`SequenceInputError` for malformed input. Sequence content is
    returned exactly as supplied (minus line breaks and surrounding spaces).
    """
    if not text or not text.strip():
        raise SequenceInputError("No sequence content was provided.")

    stripped = text.lstrip()
    if not stripped.startswith(">"):
        raise SequenceInputError(
            "FASTA input must begin with a '>' header line.", {"first_characters": stripped[:40]}
        )

    records: list[SequenceRecord] = []
    current_id: str | None = None
    current_desc = ""
    chunks: list[str] = []

    def flush() -> None:
        if current_id is None:
            return
        sequence = "".join(chunks)
        if not sequence:
            raise SequenceInputError(
                f"FASTA record '{current_id}' does not contain any sequence characters."
            )
        records.append(SequenceRecord(current_id, current_desc, sequence, source="fasta"))

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith(">"):
            flush()
            header = line[1:].strip()
            if not header:
                raise SequenceInputError(f"Empty FASTA header at line {line_no}.")
            parts = header.split(None, 1)
            current_id = parts[0]
            current_desc = parts[1].strip() if len(parts) > 1 else ""
            chunks = []
        else:
            if current_id is None:
                raise SequenceInputError(
                    f"Sequence data at line {line_no} appears before any FASTA header."
                )
            chunks.append(_WHITESPACE_RE.sub("", line))
    flush()

    if not records:
        raise SequenceInputError("No FASTA records were found in the input.")

    seen: dict[str, int] = {}
    for record in records:
        seen[record.id] = seen.get(record.id, 0) + 1
    duplicates = sorted(identifier for identifier, count in seen.items() if count > 1)
    if duplicates:
        raise SequenceInputError(
            "Duplicate FASTA identifiers found.", {"duplicate_ids": duplicates}
        )
    return records


def parse_sequence_input(text: str, source: str = "paste") -> list[SequenceRecord]:
    """Parse either raw sequence text or FASTA text into records."""
    if not text or not text.strip():
        raise SequenceInputError("No sequence content was provided.")
    if text.lstrip().startswith(">"):
        records = parse_fasta(text)
        for record in records:
            record.source = source
        return records
    sequence = _WHITESPACE_RE.sub("", text)
    return [SequenceRecord("seq_1", "", sequence, source=source)]


def detect_molecule_type(sequence: str) -> tuple[str, list[str]]:
    """Infer DNA/RNA from the presence of T and/or U.

    Returns ``(molecule_type, notes)`` where molecule_type is one of
    ``"DNA"``, ``"RNA"``, ``"mixed"`` or ``"unknown"``.
    """
    upper = sequence.upper()
    t_count = upper.count("T")
    u_count = upper.count("U")
    if t_count and u_count:
        return "mixed", [
            f"Sequence contains both thymine ({t_count}) and uracil ({u_count}); "
            "a single molecule type cannot be inferred."
        ]
    if u_count:
        return "RNA", []
    if t_count:
        return "DNA", []
    return "unknown", [
        "No thymine or uracil detected; the molecule type cannot be inferred from "
        "composition. DNA is assumed unless RNA is selected explicitly."
    ]


def validate_sequence(sequence: str, molecule: str = "auto") -> SequenceValidation:
    """Validate a nucleotide sequence and compute basic composition statistics.

    ``molecule`` may be ``"auto"``, ``"DNA"`` or ``"RNA"``. The function never
    modifies the input.
    """
    if not isinstance(sequence, str):  # pragma: no cover - defensive
        raise SequenceInputError("Sequence must be a string.")

    compact = _WHITESPACE_RE.sub("", sequence)
    length = len(compact)
    warnings: list[str] = []
    errors: list[str] = []

    if length == 0:
        return SequenceValidation(
            molecule_type="unknown",
            is_valid=False,
            length=0,
            errors=["The sequence is empty."],
        )

    notes: list[str] = []
    if molecule.lower() == "auto":
        detected, notes = detect_molecule_type(compact)
        if detected == "mixed":
            errors.extend(notes)
            molecule_type = "unknown"
            table = IUPAC_DNA
        else:
            molecule_type = "DNA" if detected == "unknown" else detected
            table = IUPAC_RNA if molecule_type == "RNA" else IUPAC_DNA
            warnings.extend(notes)
    else:
        molecule_type = molecule.upper()
        if molecule_type not in ("DNA", "RNA"):
            raise SequenceInputError(
                f"Unsupported molecule type '{molecule}'. Use 'auto', 'DNA' or 'RNA'."
            )
        table = IUPAC_RNA if molecule_type == "RNA" else IUPAC_DNA
        other = "T" if molecule_type == "RNA" else "U"
        if other in compact.upper():
            other_name = "thymine" if other == "T" else "uracil"
            errors.append(
                f"Sequence contains {other_name} ('{other}') but was submitted as {molecule_type}. "
                "Select the correct molecule type or convert the sequence explicitly."
            )

    upper = compact.upper()
    invalid_counts: dict[str, int] = {}
    invalid_positions: list[int] = []
    ambiguous_counts: dict[str, int] = {}
    lowercase_count = sum(1 for ch in compact if ch.islower())

    for index, ch in enumerate(upper):
        if ch in table:
            if ch in AMBIGUOUS_CODES:
                ambiguous_counts[ch] = ambiguous_counts.get(ch, 0) + 1
        else:
            invalid_counts[ch] = invalid_counts.get(ch, 0) + 1
            if len(invalid_positions) < 100:
                invalid_positions.append(index)

    if invalid_counts:
        pretty = ", ".join(f"'{ch}' (x{count})" for ch, count in sorted(invalid_counts.items()))
        errors.append(f"Sequence contains invalid characters for {molecule_type}: {pretty}.")

    if lowercase_count:
        warnings.append(
            f"{lowercase_count} lowercase character(s) were detected; they are interpreted "
            "as uppercase during analysis (soft-masked sequence)."
        )

    unambiguous = sum(upper.count(base) for base in ("A", "C", "G")) + upper.count(
        "T" if molecule_type != "RNA" else "U"
    )
    gc = upper.count("G") + upper.count("C")
    at = unambiguous - gc
    gc_content = (gc / unambiguous * 100.0) if unambiguous else None
    at_content = (at / unambiguous * 100.0) if unambiguous else None

    n_runs = _N_RUN_RE.findall(upper)
    ambiguous_total = sum(ambiguous_counts.values())
    if ambiguous_total:
        codes = ", ".join(f"{code}={count}" for code, count in sorted(ambiguous_counts.items()))
        warnings.append(
            f"Sequence contains {ambiguous_total} ambiguous position(s) ({codes}); "
            "these are excluded from unambiguous composition statistics and reported as X "
            "in translations where the encoded residue cannot be resolved."
        )
    if unambiguous == 0 and not invalid_counts:
        errors.append("Sequence contains no unambiguous nucleotides.")

    return SequenceValidation(
        molecule_type=molecule_type,
        is_valid=not errors,
        length=length,
        invalid_characters=invalid_counts,
        invalid_positions=invalid_positions,
        ambiguous_counts=ambiguous_counts,
        ambiguous_fraction=ambiguous_total / length if length else 0.0,
        lowercase_count=lowercase_count,
        n_run_count=len(n_runs),
        longest_n_run=max((len(run) for run in n_runs), default=0),
        gc_content=gc_content,
        at_content=at_content,
        warnings=warnings,
        errors=errors,
    )


def normalize_sequence(sequence: str, molecule: MoleculeType) -> tuple[str, list[str]]:
    """Return an analysis-ready representation and a list of transformations.

    Transformations are limited to upper-casing, whitespace removal and an
    explicit U/T conversion when the requested molecule type differs from the
    one implied by the sequence.
    """
    transformations: list[str] = []
    compact = _WHITESPACE_RE.sub("", sequence)
    if compact != sequence:
        transformations.append("removed_whitespace")
    upper = compact.upper()
    if upper != compact:
        transformations.append("uppercased")
    if molecule == "DNA" and "U" in upper and "T" not in upper:
        upper = upper.replace("U", "T")
        transformations.append("converted_U_to_T")
    elif molecule == "RNA" and "T" in upper and "U" not in upper:
        upper = upper.replace("T", "U")
        transformations.append("converted_T_to_U")
    return upper, transformations


def prepare_records(
    text: str, molecule: str = "auto", source: str = "paste"
) -> list[dict[str, Any]]:
    """Parse, validate and normalise sequence input.

    Returns a list of dictionaries with the original sequence, the normalised
    sequence, validation results and transformations. Invalid records are
    returned with ``is_valid=False`` so that the caller can report them; they
    are never silently repaired.
    """
    records = parse_sequence_input(text, source=source)
    prepared: list[dict[str, Any]] = []
    for record in records:
        validation = validate_sequence(record.sequence, molecule=molecule)
        if validation.molecule_type in ("DNA", "RNA"):
            normalized, transformations = normalize_sequence(
                record.sequence, validation.molecule_type  # type: ignore[arg-type]
            )
        else:
            normalized, transformations = record.sequence.upper(), ["uppercased"]
        prepared.append(
            {
                "id": record.id,
                "description": record.description,
                "source": record.source,
                "original_sequence": record.sequence,
                "normalized_sequence": normalized,
                "transformations": transformations,
                "sha256": record.sha256,
                "validation": validation.to_dict(),
            }
        )
    return prepared


def fasta_string(records: Iterable[tuple[str, str, str]], line_width: int = 70) -> str:
    """Serialise ``(id, description, sequence)`` tuples as FASTA text."""
    lines: list[str] = []
    for identifier, description, sequence in records:
        header = identifier if not description else f"{identifier} {description}"
        lines.append(f">{header}")
        for start in range(0, len(sequence), line_width):
            lines.append(sequence[start : start + line_width])
    return "\n".join(lines) + "\n"


__all__ = [
    "SequenceRecord",
    "SequenceValidation",
    "detect_molecule_type",
    "fasta_string",
    "normalize_sequence",
    "parse_fasta",
    "parse_sequence_input",
    "prepare_records",
    "validate_sequence",
    "DNA_BASES",
    "RNA_BASES",
]
