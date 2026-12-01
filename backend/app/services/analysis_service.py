"""High-level analysis orchestration used by the API and the reporting engine.

Every function here:
* validates its input through the sequence layer,
* records the exact parameters used,
* returns a payload that includes the methodological caveats that apply,
* never raises a bare exception to the client — errors become :class:`QorvexError`
  subclasses handled by the API error handlers.
"""

from __future__ import annotations

import time
from typing import Any

from app.bioinformatics.orf.detector import ORFConfig, detect_orfs
from app.bioinformatics.protein.properties import analyze_protein
from app.bioinformatics.sequence.analysis import analyze_sequence
from app.bioinformatics.sequence.validation import prepare_records, validate_sequence
from app.bioinformatics.structures.lookup import (
    fetch_structure_file,
    find_structures,
    validate_upload,
)
from app.bioinformatics.transcription.engine import (
    mrna_composition,
    predict_rna_structure,
    transcribe_sequence,
)
from app.bioinformatics.translation.engine import six_frame_translation
from app.bioinformatics.variants.caller import CodingContext, analyze_variants
from app.core.errors import AnalysisError, SequenceInputError

DISCLAIMERS = {
    "sequence": (
        "Composition statistics describe the submitted sequence only. They are not a "
        "functional, taxonomic or clinical annotation."
    ),
    "orf": (
        "Open reading frames are computational candidates. The longest or highest-scoring "
        "ORF is not necessarily a biological gene, and ORF detection alone cannot confirm "
        "a protein-coding locus."
    ),
    "protein": (
        "Physicochemical properties are theoretical calculations from the amino-acid "
        "sequence. They do not establish structure, localisation, function or stability in vivo."
    ),
    "variant": (
        "Consequence classes describe the molecular effect on the encoded protein. They do "
        "not establish pathogenicity or clinical significance, and should be interpreted "
        "with an independently validated gene model."
    ),
    "structure": (
        "An experimentally determined structure is only shown when a database match exists. "
        "A matching structure does not prove that the submitted sequence adopts that fold. "
        "Predicted and illustrative structures are labelled as such."
    ),
    "machine_learning": (
        "The coding-potential model reports a statistical prediction from sequence-derived "
        "features. It does not prove that a region is translated, nor does it establish gene "
        "expression."
    ),
}


def _normalise_sequence(sequence: str, molecule: str = "auto") -> tuple[str, dict[str, Any]]:
    records = prepare_records(sequence if sequence.lstrip().startswith(">") else f">seq_1\n{sequence}")
    if not records:
        raise SequenceInputError("No sequence records could be parsed from the input.")
    record = records[0]
    validation = record["validation"]
    if not validation.get("is_valid", False):
        raise SequenceInputError(
            "The sequence failed validation.",
            {
                "errors": validation.get("errors", []),
                "invalid_characters": validation.get("invalid_characters", {}),
            },
        )
    return record["normalized_sequence"], record


def run_sequence_intelligence(
    sequence: str, window: int = 100, step: int | None = None, molecule: str = "auto"
) -> dict[str, Any]:
    started = time.perf_counter()
    normalized, record = _normalise_sequence(sequence, molecule)
    if window < 5:
        raise AnalysisError("window must be at least 5")
    analysis = analyze_sequence(
        normalized, molecule=record["validation"].get("molecule_type", "DNA"), gc_window=window
    )
    if step is not None and step > 0:
        from app.bioinformatics.sequence.analysis import sliding_window_gc

        analysis["gc_window"] = sliding_window_gc(normalized, window=window, step=step)
    return {
        "sequence_id": record["id"],
        "length": analysis["length"],
        "analysis": analysis,
        "parameters": {"window": window, "step": step},
        "duration_ms": int((time.perf_counter() - started) * 1000),
        "disclaimer": DISCLAIMERS["sequence"],
    }


