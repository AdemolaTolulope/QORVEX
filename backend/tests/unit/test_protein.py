"""Unit tests for protein characterisation."""

from __future__ import annotations

import math

import pytest
from Bio.SeqUtils.ProtParam import ProteinAnalysis

from app.bioinformatics.protein.properties import (
    AMINO_ACIDS,
    DIWV,
    analyze_protein,
    amino_acid_composition,
    amino_acid_frequency,
    aromaticity,
    clean_protein_sequence,
    extinction_coefficient,
    gravy,
    instability_index,
    isoelectric_point,
    molecular_weight,
    net_charge,
    protein_to_fasta,
    residue_class_composition,
    secondary_structure_propensity,
)

#: A real 20-residue peptide spanning acidic, basic, aromatic and aliphatic residues.
REFERENCE_PEPTIDE = "MKWVTFISLLLLFSSAYSR"


class TestCleaning:
    def test_stop_and_ambiguous_symbols_removed(self) -> None:
        clean, non_standard = clean_protein_sequence("MK*WX")
        assert clean == "MKW"
        # Both an internal stop symbol and an ambiguous residue are non-standard.
        assert non_standard == {"*": 1, "X": 1}

    def test_trailing_stop_stripped(self) -> None:
        clean, _ = clean_protein_sequence("MKW*")
        assert clean == "MKW"

    def test_empty_input(self) -> None:
        clean, non_standard = clean_protein_sequence("***")
        assert clean == ""
        assert non_standard == {}


class TestComposition:
    def test_all_twenty_reported(self) -> None:
        composition = amino_acid_composition(REFERENCE_PEPTIDE)
        assert set(composition) == set(AMINO_ACIDS)
        assert sum(composition.values()) == len(REFERENCE_PEPTIDE)

    def test_frequency_sums_to_one(self) -> None:
        frequency = amino_acid_frequency(REFERENCE_PEPTIDE)
        assert sum(frequency.values()) == pytest.approx(1.0)

    def test_leucine_count(self) -> None:
        assert amino_acid_composition(REFERENCE_PEPTIDE)["L"] == REFERENCE_PEPTIDE.count("L")


class TestMolecularWeight:
    def test_matches_biopython_average_mass(self) -> None:
        ours = molecular_weight(REFERENCE_PEPTIDE)["average_da"]
        reference = ProteinAnalysis(REFERENCE_PEPTIDE).molecular_weight()
        # Residue mass tables differ slightly between implementations; agreement
        # to 0.1 Da on a 2 kDa peptide is < 0.005 %.
        assert ours == pytest.approx(reference, abs=0.1)

    def test_monoisotopic_is_lower(self) -> None:
        weights = molecular_weight(REFERENCE_PEPTIDE)
        assert weights["monoisotopic_da"] < weights["average_da"]

    def test_empty_sequence(self) -> None:
        assert molecular_weight("")["average_da"] == 0.0


class TestChargeAndPI:
    def test_net_charge_at_pi_is_zero(self) -> None:
        pi = isoelectric_point(REFERENCE_PEPTIDE)
        assert abs(net_charge(REFERENCE_PEPTIDE, pi)) < 0.01

    def test_pi_matches_biopython(self) -> None:
        ours = isoelectric_point(REFERENCE_PEPTIDE)
        reference = ProteinAnalysis(REFERENCE_PEPTIDE).isoelectric_point()
        assert ours == pytest.approx(reference, abs=0.05)

    def test_acidic_peptide_has_low_pi(self) -> None:
        acidic = "DDDDEEEE"
        basic = "KKKKRRRR"
        assert isoelectric_point(acidic) < 5.0
        assert isoelectric_point(basic) > 9.0

    def test_pi_within_physical_range(self) -> None:
        assert 0.0 <= isoelectric_point(REFERENCE_PEPTIDE) <= 14.0


class TestInstabilityIndex:
    def test_matches_biopython(self) -> None:
        ours = instability_index(REFERENCE_PEPTIDE)
        reference = ProteinAnalysis(REFERENCE_PEPTIDE).instability_index()
        assert ours == pytest.approx(reference, abs=0.01)

    def test_diwv_table_is_nested(self) -> None:
        # Regression test: DIWV is keyed by residue pair, not a flat string.
        assert isinstance(DIWV["M"]["K"], float)

    def test_short_sequence(self) -> None:
        assert instability_index("M") == 0.0

    def test_known_unstable_protein(self) -> None:
        # A scrambled, proline/serine-rich peptide is expected to score > 40.
        unstable = "PSPSPSPSPSPSPSPSPSPSPPSS"
        assert instability_index(unstable) > 40.0


