"""Unit tests for the transcription and translation engines."""

from __future__ import annotations

import pytest
from Bio.Seq import Seq

from app.bioinformatics.transcription.engine import (
    mrna_composition,
    predict_rna_structure,
    transcribe_sequence,
)
from app.bioinformatics.translation.engine import (
    find_codons,
    mrna_to_cdna,
    six_frame_translation,
    transcribe_to_mrna,
    translate,
)
from app.bioinformatics.translation.genetic_code import (
    STANDARD_CODON_TABLE,
    get_genetic_code,
    list_genetic_codes,
)

KNOWN_CDS = "ATGGCCATTGTAATGGGCCGCTGAAAGGGTGCCCGATAG"
KNOWN_PROTEIN = "MAIVMGR*KGAR*"


class TestGeneticCodes:
    def test_biopython_standard_table(self) -> None:
        code = get_genetic_code(1)
        assert code.forward_table == {
            codon: amino for codon, amino in STANDARD_CODON_TABLE.items() if amino != "*"
        }
        assert code.stop_codons == frozenset({"TAA", "TAG", "TGA"})

    def test_alternative_table_differs(self) -> None:
        vertebrate_mito = get_genetic_code(2)
        assert vertebrate_mito.stop_codons == frozenset({"AGA", "AGG", "TAA", "TAG"})
        assert vertebrate_mito.translate_codon("TGA") == "W"

    def test_start_codons_of_bacterial_code(self) -> None:
        bacterial = get_genetic_code(11)
        assert "GTG" in bacterial.start_codons

    def test_unknown_table_raises(self) -> None:
        with pytest.raises(ValueError, match="Unknown NCBI genetic code"):
            get_genetic_code(99)

    def test_code_listing_is_non_empty(self) -> None:
        codes = list_genetic_codes()
        assert len(codes) >= 20
        assert any(code["table_id"] == 1 for code in codes)


class TestAmbiguousCodons:
    def test_unambiguous_ambiguity(self) -> None:
        code = get_genetic_code(1)
        assert code.translate_codon("GCN") == "A"  # all Ala
        assert code.translate_codon("AAR") == "K"  # all Lys
        assert code.translate_codon("GGN") == "G"

    def test_resolvable_to_stop_is_unknown(self) -> None:
        code = get_genetic_code(1)
        assert code.translate_codon("TAR") == "X"  # TAA or TAG

    def test_fully_ambiguous(self) -> None:
        assert get_genetic_code(1).translate_codon("NNN") == "X"

    def test_invalid_character(self) -> None:
        assert get_genetic_code(1).translate_codon("GGX") == "X"


class TestTranscription:
    def test_dna_to_mrna(self) -> None:
        assert transcribe_to_mrna("ATGCGT") == "AUGCGU"

    def test_mrna_to_dna(self) -> None:
        assert mrna_to_cdna("AUGCGU") == "ATGCGT"

    def test_round_trip(self, random_dna: str) -> None:
        assert mrna_to_cdna(transcribe_to_mrna(random_dna)) == random_dna

    def test_ambiguity_preserved(self, ambiguity_sequence: str) -> None:
        assert transcribe_to_mrna(ambiguity_sequence).count("U") == 1

    def test_full_representations(self) -> None:
        result = transcribe_sequence("ATGCGT")
        assert result.mrna == "AUGCGU"
        assert result.template_dna == "ACGCAT"
        assert result.reverse_complement == "ACGCAT"
        assert result.length == 6

    def test_rna_input_accepted(self) -> None:
        result = transcribe_sequence("AUGCGU")
        assert result.dna == "ATGCGT"
        assert result.source_molecule == "RNA"

    def test_mrna_composition(self) -> None:
        composition = mrna_composition("AUGCGU")
        assert composition["length"] == 6
        assert composition["codons"] == 2
        assert composition["trailing_bases"] == 0


class TestRNAFolding:
    def test_designed_hairpin(self) -> None:
        structure = predict_rna_structure("GGGGAAAACCCC")
        assert structure.structure == "((((....))))"
        assert structure.pair_count == 4
        assert structure.mfe_proxy == pytest.approx(-12.0)

    def test_short_or_long_sequences(self) -> None:
        assert predict_rna_structure("A") is None or predict_rna_structure("A").pair_count == 0
        assert predict_rna_structure("ACGU" * 200) is None

    def test_structure_has_same_length(self) -> None:
        structure = predict_rna_structure("ACGTACGTACGTACGTACGT")
        assert len(structure.structure) == len(structure.sequence)

    def test_no_wobble_pair_across_gap(self) -> None:
        structure = predict_rna_structure("GCGCUUCGCUAAGCGC")
        assert all(0 <= i < j < len(structure.sequence) for i, j in structure.pairs)


