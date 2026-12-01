"""Unit tests for nucleotide sequence ingestion, validation and analysis."""

from __future__ import annotations

import pytest
from Bio.Seq import Seq

from app.bioinformatics.sequence.analysis import (
    analyze_sequence,
    dust_score,
    gc_content,
    kmer_counts,
    linguistic_complexity,
    reverse_complement,
    sliding_window_gc,
)
from app.bioinformatics.sequence.iupac import IUPAC_DNA, IUPAC_RNA
from app.bioinformatics.sequence.validation import (
    detect_molecule_type,
    parse_fasta,
    parse_sequence_input,
    prepare_records,
    validate_sequence,
)
from app.core.errors import SequenceInputError


class TestIUPACTables:
    def test_dna_table_complete(self) -> None:
        assert set(IUPAC_DNA) == set("ACGTURYSWKMBDHVN") - {"U"}
        assert IUPAC_DNA["N"] == frozenset("ACGT")

    def test_rna_table_uses_uracil(self) -> None:
        assert "U" in IUPAC_RNA
        assert "T" not in IUPAC_RNA
        assert IUPAC_RNA["N"] == frozenset("ACGU")
        assert IUPAC_RNA["Y"] == frozenset("CU")

    def test_ambiguity_expansion_matches_definition(self) -> None:
        assert IUPAC_DNA["R"] == frozenset("AG")
        assert IUPAC_DNA["Y"] == frozenset("CT")
        assert IUPAC_DNA["S"] == frozenset("GC")
        assert IUPAC_DNA["W"] == frozenset("AT")
        assert IUPAC_DNA["K"] == frozenset("GT")
        assert IUPAC_DNA["M"] == frozenset("AC")


class TestReverseComplement:
    @pytest.mark.parametrize(
        "sequence",
        ["ATGCGT", "AAAACCCC", "ACGTRYSWKMBDHVN", "A" * 1000],
    )
    def test_matches_biopython(self, sequence: str) -> None:
        assert reverse_complement(sequence) == str(Seq(sequence).reverse_complement())

    def test_random_sequences_match_biopython(self, random_dna: str) -> None:
        assert reverse_complement(random_dna) == str(Seq(random_dna).reverse_complement())

    def test_rna_reverse_complement(self) -> None:
        assert reverse_complement("ACGU", "RNA") == "ACGU"
        assert reverse_complement("UUU", "RNA") == "AAA"

    def test_involution(self, random_dna: str) -> None:
        assert reverse_complement(reverse_complement(random_dna)) == random_dna


class TestFastaParsing:
    def test_single_record(self) -> None:
        records = parse_fasta(">seq1 description here\nACGT\nACGT\n")
        assert len(records) == 1
        assert records[0].id == "seq1"
        assert records[0].description == "description here"
        assert records[0].sequence == "ACGTACGT"

    def test_multiple_records(self) -> None:
        records = parse_fasta(">a first\nACGT\n>b second\nTTTT\n")
        assert [r.id for r in records] == ["a", "b"]
        assert [r.sequence for r in records] == ["ACGT", "TTTT"]

    def test_missing_header_raises(self) -> None:
        with pytest.raises(SequenceInputError):
            parse_fasta("ACGTACGT")

    def test_empty_record_raises(self) -> None:
        with pytest.raises(SequenceInputError):
            parse_fasta(">a\n>b\nACGT\n")

    def test_duplicate_ids_raise(self) -> None:
        with pytest.raises(SequenceInputError):
            parse_fasta(">a\nACGT\n>a\nTTTT\n")

    def test_empty_input_raises(self) -> None:
        with pytest.raises(SequenceInputError):
            parse_fasta("   \n\n")

    def test_raw_sequence_detection(self) -> None:
        records = parse_sequence_input("acgt acgt\nacgt")
        assert records[0].id == "seq_1"
        assert records[0].sequence == "acgtacgtacgt"