def run_transcription(
    sequence: str,
    predict_structure: bool = True,
    molecule: str = "auto",
) -> dict[str, Any]:
    started = time.perf_counter()
    normalized, record = _normalise_sequence(sequence, molecule)
    transcription = transcribe_sequence(normalized)
    payload: dict[str, Any] = {
        "sequence_id": record["id"],
        "length": transcription.length,
        "dna": transcription.dna,
        "mrna": transcription.mrna,
        "template_dna": transcription.template_dna,
        "reverse_complement": transcription.reverse_complement,
        "gc_content": transcription.gc_content,
        "source_molecule": transcription.source_molecule,
        "mrna_composition": mrna_composition(transcription.mrna),
        "parameters": {"predict_structure": predict_structure},
        "duration_ms": int((time.perf_counter() - started) * 1000),
    }
    if predict_structure:
        structure = predict_rna_structure(transcription.mrna)
        payload["rna_structure"] = structure.to_dict() if structure else {
            "available": False,
            "reason": "RNA secondary-structure prediction is limited to 400 nt in this build.",
        }
    return payload


def run_translation(
    sequence: str,
    table_id: int = 1,
    frames: list[int] | None = None,
    trim_stop: bool = True,
    molecule: str = "auto",
    orf_mode: bool = False,
) -> dict[str, Any]:
    started = time.perf_counter()
    normalized, record = _normalise_sequence(sequence, molecule)
    if len(normalized) < 3:
        raise AnalysisError("A sequence of at least 3 nucleotides is required for translation.")
    requested = frames or [1, 2, 3, -1, -2, -3]
    results = six_frame_translation(
        normalized, table_id=table_id, trim_stop=trim_stop, orf_mode=orf_mode
    )
    selected = [result.to_dict() for result in results if result.frame in requested]
    return {
        "sequence_id": record["id"],
        "length": len(normalized),
        "table_id": table_id,
        "frames": selected,
        "mrna": transcribe_sequence(normalized).mrna,
        "parameters": {
            "table_id": table_id,
            "frames": requested,
            "trim_stop": trim_stop,
            "orf_mode": orf_mode,
        },
        "duration_ms": int((time.perf_counter() - started) * 1000),
        "disclaimer": (
            "Translations use the selected NCBI genetic code. Ambiguous codons that resolve "
            "to a single residue are translated; otherwise they are reported as X."
        ),
    }


def run_orf_explorer(
    sequence: str,
    min_length_nt: int = 150,
    table_id: int = 1,
    start_codons: str = "atg",
    include_partial: bool = True,
    include_nested: bool = True,
    max_orfs: int = 2000,
    strands: tuple[str, ...] = ("+", "-"),
    molecule: str = "auto",
) -> dict[str, Any]:
    started = time.perf_counter()
    normalized, record = _normalise_sequence(sequence, molecule)
    config = ORFConfig(
        min_length_nt=min_length_nt,
        table_id=table_id,
        start_codons=start_codons,  # type: ignore[arg-type]
        include_partial=include_partial,
        include_nested=include_nested,
        max_orfs=max_orfs,
        strands=tuple(strands),
    )
    result = detect_orfs(normalized, config)
    return {
        "sequence_id": record["id"],
        "sequence_length": result.sequence_length,
        "orfs": result.orfs,
        "summary": result.summary,
        "frame_tracks": result.frame_tracks,
        "config": result.config,
        "parameters": {
            "min_length_nt": min_length_nt,
            "table_id": table_id,
            "start_codons": start_codons,
            "include_partial": include_partial,
            "include_nested": include_nested,
            "strands": list(strands),
        },
        "duration_ms": int((time.perf_counter() - started) * 1000),
        "disclaimer": DISCLAIMERS["orf"],
    }


def run_protein_intelligence(sequence: str) -> dict[str, Any]:
    started = time.perf_counter()
    sequence = sequence.strip().upper()
    if not sequence:
        raise SequenceInputError("A protein sequence is required.")
    if any(ch.isdigit() for ch in sequence):
        raise SequenceInputError("Protein sequences must not contain digits.")
    report = analyze_protein(sequence)
    if report.get("length", 0) == 0:
        raise SequenceInputError(
            "The protein sequence contains no standard amino-acid residues.",
            {"non_standard_residues": report.get("non_standard_residues", {})},
        )
    return {
        "protein": report,
        "parameters": {"validate_with_biopython": True},
        "duration_ms": int((time.perf_counter() - started) * 1000),
        "disclaimer": DISCLAIMERS["protein"],
    }


