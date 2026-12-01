"""IUPAC nucleotide ambiguity codes and low-level sequence primitives.

The tables in this module are written out explicitly so that the core
operations (reverse complement, transcription, ambiguity expansion) do not
depend on any third-party library. Biopython is used elsewhere as a
foundational dependency and is used to cross-validate these operations in the
test suite.
"""

from __future__ import annotations

from typing import Dict, FrozenSet

DNA_BASES = "ACGT"
RNA_BASES = "ACGU"

_DNA_EXPANSION: Dict[str, str] = {
    "A": "A",
    "C": "C",
    "G": "G",
    "T": "T",
    "R": "AG",
    "Y": "CT",
    "S": "GC",
    "W": "AT",
    "K": "GT",
    "M": "AC",
    "B": "CGT",
    "D": "AGT",
    "H": "ACT",
    "V": "ACG",
    "N": "ACGT",
}

_RNA_EXPANSION: Dict[str, str] = {
    key.replace("T", "U"): value.replace("T", "U")
    for key, value in _DNA_EXPANSION.items()
}

IUPAC_DNA: Dict[str, FrozenSet[str]] = {k: frozenset(v) for k, v in _DNA_EXPANSION.items()}
IUPAC_RNA: Dict[str, FrozenSet[str]] = {k: frozenset(v) for k, v in _RNA_EXPANSION.items()}

_DNA_COMPLEMENT: Dict[str, str] = {
    "A": "T",
    "C": "G",
    "G": "C",
    "T": "A",
    "R": "Y",
    "Y": "R",
    "S": "S",
    "W": "W",
    "K": "M",
    "M": "K",
    "B": "V",
    "V": "B",
    "D": "H",
    "H": "D",
    "N": "N",
}
_RNA_COMPLEMENT: Dict[str, str] = {
    k.replace("T", "U"): v.replace("T", "U") for k, v in _DNA_COMPLEMENT.items()
}

_DNA_COMPLEMENT_TABLE = str.maketrans(_DNA_COMPLEMENT)
_RNA_COMPLEMENT_TABLE = str.maketrans(_RNA_COMPLEMENT)

AMBIGUOUS_CODES = "RYSWKMBDHVN"


def _normalise_molecule(molecule: str) -> str:
    mol = molecule.strip().upper()
    if mol in ("DNA", "RNA"):
        return mol
    raise ValueError(f"Unsupported molecule type: {molecule!r} (expected 'DNA' or 'RNA')")


def iupac_table(molecule: str = "DNA") -> Dict[str, FrozenSet[str]]:
    return IUPAC_RNA if _normalise_molecule(molecule) == "RNA" else IUPAC_DNA


def is_valid_nucleotide(character: str, molecule: str = "DNA") -> bool:
    """Return True if ``character`` is a valid IUPAC nucleotide symbol."""
    return character.upper() in iupac_table(molecule)


def is_ambiguous(character: str, molecule: str = "DNA") -> bool:
    return character.upper() in AMBIGUOUS_CODES


def expand_base(character: str, molecule: str = "DNA") -> FrozenSet[str]:
    """Return the set of concrete bases represented by an IUPAC symbol."""
    table = iupac_table(molecule)
    try:
        return table[character.upper()]
    except KeyError as exc:  # pragma: no cover - defensive
        raise ValueError(f"Invalid IUPAC nucleotide symbol: {character!r}") from exc


def complement_base(character: str, molecule: str = "DNA") -> str:
    table = _RNA_COMPLEMENT if _normalise_molecule(molecule) == "RNA" else _DNA_COMPLEMENT
    try:
        return table[character.upper()]
    except KeyError as exc:  # pragma: no cover - defensive
        raise ValueError(f"Invalid IUPAC nucleotide symbol: {character!r}") from exc


def complement(sequence: str, molecule: str = "DNA") -> str:
    """Return the base-by-base complement (not reversed)."""
    table = _RNA_COMPLEMENT_TABLE if _normalise_molecule(molecule) == "RNA" else _DNA_COMPLEMENT_TABLE
    return sequence.upper().translate(table)


def reverse_complement(sequence: str, molecule: str = "DNA") -> str:
    """Return the reverse complement, preserving IUPAC ambiguity semantics."""
    return complement(sequence, molecule)[::-1]


def transcribe(dna: str) -> str:
    """DNA -> RNA (T -> U). Ambiguity symbols are preserved.

    The input must not contain ``U``; use :func:`reverse_transcribe` for RNA.
    """
    upper = dna.upper()
    if "U" in upper:
        raise ValueError("transcribe() expects a DNA sequence without uracil")
    return upper.replace("T", "U")


def reverse_transcribe(rna: str) -> str:
    """RNA -> DNA (U -> T). Ambiguity symbols are preserved."""
    upper = rna.upper()
    if "T" in upper:
        raise ValueError("reverse_transcribe() expects an RNA sequence without thymine")
    return upper.replace("U", "T")


def gc_fraction(sequence: str) -> float:
    """GC fraction (0-1) computed over unambiguous bases only."""
    upper = sequence.upper()
    gc = upper.count("G") + upper.count("C")
    at = upper.count("A") + upper.count("T") + upper.count("U")
    total = gc + at
    return gc / total if total else 0.0