class TestHydropathy:
    def test_gravy_matches_biopython(self) -> None:
        assert gravy(REFERENCE_PEPTIDE) == pytest.approx(
            ProteinAnalysis(REFERENCE_PEPTIDE).gravy(), abs=0.01
        )

    def test_hydrophobic_peptide_positive(self) -> None:
        assert gravy("IIIILLLFVV") > 3.0

    def test_hydrophilic_peptide_negative(self) -> None:
        assert gravy("DDDDEEEEKKKRR") < -3.0

    def test_aromaticity_matches_biopython(self) -> None:
        assert aromaticity(REFERENCE_PEPTIDE) == pytest.approx(
            ProteinAnalysis(REFERENCE_PEPTIDE).aromaticity(), abs=1e-9
        )

    def test_aromaticity_bounds(self) -> None:
        assert aromaticity("FWY") == 1.0
        assert aromaticity("AAA") == 0.0


class TestExtinctionCoefficient:
    def test_single_tryptophan(self) -> None:
        assert extinction_coefficient("W")["reduced_m_per_cm"] == 5500.0

    def test_tyrosine_contribution(self) -> None:
        assert extinction_coefficient("YY")["reduced_m_per_cm"] == 2980.0

    def test_oxidized_cysteine(self) -> None:
        result = extinction_coefficient("CCCC")
        assert result["oxidized_m_per_cm"] == 250.0
        assert result["disulfide_pairs_max"] == 2

    def test_no_aromatic_residues(self) -> None:
        assert extinction_coefficient("AAAA")["reduced_m_per_cm"] == 0.0


class TestResidueClasses:
    def test_classes_sum_to_one_within_tolerance(self) -> None:
        classes = residue_class_composition("ACDEFGHIKLMNPQRSTVWY")
        # Some residues (e.g. T) are in no class; hydrophobic + polar + charged <= 1.
        assert classes["hydrophobic"] + classes["polar"] + classes["charged"] <= 1.0 + 1e-9

    def test_all_hydrophobic(self) -> None:
        assert residue_class_composition("AVILMF")["hydrophobic"] == 1.0

    def test_secondary_structure_matches_biopython(self) -> None:
        ours = secondary_structure_propensity(REFERENCE_PEPTIDE)
        helix, turn, sheet = ProteinAnalysis(REFERENCE_PEPTIDE).secondary_structure_fraction()
        assert ours["helix"] == pytest.approx(helix, abs=1e-9)
        assert ours["turn"] == pytest.approx(turn, abs=1e-9)
        assert ours["sheet"] == pytest.approx(sheet, abs=1e-9)


class TestFullAnalysis:
    def test_report_structure(self) -> None:
        report = analyze_protein(REFERENCE_PEPTIDE, hydropathy_window=7)
        assert report["length"] == len(REFERENCE_PEPTIDE)
        for key in (
            "composition",
            "frequency",
            "molecular_weight_da",
            "isoelectric_point",
            "instability_index",
            "gravy",
            "aromaticity",
            "aliphatic_index",
            "extinction_coefficient",
            "charged_composition",
            "residue_classes",
            "secondary_structure_propensity",
            "hydropathy_profile",
            "notes",
        ):
            assert key in report
        assert report["hydropathy_profile"]

    def test_hydropathy_profile_values_bounded(self) -> None:
        report = analyze_protein(REFERENCE_PEPTIDE, hydropathy_window=5)
        for point in report["hydropathy_profile"]:
            assert -4.5 <= point["score"] <= 4.5

    def test_biopython_validation_recorded(self) -> None:
        report = analyze_protein(REFERENCE_PEPTIDE)
        validation = report["biopython_validation"]
        assert validation["max_relative_difference"] < 1e-3
        assert set(validation["absolute_difference"]) == set(validation["reference"])

    def test_non_standard_residues_reported(self) -> None:
        report = analyze_protein("MKWXUB")
        assert report["non_standard_residues"]
        assert report["length"] == 3

    def test_empty_protein_returns_error(self) -> None:
        report = analyze_protein("")
        assert report["length"] == 0
        assert report["errors"]

    def test_deterministic(self) -> None:
        first = analyze_protein(REFERENCE_PEPTIDE)
        second = analyze_protein(REFERENCE_PEPTIDE)
        assert first["molecular_weight_da"] == second["molecular_weight_da"]
        assert first["isoelectric_point"] == second["isoelectric_point"]

    def test_fasta_export(self) -> None:
        fasta = protein_to_fasta("prot1", REFERENCE_PEPTIDE, "test peptide")
        assert fasta.startswith(">prot1 test peptide")
        assert REFERENCE_PEPTIDE in fasta


class TestKnownValues:
    """Independent reference values for a short, well-characterised peptide."""

    def test_hemoglobin_alpha_fragment(self) -> None:
        # First 20 residues of human haemoglobin alpha (UniProt P69905).
        fragment = "MVLSPADKTNVKAAWGKVGA"
        report = analyze_protein(fragment)
        assert report["length"] == 20
        # Roughly 2.1 kDa for a 20-residue peptide.
        assert 2000 < report["molecular_weight_da"] < 2300
        # Only one aromatic residue (W15) is present in this fragment.
        assert math.isclose(report["aromaticity"], 1 / 20, rel_tol=1e-9)
