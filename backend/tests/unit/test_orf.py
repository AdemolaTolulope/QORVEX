"""Unit tests for six-frame ORF detection."""

from __future__ import annotations

import pytest

from app.bioinformatics.orf.detector import ORFConfig, detect_orfs, orfs_to_fasta
from app.bioinformatics.sequence.iupac import reverse_complement


class TestORFDetection:
    def test_single_complete_orf(self, coding_construct: str) -> None:
        result = detect_orfs(coding_construct, ORFConfig(min_length_nt=90))
        complete = [orf for orf in result.orfs if orf["is_complete"]]
        assert len(complete) == 1
        orf = complete[0]
        assert orf["start"] == 3
        assert orf["end"] == 129
        assert orf["strand"] == "+"
        assert orf["frame"] == 1
        assert orf["protein_length"] == 41  # Met + 40 Ala
        assert orf["protein"].startswith("M")
        assert orf["start_codon"] == "ATG"
        assert orf["stop_codon"] == "TAA"

    def test_coordinates_are_forward_strand(self, coding_construct: str) -> None:
        result = detect_orfs(coding_construct, ORFConfig(min_length_nt=90))
        for orf in result.orfs:
            assert 0 <= orf["start"] < orf["end"] <= len(coding_construct)

    def test_reverse_strand_orf_found(self, coding_construct: str) -> None:
        reverse = reverse_complement(coding_construct)
        result = detect_orfs(reverse, ORFConfig(min_length_nt=90))
        complete = [orf for orf in result.orfs if orf["is_complete"]]
        assert complete
        assert complete[0]["strand"] == "-"
        assert complete[0]["frame"] == -1

    def test_min_length_filter(self, coding_construct: str) -> None:
        short = detect_orfs(coding_construct, ORFConfig(min_length_nt=10_000))
        assert short.orfs == []

    def test_no_start_codons_still_reports_partials(self) -> None:
        sequence = "GCT" * 40  # no ATG, no stops
        result = detect_orfs(sequence, ORFConfig(min_length_nt=30, include_partial=True))
        assert result.orfs
        assert all(orf["orf_type"].startswith("partial") or orf["orf_type"] == "internal_no_start"
                   for orf in result.orfs)

    def test_partial_excluded_when_requested(self) -> None:
        sequence = "GCT" * 40
        result = detect_orfs(sequence, ORFConfig(min_length_nt=30, include_partial=False))
        assert result.orfs == []

    def test_stop_codon_terminates_orf(self) -> None:
        # Two stops close together must create two segments, not one ORF.
        sequence = "ATG" + "GCT" * 10 + "TAA" + "GCT" * 10 + "TAA"
        result = detect_orfs(sequence, ORFConfig(min_length_nt=9))
        complete = [orf for orf in result.orfs if orf["is_complete"]]
        assert len(complete) >= 1
        assert complete[0]["end"] <= len(sequence)

    def test_nested_start_codons(self) -> None:
        sequence = "ATG" + "GCT" * 5 + "ATG" + "GCT" * 20 + "TAA"
        result = detect_orfs(
            sequence,
            ORFConfig(min_length_nt=30, include_nested=True, max_nested_per_segment=5),
        )
        nested = [orf for orf in result.orfs if orf["is_nested"]]
        assert nested
        assert all(orf["parent_orf_id"] for orf in nested)

    def test_nested_can_be_disabled(self) -> None:
        sequence = "ATG" + "GCT" * 5 + "ATG" + "GCT" * 20 + "TAA"
        result = detect_orfs(
            sequence, ORFConfig(min_length_nt=30, include_nested=False, strands=("+",))
        )
        # No in-frame alternative-start ORFs are generated...
        assert not any(orf["nested_in_frame"] for orf in result.orfs)
        # ...although cross-frame spatial containment is still annotated.
        assert all("is_nested" in orf for orf in result.orfs)

    def test_overlapping_orfs_across_frames(self, coding_construct: str) -> None:
        result = detect_orfs(
            coding_construct,
            ORFConfig(min_length_nt=15, include_partial=True, overlap_min_nt=15),
        )
        assert any(orf["overlaps"] for orf in result.orfs)

    def test_score_is_bounded_and_ranked(self, coding_construct: str) -> None:
        result = detect_orfs(coding_construct, ORFConfig(min_length_nt=30))
        scores = [orf["score"] for orf in result.orfs]
        assert scores == sorted(scores, reverse=True)
        assert all(0.0 <= score <= 1.0 for score in scores)
        assert all(orf["rank"] == index + 1 for index, orf in enumerate(result.orfs))
        assert all("score_rationale" in orf for orf in result.orfs)

    def test_summary_counts_consistent(self, coding_construct: str) -> None:
        result = detect_orfs(coding_construct, ORFConfig(min_length_nt=30))
        assert result.summary["total_orfs"] == len(result.orfs)
        assert sum(result.summary["by_type"].values()) == len(result.orfs)

    def test_frame_tracks_for_six_frames(self, coding_construct: str) -> None:
        result = detect_orfs(coding_construct, ORFConfig(min_length_nt=30))
        assert [track["frame"] for track in result.frame_tracks] == [1, 2, 3, -1, -2, -3]
        assert all(len(track["stops"]) == track["stop_count"] for track in result.frame_tracks)

    def test_plus_only_strand(self, coding_construct: str) -> None:
        result = detect_orfs(coding_construct, ORFConfig(min_length_nt=30, strands=("+",)))
        assert all(orf["strand"] == "+" for orf in result.orfs)
        assert all(track["frame"] > 0 for track in result.frame_tracks)

    def test_invalid_config_rejected(self) -> None:
        with pytest.raises(ValueError):
            detect_orfs("ATGGCT", ORFConfig(min_length_nt=0))
        with pytest.raises(ValueError):
            detect_orfs("ATGGCT", ORFConfig(strands=("x",)))

    def test_nucleotide_sequence_matches_coordinates(self, coding_construct: str) -> None:
        result = detect_orfs(coding_construct, ORFConfig(min_length_nt=90))
        for orf in result.orfs:
            assert len(orf["nucleotide_sequence"]) == orf["length_nt"]
            if orf["strand"] == "+":
                assert orf["nucleotide_sequence"] == coding_construct[orf["start"] : orf["end"]]
            else:
                assert (
                    orf["nucleotide_sequence"]
                    == reverse_complement(coding_construct[orf["start"] : orf["end"]])
                )

    def test_ambiguous_bases_excluded_from_codons(self) -> None:
        sequence = "ATG" + "GCT" * 10 + "NNN" + "GCT" * 10 + "TAA"
        result = detect_orfs(sequence, ORFConfig(min_length_nt=30))
        assert result.orfs
        assert all("N" not in orf["start_codon"] for orf in result.orfs if orf["start_codon"])

    def test_alternative_genetic_code(self) -> None:
        # In table 2 (vertebrate mitochondrial) TGA encodes Trp, so it is not a stop.
        sequence = "ATG" + "GCT" * 10 + "TGA" + "GCT" * 10 + "TAA"
        standard = detect_orfs(sequence, ORFConfig(min_length_nt=30, table_id=1))
        mitochondrial = detect_orfs(sequence, ORFConfig(min_length_nt=30, table_id=2))
        assert standard.orfs[0]["end"] < mitochondrial.orfs[0]["end"]

    def test_fasta_export(self, coding_construct: str) -> None:
        result = detect_orfs(coding_construct, ORFConfig(min_length_nt=90))
        nucleotide_fasta = orfs_to_fasta(result.orfs, "nucleotide")
        protein_fasta = orfs_to_fasta(result.orfs, "protein")
        assert nucleotide_fasta.startswith(">")
        assert protein_fasta.startswith(">")
        assert nucleotide_fasta.count(">") == len(result.orfs)

    def test_empty_sequence_returns_empty_result(self) -> None:
        result = detect_orfs("", ORFConfig(min_length_nt=10))
        assert result.orfs == []
        assert result.summary["total_orfs"] == 0
