"""Genetic code tables.

Biopython supplies the authoritative NCBI genetic-code tables. The standard
code (NCBI table 1) is additionally written out in this module so that the
translation engine can be validated against an independent source in the test
suite.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from Bio.Data import CodonTable

from app.bioinformatics.sequence.iupac import IUPAC_DNA

# NCBI Genetic Code table 1 (Standard), written out independently of Biopython.
STANDARD_CODON_TABLE: dict[str, str] = {
    "TTT": "F", "TTC": "F", "TTA": "L", "TTG": "L",
    "CTT": "L", "CTC": "L", "CTA": "L", "CTG": "L",
    "ATT": "I", "ATC": "I", "ATA": "I", "ATG": "M",
    "GTT": "V", "GTC": "V", "GTA": "V", "GTG": "V",
    "TCT": "S", "TCC": "S", "TCA": "S", "TCG": "S",
    "CCT": "P", "CCC": "P", "CCA": "P", "CCG": "P",
    "ACT": "T", "ACC": "T", "ACA": "T", "ACG": "T",
    "GCT": "A", "GCC": "A", "GCA": "A", "GCG": "A",
    "TAT": "Y", "TAC": "Y", "TAA": "*", "TAG": "*",
    "CAT": "H", "CAC": "H", "CAA": "Q", "CAG": "Q",
    "AAT": "N", "AAC": "N", "AAA": "K", "AAG": "K",
    "GAT": "D", "GAC": "D", "GAA": "E", "GAG": "E",
    "TGT": "C", "TGC": "C", "TGA": "*", "TGG": "W",
    "CGT": "R", "CGC": "R", "CGA": "R", "CGG": "R",
    "AGT": "S", "AGC": "S", "AGA": "R", "AGG": "R",
    "GGT": "G", "GGC": "G", "GGA": "G", "GGG": "G",
}

#: NCBI table id -> short human-readable description (for UI selection).
GENETIC_CODE_DESCRIPTIONS: dict[int, str] = {
    1: "Standard",
    2: "Vertebrate mitochondrial",
    3: "Yeast mitochondrial",
    4: "Mold, protozoan and coelenterate mitochondrial",
    5: "Invertebrate mitochondrial",
    6: "Ciliate, dasycladacean and hexamita nuclear",
    9: "Echinoderm and flatworm mitochondrial",
    10: "Euplotid nuclear",
    11: "Bacterial, archaeal and plant plastid",
    12: "Alternative yeast nuclear",
    13: "Ascidian mitochondrial",
    14: "Alternative flatworm mitochondrial",
    15: "Blepharisma nuclear",
    16: "Chlorophycean mitochondrial",
    21: "Trematode mitochondrial",
    22: "Scenedesmus obliquus mitochondrial",
    23: "Thraustochytrium mitochondrial",
    24: "Rhabdopleuridae mitochondrial",
    25: "Candidate division SR1 and Gracilibacteria",
    26: "Pachysolen tannophilus nuclear",
    29: "Mesodinium nuclear",
    30: "Peritrich nuclear",
    31: "Blastocrithidia nuclear",
    33: "Cephalodiscidae mitochondrial",
}


@dataclass(frozen=True)
class GeneticCode:
    table_id: int
    names: tuple[str, ...]
    forward_table: dict[str, str]
    stop_codons: frozenset[str]
    start_codons: frozenset[str]

    def translate_codon(self, codon: str) -> str:
        """Translate a single codon.

        * Sense codons return their amino acid.
        * Stop codons return ``"*"``.
        * Codons containing IUPAC ambiguity return the encoded amino acid when
          every compatible concrete codon encodes the same residue, otherwise
          ``"X"``. A codon whose compatible set consists only of stop codons is
          reported as ``"X"`` (uncertain termination) rather than ``"*"``.
        * Invalid characters return ``"X"``.
        """
        if len(codon) != 3:
            raise ValueError(f"Codon must contain exactly 3 nucleotides, got {codon!r}")
        concrete = codon.upper().replace("U", "T")
        amino_acid = self.forward_table.get(concrete)
        if amino_acid is not None:
            return amino_acid
        if concrete in self.stop_codons:
            return "*"
        try:
            options = [IUPAC_DNA[base] for base in concrete]
        except KeyError:
            return "X"
        possible: set[str] = set()
        for b1 in options[0]:
            for b2 in options[1]:
                for b3 in options[2]:
                    possible.add(self.forward_table.get(b1 + b2 + b3, "*"))
        if len(possible) == 1 and "*" not in possible:
            return possible.pop()
        return "X"

    def is_stop(self, codon: str) -> bool:
        return codon.upper().replace("U", "T") in self.stop_codons

    def is_start(self, codon: str) -> bool:
        return codon.upper().replace("U", "T") in self.start_codons

    def to_dict(self) -> dict[str, Any]:
        return {
            "table_id": self.table_id,
            "names": list(self.names),
            "description": GENETIC_CODE_DESCRIPTIONS.get(self.table_id, self.names[0]),
            "stop_codons": sorted(self.stop_codons),
            "start_codons": sorted(self.start_codons),
        }


@lru_cache(maxsize=None)
def get_genetic_code(table_id: int = 1) -> GeneticCode:
    try:
        table = CodonTable.unambiguous_dna_by_id[table_id]
    except KeyError as exc:
        available = ", ".join(str(i) for i in sorted(CodonTable.unambiguous_dna_by_id))
        raise ValueError(
            f"Unknown NCBI genetic code table {table_id}. Available tables: {available}"
        ) from exc
    return GeneticCode(
        table_id=table_id,
        names=tuple(table.names),
        forward_table=dict(table.forward_table),
        stop_codons=frozenset(table.stop_codons),
        start_codons=frozenset(table.start_codons),
    )


def list_genetic_codes() -> list[dict[str, Any]]:
    codes = []
    for table_id in sorted(CodonTable.unambiguous_dna_by_id):
        code = get_genetic_code(table_id)
        entry = code.to_dict()
        entry["is_standard"] = table_id == 1
        codes.append(entry)
    return codes


__all__ = [
    "GENETIC_CODE_DESCRIPTIONS",
    "STANDARD_CODON_TABLE",
    "GeneticCode",
    "get_genetic_code",
    "list_genetic_codes",
]