class TestMoleculeDetection:
    @pytest.mark.parametrize(
        "sequence,expected",
        [
            ("ACGTACGT", "DNA"),
            ("ACGUACGU", "RNA"),
            ("ACGTACGU", "mixed"),
            ("ACGCACGC", "unknown"),
        ],
    )
    def test_detection(self, sequence: str, expected: str) -> None:
        assert detect_molecule_type(sequence)[0] == expected


class TestValidation:
    def test_valid_dna(self) -> None:
        result = validate_sequence("ACGTACGTAC")
        assert result.is_valid
        assert result.molecule_type == "DNA"
        assert result.length == 10
        assert result.gc_content == pytest.approx(50.0)

    def test_valid_rna(self) -> None:
        result = validate_sequence("ACGUACGU")
        assert result.is_valid
        assert result.molecule_type == "RNA"

    def test_invalid_character_reported_not_silenced(self) -> None:
        result = validate_sequence("ACGTX")
        assert not result.is_valid
        assert result.invalid_characters == {"X": 1}
        assert result.invalid_positions == [4]

    def test_rna_with_thymine_rejected(self) -> None:
        result = validate_sequence("ACGT", molecule="RNA")
        assert not result.is_valid
        assert any("thymine" in error.lower() for error in result.errors)

    def test_ambiguous_bases_counted(self) -> None:
        result = validate_sequence("ACGTNNNNRY")
        assert result.is_valid
        assert result.ambiguous_counts == {"N": 4, "R": 1, "Y": 1}

    def test_lowercase_is_soft_masking_warning(self) -> None:
        result = validate_sequence("acgtACGT")
        assert result.is_valid
        assert result.lowercase_count == 4
        assert any("lowercase" in warning for warning in result.warnings)

    def test_empty_sequence_invalid(self) -> None:
        result = validate_sequence("")
        assert not result.is_valid
        assert result.length == 0

    def test_input_is_never_modified(self) -> None:
        original = "acgtACGTn"
        validate_sequence(original)
        assert original == "acgtACGTn"

    def test_prepare_records_reports_transformations(self) -> None:
        records = prepare_records(">x\nacgt\n")
        assert records[0]["transformations"] == ["uppercased"]
        assert records[0]["original_sequence"] == "acgt"
        assert records[0]["normalized_sequence"] == "ACGT"
        assert records[0]["validation"]["lowercase_count"] == 4


class TestCompositionAnalysis:
    def test_gc_content(self) -> None:
        assert gc_content("GCGCATAT") == pytest.approx(50.0)
        assert gc_content("GGGG") == pytest.approx(100.0)
        assert gc_content("NNNN") == 0.0

    def test_kmer_counts(self) -> None:
        counts = kmer_counts("AAAA", 2)
        assert counts["AA"] == 3

    def test_sliding_window_covers_sequence(self) -> None:
        windows = sliding_window_gc("ACGTACGTACGT", window=4, step=4)
        assert len(windows) == 3
        assert all(window["gc"] == pytest.approx(50.0) for window in windows)

    def test_analyze_sequence_reports_skew(self) -> None:
        result = analyze_sequence("GGGGCCCCAAAA")
        assert result["length"] == 12
        assert result["gc_content"] == pytest.approx(66.667, abs=0.01)
        assert "gc_skew" in result
        assert result["counts"]["G"] == 4
        assert result["composition"]["G"] == pytest.approx(1 / 3)

    def test_linguistic_complexity_bounds(self) -> None:
        assert linguistic_complexity("") == 0.0
        assert linguistic_complexity("A") == 0.0
        diverse = linguistic_complexity("ACGTACGT")
        assert 0.0 < diverse <= 1.0
        assert linguistic_complexity("AAAAAAAA") < diverse
        assert linguistic_complexity("A" * 200) < diverse

    def test_dust_low_complexity_detected(self) -> None:
        low = dust_score("A" * 200)
        high = dust_score("ACGTACGTACGTACGTACGT" * 10)
        assert low["max"] > high["max"]
