"""Protein characterisation engine.

Every physicochemical property is computed by an explicit, documented
implementation in this module. When ``validate_with_biopython`` is enabled the
results are additionally cross-checked against Biopython's ``ProteinAnalysis``
and the absolute differences are returned so that the agreement is visible to
the user.

Sources for the constants and formulae:

* Average and monoisotopic residue masses: IUPAC/Expasy residue tables.
* Kyte & Doolittle (1982) hydropathy scale.
* Bjellqvist et al. (1994) pKa values for the isoelectric point (as used by
  ExPASy ProtParam).
* Guruprasad et al. (1990) dipeptide instability weight values (table taken
  from Biopython's ``ProtParamData.DIWV``).
* Pace et al. (1995) molar extinction coefficients.
* Ikai (1980) aliphatic index.
* Secondary-structure propensities: residue-set fractions after Haimov &
  Srebnik (2016) for helix, Hutchinson & Thornton (1994) for turn and Kim &
  Berg (1993) for sheet, matching Biopython's ``ProteinAnalysis`` method.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Any

from Bio.SeqUtils import ProtParamData

AMINO_ACIDS = "ACDEFGHIKLMNPQRSTVWY"

AVERAGE_RESIDUE_MASS: dict[str, float] = {
    "A": 71.0788, "R": 156.1875, "N": 114.1038, "D": 115.0886, "C": 103.1388,
    "E": 129.1155, "Q": 128.1307, "G": 57.0519, "H": 137.1411, "I": 113.1594,
    "L": 113.1594, "K": 128.1741, "M": 131.1926, "F": 147.1766, "P": 97.1167,
    "S": 87.0782, "T": 101.1051, "W": 186.2132, "Y": 163.1760, "V": 99.1326,
}
MONOISOTOPIC_RESIDUE_MASS: dict[str, float] = {
    "A": 71.037114, "R": 156.101111, "N": 114.042927, "D": 115.026943, "C": 103.009185,
    "E": 129.042593, "Q": 128.058578, "G": 57.021464, "H": 137.058912, "I": 113.084064,
    "L": 113.084064, "K": 128.094963, "M": 131.040485, "F": 147.068414, "P": 97.052764,
    "S": 87.032028, "T": 101.047679, "W": 186.079313, "Y": 163.063329, "V": 99.068414,
}
WATER_MASS_AVERAGE = 18.01528
WATER_MASS_MONOISOTOPIC = 18.010565

KYTE_DOOLITTLE: dict[str, float] = {
    "I": 4.5, "V": 4.2, "L": 3.8, "F": 2.8, "C": 2.5, "M": 1.9, "A": 1.8,
    "G": -0.4, "T": -0.7, "S": -0.8, "W": -0.9, "Y": -1.3, "P": -1.6,
    "H": -3.2, "E": -3.5, "Q": -3.5, "D": -3.5, "N": -3.5, "K": -3.9, "R": -4.5,
}

#: Side-chain pKa values (Bjellqvist et al., 1994).
PKA_SIDE_CHAIN: dict[str, float] = {
    "D": 4.05, "E": 4.45, "C": 9.0, "Y": 10.0, "H": 5.98, "K": 10.0, "R": 12.0,
}
#: N-terminal pKa depends on the first residue.
PKA_N_TERMINUS: dict[str, float] = {
    "A": 7.59, "M": 7.0, "S": 6.93, "P": 8.36, "T": 6.82, "V": 7.44, "E": 7.7,
}
PKA_N_TERMINUS_DEFAULT = 7.5
#: C-terminal pKa depends on the last residue.
PKA_C_TERMINUS: dict[str, float] = {"D": 4.55, "E": 4.75}
PKA_C_TERMINUS_DEFAULT = 3.55

#: Residue classes used for the hydrophobic / polar / charged composition.
HYDROPHOBIC_RESIDUES = frozenset("AVILMFWYC")
POLAR_RESIDUES = frozenset("STNQPG")
CHARGED_RESIDUES = frozenset("DEKRH")

DIWV: dict[str, float] = dict(ProtParamData.DIWV)

#: Residue sets used for secondary-structure propensity fractions.
HELIX_RESIDUES = frozenset("EMALK")  # Haimov & Srebnik (2016)
TURN_RESIDUES = frozenset("NPGSD")  # Hutchinson & Thornton (1994)
SHEET_RESIDUES = frozenset("VIYFWLT")  # Kim & Berg (1993)


def clean_protein_sequence(sequence: str) -> tuple[str, dict[str, int]]:
    """Return the standard-residue subsequence and counts of other symbols."""
    upper = sequence.upper().rstrip("*")
    counts = Counter(ch for ch in upper if ch not in AMINO_ACIDS)
    clean = "".join(ch for ch in upper if ch in AMINO_ACIDS)
    return clean, dict(sorted(counts.items()))


def amino_acid_composition(sequence: str) -> dict[str, int]:
    counts = Counter(sequence)
    return {aa: counts.get(aa, 0) for aa in AMINO_ACIDS}


def amino_acid_frequency(sequence: str) -> dict[str, float]:
    length = len(sequence)
    composition = amino_acid_composition(sequence)
    return {aa: (count / length if length else 0.0) for aa, count in composition.items()}


def molecular_weight(sequence: str) -> dict[str, float]:
    """Average and monoisotopic molecular weight in Daltons."""
    if not sequence:
        return {"average_da": 0.0, "monoisotopic_da": 0.0}
    average = sum(AVERAGE_RESIDUE_MASS[aa] for aa in sequence) + WATER_MASS_AVERAGE
    mono = sum(MONOISOTOPIC_RESIDUE_MASS[aa] for aa in sequence) + WATER_MASS_MONOISOTOPIC
    return {"average_da": average, "monoisotopic_da": mono}


def net_charge(sequence: str, ph: float = 7.4) -> float:
    """Net charge at a given pH using the Bjellqvist pKa set."""
    if not sequence:
        return 0.0
    charge = 0.0
    # N-terminus (base)
    pka_n = PKA_N_TERMINUS.get(sequence[0], PKA_N_TERMINUS_DEFAULT)
    charge += 1.0 / (1.0 + 10 ** (ph - pka_n))
    # C-terminus (acid)
    pka_c = PKA_C_TERMINUS.get(sequence[-1], PKA_C_TERMINUS_DEFAULT)
    charge -= 1.0 / (1.0 + 10 ** (pka_c - ph))
    # Side chains
    counts = Counter(sequence)
    for residue, pka in PKA_SIDE_CHAIN.items():
        count = counts.get(residue, 0)
        if not count:
            continue
        if residue in ("D", "E", "C", "Y"):  # acids
            charge -= count / (1.0 + 10 ** (pka - ph))
        else:  # bases: H, K, R
            charge += count / (1.0 + 10 ** (ph - pka))
    return charge


def isoelectric_point(sequence: str, precision: float = 1e-4) -> float:
    """Theoretical pI by bisection on the net-charge function."""
    if not sequence:
        return 0.0
    low, high = 0.0, 14.0
    while high - low > precision:
        mid = (low + high) / 2.0
        if net_charge(sequence, mid) > 0:
            low = mid
        else:
            high = mid
    return (low + high) / 2.0


def instability_index(sequence: str) -> float:
    """Guruprasad instability index (values > 40 suggest instability)."""
    length = len(sequence)
    if length < 2:
        return 0.0
    total = 0.0
    for index in range(length - 1):
        total += DIWV.get(sequence[index], {}).get(sequence[index + 1], 0.0)
    return (10.0 / length) * total


def gravy(sequence: str) -> float:
    """Grand average of hydropathicity (Kyte & Doolittle)."""
    if not sequence:
        return 0.0
    return sum(KYTE_DOOLITTLE[aa] for aa in sequence) / len(sequence)


def aromaticity(sequence: str) -> float:
    """Fraction of aromatic residues (F, W, Y)."""
    if not sequence:
        return 0.0
    return sum(sequence.count(aa) for aa in "FWY") / len(sequence)


def aliphatic_index(sequence: str) -> float:
    """Ikai aliphatic index."""
    length = len(sequence)
    if not length:
        return 0.0
    a = sequence.count("A")
    v = sequence.count("V")
    i = sequence.count("I")
    l = sequence.count("L")
    return 100.0 * (a + 2.9 * v + 3.9 * (i + l)) / length


def extinction_coefficient(sequence: str) -> dict[str, float]:
    """Molar extinction coefficient at 280 nm (Pace et al., 1995).

    ``reduced`` assumes all cysteine residues are reduced; ``oxidized``
    assumes every pair of cysteines forms a disulfide bond.
    """
    tryptophan = sequence.count("W")
    tyrosine = sequence.count("Y")
    cysteine = sequence.count("C")
    reduced = 5500.0 * tryptophan + 1490.0 * tyrosine
    oxidized = reduced + 125.0 * (cysteine // 2)
    return {
        "reduced_m_per_cm": reduced,
        "oxidized_m_per_cm": oxidized,
        "tryptophan": tryptophan,
        "tyrosine": tyrosine,
        "cysteine": cysteine,
        "disulfide_pairs_max": cysteine // 2,
    }


def charged_composition(sequence: str) -> dict[str, Any]:
    length = len(sequence)
    negative = sequence.count("D") + sequence.count("E")
    positive = sequence.count("K") + sequence.count("R")
    histidine = sequence.count("H")
    return {
        "negative_residues": negative,
        "positive_residues": positive,
        "histidine_residues": histidine,
        "charged_fraction": (negative + positive + histidine) / length if length else 0.0,
        "net_charge_ph7_4": net_charge(sequence, 7.4),
        "net_charge_ph7_0": net_charge(sequence, 7.0),
    }


def residue_class_composition(sequence: str) -> dict[str, float]:
    length = len(sequence)
    hydrophobic = sum(1 for aa in sequence if aa in HYDROPHOBIC_RESIDUES)
    polar = sum(1 for aa in sequence if aa in POLAR_RESIDUES)
    charged = sum(1 for aa in sequence if aa in CHARGED_RESIDUES)
    divisor = length or 1
    return {
        "hydrophobic": hydrophobic / divisor,
        "polar": polar / divisor,
        "charged": charged / divisor,
        "hydrophilic": (polar + charged) / divisor,
    }


def hydropathy_profile(sequence: str, window: int = 19) -> list[dict[str, float]]:
    """Sliding-window Kyte-Doolittle hydropathy profile."""
    length = len(sequence)
    if length == 0:
        return []
    window = max(1, min(window, length))
    values = [KYTE_DOOLITTLE[aa] for aa in sequence]
    prefix = [0.0]
    for value in values:
        prefix.append(prefix[-1] + value)
    step = 1 if length <= 5000 else max(1, (length - window) // 5000)
    profile: list[dict[str, float]] = []
    for start in range(0, length - window + 1, step):
        end = start + window
        profile.append(
            {
                "position": start + 1,
                "center": start + window / 2.0 + 0.5,
                "score": (prefix[end] - prefix[start]) / window,
            }
        )
    return profile


def secondary_structure_propensity(sequence: str) -> dict[str, float]:
    """Helix / turn / sheet propensity fractions from residue-set membership.

    The fraction of residues belonging to the helix-forming set (E, M, A, L, K;
    Haimov & Srebnik 2016), the turn-forming set (N, P, G, S, D; Hutchinson &
    Thornton 1994) and the sheet-forming set (V, I, Y, F, W, L, T; Kim & Berg
    1993) is reported. These are statistical propensities derived from the
    amino-acid sequence. They are *predictions*, not experimentally determined
    secondary structure.
    """
    length = len(sequence)
    if not length:
        return {"helix": 0.0, "turn": 0.0, "sheet": 0.0}
    helix = sum(1 for aa in sequence if aa in HELIX_RESIDUES) / length
    turn = sum(1 for aa in sequence if aa in TURN_RESIDUES) / length
    sheet = sum(1 for aa in sequence if aa in SHEET_RESIDUES) / length
    return {"helix": helix, "turn": turn, "sheet": sheet}


def biopython_reference(sequence: str) -> dict[str, float] | None:
    """Compute the same properties with Biopython for cross-validation."""
    if not sequence:
        return None
    try:
        analysis = ProtParamProteinAnalysis(sequence)
        helix, turn, sheet = analysis.secondary_structure_fraction()
        return {
            "molecular_weight_da": float(analysis.molecular_weight()),
            "isoelectric_point": float(analysis.isoelectric_point()),
            "instability_index": float(analysis.instability_index()),
            "gravy": float(analysis.gravy()),
            "aromaticity": float(analysis.aromaticity()),
            "ss_helix": float(helix),
            "ss_turn": float(turn),
            "ss_sheet": float(sheet),
        }
    except Exception:  # pragma: no cover - Biopython rejects unusual input
        return None


def ProtParamProteinAnalysis(sequence: str):  # noqa: N802 - thin factory for clarity
    from Bio.SeqUtils.ProtParam import ProteinAnalysis

    return ProteinAnalysis(sequence)


def analyze_protein(
    sequence: str,
    validate_with_biopython: bool = True,
    hydropathy_window: int = 19,
) -> dict[str, Any]:
    """Full protein characterisation for a single protein sequence."""
    clean, non_standard = clean_protein_sequence(sequence)
    length = len(clean)
    if length == 0:
        return {
            "length": 0,
            "sequence": sequence,
            "non_standard_residues": non_standard,
            "errors": ["The protein sequence contains no standard amino-acid residues."],
        }

    weights = molecular_weight(clean)
    extinction = extinction_coefficient(clean)
    result: dict[str, Any] = {
        "length": length,
        "sequence": clean,
        "original_sequence": sequence,
        "non_standard_residues": non_standard,
        "composition": amino_acid_composition(clean),
        "frequency": amino_acid_frequency(clean),
        "molecular_weight_da": weights["average_da"],
        "monoisotopic_mass_da": weights["monoisotopic_da"],
        "isoelectric_point": isoelectric_point(clean),
        "instability_index": instability_index(clean),
        "instability_interpretation": (
            "predicted unstable" if instability_index(clean) > 40.0 else "predicted stable"
        ),
        "gravy": gravy(clean),
        "aromaticity": aromaticity(clean),
        "aliphatic_index": aliphatic_index(clean),
        "extinction_coefficient": extinction,
        "charged_composition": charged_composition(clean),
        "residue_classes": residue_class_composition(clean),
        "secondary_structure_propensity": secondary_structure_propensity(clean),
        "hydropathy_profile": hydropathy_profile(clean, hydropathy_window),
        "hydropathy_window": min(hydropathy_window, length),
        "notes": [
            "All values are theoretical calculations from the amino-acid sequence.",
            "The isoelectric point uses the Bjellqvist et al. (1994) pKa set.",
            "Secondary-structure propensities are statistical predictions, not "
            "experimentally determined structure.",
            "The extinction coefficient assumes all tryptophan and tyrosine residues "
            "contribute; it does not account for folding or solvent effects.",
        ],
    }

    if validate_with_biopython and length <= 100_000:
        reference = biopython_reference(clean)
        if reference:
            propensity = result["secondary_structure_propensity"]
            ours = {
                "molecular_weight_da": weights["average_da"],
                "isoelectric_point": result["isoelectric_point"],
                "instability_index": result["instability_index"],
                "gravy": result["gravy"],
                "aromaticity": result["aromaticity"],
                "ss_helix": propensity["helix"],
                "ss_turn": propensity["turn"],
                "ss_sheet": propensity["sheet"],
            }
            differences = {
                key: abs(ours[key] - reference[key]) for key in reference  # type: ignore[index]
            }
            result["biopython_validation"] = {
                "reference": reference,
                "absolute_difference": differences,
                "max_relative_difference": max(
                    (
                        differences[key] / abs(reference[key])
                        if reference[key] not in (0, None)
                        else 0.0
                    )
                    for key in reference
                ),
            }
    return result


def protein_to_fasta(identifier: str, sequence: str, description: str = "") -> str:
    header = identifier if not description else f"{identifier} {description}"
    lines = [f">{header}"]
    for start in range(0, len(sequence), 70):
        lines.append(sequence[start : start + 70])
    return "\n".join(lines) + "\n"


__all__ = [
    "AMINO_ACIDS",
    "aliphatic_index",
    "amino_acid_composition",
    "amino_acid_frequency",
    "analyze_protein",
    "aromaticity",
    "charged_composition",
    "clean_protein_sequence",
    "extinction_coefficient",
    "gravy",
    "hydropathy_profile",
    "instability_index",
    "isoelectric_point",
    "molecular_weight",
    "net_charge",
    "protein_to_fasta",
    "residue_class_composition",
    "secondary_structure_propensity",
]
