"""Analysis endpoints: sequence intelligence, transcription, translation, ORF,
protein, variants and structures."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.bioinformatics.translation.genetic_code import list_genetic_codes
from app.schemas.models import (
    ORFRequest,
    ProteinRequest,
    SequenceIntelligenceRequest,
    SequenceInput,
    StructureLookupRequest,
    TranscriptionRequest,
    TranslationRequest,
    VariantRequest,
)
from app.services import analysis_service

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


@router.post("/validate", summary="Validate a nucleotide sequence")
def validate_sequence_endpoint(payload: SequenceInput) -> dict[str, Any]:
    return analysis_service.validate_only(payload.sequence, molecule=payload.molecule)


@router.post("/sequence", summary="Sequence intelligence: composition, skew, GC, complexity")
def sequence_intelligence(payload: SequenceIntelligenceRequest) -> dict[str, Any]:
    return analysis_service.run_sequence_intelligence(
        payload.sequence, window=payload.window, step=payload.step, molecule=payload.molecule
    )


@router.post("/transcription", summary="Transcription and RNA secondary-structure prediction")
def transcription(payload: TranscriptionRequest) -> dict[str, Any]:
    return analysis_service.run_transcription(
        payload.sequence,
        predict_structure=payload.predict_structure,
        molecule=payload.molecule,
    )


@router.post("/translation", summary="Six-frame translation with configurable genetic code")
def translation(payload: TranslationRequest) -> dict[str, Any]:
    return analysis_service.run_translation(
        payload.sequence,
        table_id=payload.table_id,
        frames=payload.frames,
        trim_stop=payload.trim_stop,
        molecule=payload.molecule,
        orf_mode=payload.orf_mode,
    )


@router.post("/orfs", summary="Six-frame open reading frame detection")
def orf_explorer(payload: ORFRequest) -> dict[str, Any]:
    return analysis_service.run_orf_explorer(
        payload.sequence,
        min_length_nt=payload.min_length_nt,
        table_id=payload.table_id,
        start_codons=payload.start_codons,
        include_partial=payload.include_partial,
        include_nested=payload.include_nested,
        max_orfs=payload.max_orfs,
        strands=tuple(payload.strands),
        molecule=payload.molecule,
    )


@router.post("/protein", summary="Protein physicochemical characterisation")
def protein(payload: ProteinRequest) -> dict[str, Any]:
    return analysis_service.run_protein_intelligence(payload.sequence)


@router.post("/variants", summary="Variant calling and coding-consequence classification")
def variants(payload: VariantRequest) -> dict[str, Any]:
    if (payload.cds_start is None) != (payload.cds_end is None):
        raise HTTPException(
            status_code=422,
            detail="cds_start and cds_end must be provided together, or both omitted.",
        )
    return analysis_service.run_variant_analysis(
        payload.reference,
        payload.alternate,
        cds_start=payload.cds_start,
        cds_end=payload.cds_end,
        strand=payload.strand,
        table_id=payload.table_id,
        auto_detect_cds=payload.auto_detect_cds,
    )


@router.get("/genetic-codes", summary="List NCBI genetic code tables")
def genetic_codes() -> dict[str, Any]:
    codes = list_genetic_codes()
    return {"count": len(codes), "codes": codes}


@router.post("/structures/lookup", summary="Find candidate PDB structures")
def structure_lookup(payload: StructureLookupRequest) -> dict[str, Any]:
    return analysis_service.run_structure_lookup(
        payload.sequence, header=payload.header, pdb_id=payload.pdb_id
    )


@router.get("/structures/download/{pdb_id}", summary="Download a PDB structure file")
def structure_download(pdb_id: str) -> dict[str, Any]:
    started = time.perf_counter()
    payload = analysis_service.download_structure(pdb_id)
    payload["duration_ms"] = int((time.perf_counter() - started) * 1000)
    return payload


@router.post("/structures/upload", summary="Validate an uploaded PDB/mmCIF structure")
async def structure_upload(file: UploadFile = File(...)) -> dict[str, Any]:
    content = await file.read()
    return analysis_service.validate_structure_upload(content, file.filename or "structure.pdb")