class TestTranslation:
    def test_known_sequence(self) -> None:
        result = translate(KNOWN_CDS, trim_stop=False)
        assert result.raw_protein == KNOWN_PROTEIN
        # The CDS ends with a stop codon, so trimming removes exactly one "*".
        assert result.protein == KNOWN_PROTEIN  # trim_stop=False: nothing is removed
        # Only the final "*" is trimmed; the internal stop is preserved.
        assert translate(KNOWN_CDS, trim_stop=True).protein == "MAIVMGR*KGAR"

    def test_trim_stop_toggle(self) -> None:
        # Internal stop at codon 7 means only the final "*" is trimmed.
        assert translate(KNOWN_CDS, trim_stop=True).protein == "MAIVMGR*KGAR"
        assert translate(KNOWN_CDS, trim_stop=False).protein == KNOWN_PROTEIN
        # A clean CDS loses its stop entirely.
        assert translate("ATGAAATAA").protein == "MK"

    def test_start_and_stop_positions(self) -> None:
        result = translate(KNOWN_CDS)
        assert result.has_start
        assert result.start_codon == "ATG"
        assert result.start_position == 0
        assert result.has_terminal_stop
        assert result.stop_position == 36

    def test_status_complete(self) -> None:
        assert translate(KNOWN_CDS).status == "complete"

    def test_partial_five_prime(self) -> None:
        # Remove the leading ATG *and* the internal ATG so no start codon remains
        # while the terminal stop is retained.
        sequence = "GCC" + KNOWN_CDS[15:]
        result = translate(sequence)
        assert result.status == "partial_5prime"
        assert not result.has_start
        assert result.has_terminal_stop

    def test_partial_three_prime(self) -> None:
        result = translate("ATGAAACCC")
        assert result.status == "partial_3prime"
        assert result.has_start and not result.has_terminal_stop

    def test_incomplete_codon_policies(self) -> None:
        assert translate("ATGG").incomplete_codon == "G"
        assert translate("ATGG", incomplete_codon="drop").protein == "M"
        assert translate("ATGG", incomplete_codon="X").protein == "MX"
        assert translate("ATGG", incomplete_codon="keep").protein == "M"

    def test_to_stop(self) -> None:
        result = translate("ATGAAATAGCCCGGG", to_stop=True)
        assert result.protein == "MK"

    def test_alternative_table_changes_translation(self) -> None:
        # TGA = Trp in vertebrate mitochondrial code, stop in the standard code
        assert translate("ATGTGA", table_id=1, trim_stop=False).protein == "M*"
        assert translate("ATGTGA", table_id=2, trim_stop=False).protein == "MW"

    def test_rna_input_translates_identically(self) -> None:
        assert translate(KNOWN_CDS.replace("T", "U")).raw_protein == KNOWN_PROTEIN

    def test_invalid_frame_raises(self) -> None:
        with pytest.raises(ValueError):
            translate("ATG", frame=4)

    @pytest.mark.parametrize("frame", [1, 2, 3, -1, -2, -3])
    def test_matches_biopython_all_frames(self, random_dna: str, frame: int) -> None:
        ours = translate(random_dna, frame=frame, trim_stop=False).raw_protein
        sequence = Seq(random_dna)
        if frame > 0:
            expected = str(sequence[frame - 1 :].translate())
        else:
            expected = str(sequence.reverse_complement()[(-frame) - 1 :].translate())
        assert ours == expected

    def test_six_frame_returns_six(self, random_dna: str) -> None:
        results = six_frame_translation(random_dna)
        assert len(results) == 6
        assert [r.frame for r in results] == [1, 2, 3, -1, -2, -3]
        assert all(r.strand == ("+" if r.frame > 0 else "-") for r in results)

    def test_forward_frame_matches_oriented_translation(self, random_dna: str) -> None:
        full = six_frame_translation(random_dna)
        for result in full:
            if result.strand == "+":
                # Forward-frame protein must equal translating the slice directly.
                direct = translate(random_dna[result.frame_offset :], trim_stop=False)
                assert direct.raw_protein == result.raw_protein


class TestCodonSearch:
    def test_start_codons(self) -> None:
        hits = find_codons(KNOWN_CDS, 1, kind="start")
        # Two in-frame ATG codons: positions 0 and 12.
        assert [hit["start"] for hit in hits] == [0, 12]
        assert all(hit["codon"] == "ATG" for hit in hits)

    def test_stop_codons(self) -> None:
        hits = find_codons(KNOWN_CDS, 1, kind="stop")
        assert [hit["codon"] for hit in hits] == ["TGA", "TAG"]

    def test_reverse_strand_coordinates(self) -> None:
        sequence = str(Seq(KNOWN_CDS).reverse_complement())
        hits = find_codons(sequence, -1, kind="start")
        # The forward ATGs at 0 and 12 map to forward-strand coordinates
        # len-3 and len-15 on the reverse-complement strand.
        assert sorted(hit["start"] for hit in hits) == [len(sequence) - 15, len(sequence) - 3]
        assert all(hit["strand"] == "-" for hit in hits)

    def test_limit_respected(self) -> None:
        hits = find_codons("ATG" * 10, 1, kind="start", limit=3)
        assert len(hits) == 3


class TestORFMode:
    """CDS/ORF interpretation: translation stops at the first in-frame stop."""

    def test_orf_mode_stops_at_internal_stop(self) -> None:
        # GGG-ATG-(GCT)40-TAA-CCC: a stop at 126 followed by a 3' CCC.
        sequence = "GGG" + "ATG" + "GCT" * 40 + "TAA" + "CCC"
        default = translate(sequence, frame=1)
        orf = translate(sequence, frame=1, orf_mode=True)
        assert default.status == "partial_3prime"  # frame continues into CCC
        assert orf.status == "complete"
        assert orf.stop_codon == "TAA"
        assert orf.stop_position == 126
        assert len(orf.protein) == 42

    def test_orf_mode_without_stop_is_unchanged_for_clean_cds(self) -> None:
        clean = "ATG" + "GCT" * 10 + "TAA"
        assert translate(clean, orf_mode=True).status == "complete"
        assert translate(clean, orf_mode=True).stop_position == 33

    def test_orf_mode_in_six_frame(self) -> None:
        sequence = "ATGAAATAGCCCCCC"
        results = six_frame_translation(sequence, orf_mode=True)
        assert results[0].stop_codon == "TAG"
        assert results[0].protein == "MK"
