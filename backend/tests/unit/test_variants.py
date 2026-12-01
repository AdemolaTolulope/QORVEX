"""Unit tests for variant calling, normalisation and consequence classification."""

from __future__ import annotations

import pytest

from app.bioinformatics.sequence.iupac import reverse_complement
from app.bioinformatics.variants.aligner import align_sequences, identity
from app.bioinformatics.variants.caller import (
    CodingContext,
    analyze_variants,
    apply_variant,
    call_variants,
)
from app.bioinformatics.variants.grantham import grantham_distance


@pytest.fixture
def reference() -> str:
    """GGG-ATG-(GCT)40-TAA-CCC: a 132 nt construct with one complete CDS."""
    return "GGG" + "ATG" + "GCT" * 40 + "TAA" + "CCC"


def consequences(result: dict) -> list[str]:
    return [variant["consequence"] for variant in result["variants"]]


class TestAlignment:
    def test_identical_sequences(self) -> None:
        alignment = align_sequences("ACGT", "ACGT")
        assert alignment.ref_aligned == alignment.alt_aligned == "ACGT"
        assert alignment.method == "identical"
        assert identity(alignment) == 1.0

    def test_single_substitution_aligns_without_gaps(self) -> None:
        alignment = align_sequences("ACGTACGT", "ACGTTCGT")
        assert "-" not in alignment.ref_aligned
        assert len(alignment.ref_aligned) == 8
        assert identity(alignment) == pytest.approx(7 / 8)

    def test_deletion_introduces_gap(self) -> None:
        # A base present in the reference but absent from the alternate opens a
        # gap in the *alternate* row.
        alignment = align_sequences("ACGTACGT", "ACGACGT")
        assert alignment.alt_aligned.count("-") == 1
        assert len(alignment.ref_aligned) == len(alignment.alt_aligned)

    def test_insertion_introduces_gap(self) -> None:
        # A base present only in the alternate opens a gap in the *reference* row.
        alignment = align_sequences("ACGACGT", "ACGTACGT")
        assert alignment.ref_aligned.count("-") == 1

    def test_unequal_alignment_lengths_are_equal(self) -> None:
        alignment = align_sequences("ACGTACGTACGT", "ACGTTTTTACGT")
        assert len(alignment.ref_aligned) == len(alignment.alt_aligned)

    def test_empty_sequence(self) -> None:
        alignment = align_sequences("", "ACGT")
        assert alignment.ref_aligned == "----"
        assert alignment.alt_aligned == "ACGT"


class TestVariantCalling:
    def test_snv(self, reference: str) -> None:
        alternate = reference[:7] + "T" + reference[8:]
        alignment = align_sequences(reference, alternate)
        variants = call_variants(reference, alternate, alignment)
        assert len(variants) == 1
        variant = variants[0]
        assert variant.variant_type == "snv"
        assert variant.position == 7
        assert variant.ref == "C"
        assert variant.alt == "T"

    def test_deletion(self, reference: str) -> None:
        alternate = reference[:10] + reference[11:]
        alignment = align_sequences(reference, alternate)
        variants = call_variants(reference, alternate, alignment)
        assert [v.variant_type for v in variants] == ["deletion"]
        assert variants[0].length == 1

    def test_insertion(self, reference: str) -> None:
        alternate = reference[:10] + "GGA" + reference[10:]
        alignment = align_sequences(reference, alternate)
        variants = call_variants(reference, alternate, alignment)
        assert [v.variant_type for v in variants] == ["insertion"]
        assert len(variants[0].alt) == 3

    def test_multiple_variants_ordered_by_position(self, reference: str) -> None:
        alternate = reference[:4] + reference[5:7] + "T" + reference[8:]
        alternate = alternate[:40] + "C" + alternate[41:]
        alignment = align_sequences(reference, alternate)
        variants = call_variants(reference, alternate, alignment)
        assert len(variants) >= 2
        positions = [v.position for v in variants]
        assert positions == sorted(positions)

    def test_variant_ids_are_sequential(self, reference: str) -> None:
        alternate = reference[:4] + "A" + reference[5:]
        alignment = align_sequences(reference, alternate)
        variants = call_variants(reference, alternate, alignment)
        assert variants[0].variant_id == "V0001"

    def test_apply_variant_reconstructs_alternate(self, reference: str) -> None:
        alternate = reference[:10] + reference[13:]
        alignment = align_sequences(reference, alternate)
        variants = call_variants(reference, alternate, alignment)
        assert apply_variant(reference, variants[0]) == alternate

    def test_left_right_normalisation_in_repeat(self) -> None:
        # Deleting any one G from a GGG run gives the same sequence; the reported
        # position follows the HGVS 3' rule.
        reference = "ACGGGTTACGT"
        alternate = "ACGGTTACGT"
        alignment = align_sequences(reference, alternate)
        variants = call_variants(reference, alternate, alignment)
        assert len(variants) == 1
        assert variants[0].position == 4