def run_variant_analysis(
    reference: str,
    alternate: str,
    cds_start: int | None = None,
    cds_end: int | None = None,
    strand: str = "+",
    table_id: int = 1,
    auto_detect_cds: bool = True,
) -> dict[str, Any]:
    started = time.perf_counter()
    ref_normalized, _ = _normalise_sequence(reference)
    alt_normalized, _ = _normalise_sequence(alternate)
    context: CodingContext | None = None
    if cds_start is not None and cds_end is not None:
        context = CodingContext(
            start=cds_start,
            end=cds_end,
            strand=strand,
            table_id=table_id,
            source="user",
        )
    result = analyze_variants(
        ref_normalized,
        alt_normalized,
        context=context,
        auto_detect_cds=auto_detect_cds and context is None,
        table_id=table_id,
    )
    result["parameters"] = {
        "cds_start": cds_start,
        "cds_end": cds_end,
        "strand": strand,
        "table_id": table_id,
        "auto_detect_cds": auto_detect_cds,
    }
    result["duration_ms"] = int((time.perf_counter() - started) * 1000)
    return result


def run_structure_lookup(
    sequence: str, header: str = "", pdb_id: str = ""
) -> dict[str, Any]:
    started = time.perf_counter()
    result = find_structures(sequence or "X", header=header, explicit_pdb_id=pdb_id)
    payload = result.to_dict()
    payload["duration_ms"] = int((time.perf_counter() - started) * 1000)
    payload["disclaimer"] = DISCLAIMERS["structure"]
    return payload


def download_structure(pdb_id: str) -> dict[str, Any]:
    result = fetch_structure_file(pdb_id)
    if not result.get("ok"):
        raise SequenceInputError(result.get("error", "The structure could not be downloaded."))
    result["disclaimer"] = DISCLAIMERS["structure"]
    return result


def validate_structure_upload(content: bytes, filename: str) -> dict[str, Any]:
    result = validate_upload(content, filename)
    payload = {
        "valid": result["valid"],
        "format": result.get("format"),
        "errors": result.get("errors", []),
        "size_bytes": result.get("size_bytes", 0),
        "sha256": result.get("sha256", ""),
        "atom_records": result.get("atom_records", 0),
        "label": "uploaded",
        "disclaimer": DISCLAIMERS["structure"],
    }
    if result["valid"]:
        payload["content"] = result["content"]
    return payload


def validate_only(sequence: str, molecule: str = "auto") -> dict[str, Any]:
    """Validate input without running an analysis (used by the input panel)."""
    text = sequence if sequence.lstrip().startswith(">") else sequence
    try:
        records = prepare_records(text)
    except SequenceInputError:
        validation = validate_sequence(sequence, molecule=molecule)
        return {"records": [], "validation": validation.to_dict()}
    return {
        "records": [
            {
                "id": record["id"],
                "description": record["description"],
                "length": record["validation"]["length"],
                "is_valid": record["validation"]["is_valid"],
                "molecule_type": record["validation"]["molecule_type"],
                "gc_content": record["validation"]["gc_content"],
                "warnings": record["validation"]["warnings"],
                "errors": record["validation"]["errors"],
                "transformations": record["transformations"],
            }
            for record in records
        ],
        "validation": records[0]["validation"] if records else {},
    }


__all__ = [
    "DISCLAIMERS",
    "download_structure",
    "run_orf_explorer",
    "run_protein_intelligence",
    "run_sequence_intelligence",
    "run_structure_lookup",
    "run_transcription",
    "run_translation",
    "run_variant_analysis",
    "validate_only",
    "validate_structure_upload",
]