class TestCodingConsequences:
    def test_synonymous(self, reference: str) -> None:
        alternate = reference[:8] + "C" + reference[9:]  # GCT -> GCC (Ala -> Ala)
        result = analyze_variants(reference, alternate)
        assert consequences(result) == ["synonymous"]
        variant = result["variants"][0]
        assert variant["ref_aa"] == variant["alt_aa"] == "A"
        assert variant["protein_notation"] == "p.Ala2="

    def test_missense(self, reference: str) -> None:
        alternate = reference[:6] + "GTT" + reference[9:]  # GCT -> GTT (Ala -> Val)
        result = analyze_variants(reference, alternate)
        assert consequences(result) == ["missense"]
        variant = result["variants"][0]
        assert (variant["ref_aa"], variant["alt_aa"]) == ("A", "V")
        assert variant["protein_notation"] == "p.Ala2Val"
        assert variant["grantham_distance"] == pytest.approx(64.43, abs=0.01)

    def test_nonsense(self, reference: str) -> None:
        alternate = reference[:6] + "TAA" + reference[9:]
        result = analyze_variants(reference, alternate)
        assert consequences(result) == ["nonsense"]
        assert result["variants"][0]["protein_notation"] == "p.Ala2Ter"

    def test_start_loss(self, reference: str) -> None:
        alternate = "GGG" + "GTG" + reference[6:]
        result = analyze_variants(reference, alternate)
        assert consequences(result) == ["start_loss"]

    def test_stop_loss(self, reference: str) -> None:
        alternate = reference[:126] + "CAA" + reference[129:]
        result = analyze_variants(reference, alternate)
        assert consequences(result) == ["stop_loss"]

    def test_stop_retained_is_synonymous(self, reference: str) -> None:
        alternate = reference[:126] + "TAG" + reference[129:]
        result = analyze_variants(reference, alternate)
        assert consequences(result) == ["synonymous"]

    def test_frameshift_deletion(self, reference: str) -> None:
        alternate = reference[:10] + reference[11:]
        result = analyze_variants(reference, alternate)
        assert consequences(result) == ["frameshift"]
        assert result["variants"][0]["protein_notation"].endswith(("fsTer?", "fsTer4"))

    def test_in_frame_insertion(self, reference: str) -> None:
        alternate = reference[:9] + "TTT" + reference[9:]
        result = analyze_variants(reference, alternate)
        assert consequences(result) == ["in_frame_insertion"]

    def test_in_frame_deletion(self, reference: str) -> None:
        alternate = reference[:9] + reference[12:]
        result = analyze_variants(reference, alternate)
        assert consequences(result) == ["in_frame_deletion"]

    def test_variant_outside_cds(self, reference: str) -> None:
        alternate = "GGA" + reference[3:]
        result = analyze_variants(reference, alternate)
        assert consequences(result) == ["5_prime_UTR"]

    def test_no_cds_means_non_coding(self) -> None:
        reference = "ACGT" * 60
        alternate = "TTGT" + reference[4:]
        result = analyze_variants(reference, alternate)
        assert all(variant["consequence"] == "non_coding" for variant in result["variants"])

    def test_context_validation(self, reference: str) -> None:
        with pytest.raises(ValueError):
            CodingContext(start=0, end=10_000).validate(len(reference))
        with pytest.raises(ValueError):
            CodingContext(start=0, end=10, strand="x").validate(len(reference))

    def test_reverse_strand_cds(self, reference: str) -> None:
        # Place the CDS on the reverse strand: revcomp of the construct.
        reverse_reference = reverse_complement(reference)
        context = CodingContext(
            start=3,
            end=129,
            strand="-",
            description="reverse-strand CDS",
        )
        # The reverse-strand CDS starts at forward coordinate 126 (the reverse
        # complement of ATG is CAT). Change CAT -> CGT so that the coding
        # sequence begins ACG, which is not a start codon.
        assert reverse_reference[126:129] == "CAT"
        alternate = reverse_reference[:127] + "G" + reverse_reference[128:]
        result = analyze_variants(reverse_reference, alternate, context=context)
        variant = result["variants"][0]
        assert variant["location"] == "cds"
        assert variant["consequence"] == "start_loss"

    def test_hgvs_coding_for_snv(self, reference: str) -> None:
        alternate = reference[:8] + "C" + reference[9:]
        result = analyze_variants(reference, alternate)
        assert result["variants"][0]["hgvs_coding"] == "c.6T>C"

    def test_summary_counts(self, reference: str) -> None:
        alternate = reference[:6] + "GTT" + reference[9:]
        result = analyze_variants(reference, alternate)
        assert result["summary"]["total_variants"] == 1
        assert result["summary"]["snv_count"] == 1
        assert result["summary"]["by_consequence"] == {"missense": 1}

    def test_disclaimer_present(self, reference: str) -> None:
        result = analyze_variants(reference, reference[:8] + "C" + reference[9:])
        assert "pathogenicity" in result["disclaimer"].lower()

    def test_identical_sequences_produce_no_variants(self, reference: str) -> None:
        result = analyze_variants(reference, reference)
        assert result["variants"] == []
        assert result["identity"] == 1.0


class TestGrantham:
    def test_identical_residues_zero(self) -> None:
        assert grantham_distance("A", "A") == 0.0

    def test_known_values(self) -> None:
        # Published Grantham (1974) distances are conventionally quoted as rounded
        # integers derived from the same formula implemented here.
        assert grantham_distance("I", "L") == pytest.approx(5.0, abs=1.0)
        assert grantham_distance("C", "W") == pytest.approx(215.0, abs=1.0)
        assert grantham_distance("D", "K") == pytest.approx(102.0, abs=1.0)
        # Identical residues and conservative substitutions are small.
        assert grantham_distance("I", "V") < grantham_distance("I", "D")

    def test_unknown_residue_returns_none(self) -> None:
        assert grantham_distance("X", "A") is None
        assert grantham_distance("A", "*") is None


class TestAlignmentApi:
    def test_identity_function(self) -> None:
        alignment = align_sequences("ACGT", "ACGT")
        assert identity(alignment) == 1.0

    def test_window(self) -> None:
        from app.bioinformatics.variants.aligner import alignment_window

        alignment = align_sequences("ACGTACGT", "ACGTTCGT")
        window = alignment_window(alignment, 0, 8)
        assert window["ref"] == "ACGTACGT"
        assert window["match"][4] == "."
