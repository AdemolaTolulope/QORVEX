"""Research report generation and machine-readable export endpoints."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.bioinformatics.sequence.validation import prepare_records
from app.core.config import get_settings
from app.database.db import get_database
from app.reporting.exports import write_exports
from app.reporting.generator import ReportInputs, build_report_pdf
from app.schemas.models import ReportRequest, SequenceInput
from app.services import analysis_service, ml_service

router = APIRouter(prefix="/api/reports", tags=["reporting"])


def _report_payload(payload: SequenceInput, run_ml: bool) -> tuple[dict[str, Any], str]:
    """Run the full analysis chain and assemble report inputs."""
    sequence = payload.sequence
    records = prepare_records(sequence if sequence.lstrip().startswith(">") else f">seq_1\n{sequence}")
    if not records:
        raise HTTPException(status_code=422, detail="No sequence record could be parsed.")
    record = records[0]
    validation = record["validation"]
    if not validation.get("is_valid"):
        raise HTTPException(
            status_code=422,
            detail={"message": "The sequence failed validation.", "errors": validation.get("errors", [])},
        )
    normalized = record["normalized_sequence"]

    warnings: list[str] = []
    sequence_analysis = analysis_service.run_sequence_intelligence(normalized)
    orf_result = analysis_service.run_orf_explorer(normalized, min_length_nt=150)
    protein_result = None
    if orf_result.get("orfs"):
        best = orf_result["orfs"][0]
        try:
            protein_result = analysis_service.run_protein_intelligence(best["protein"])["protein"]
        except Exception:
            protein_result = None
    else:
        warnings.append(
            "No open reading frame met the 150-nt threshold, so no protein characterisation was included."
        )

    translation = analysis_service.run_translation(normalized, frames=[1], orf_mode=True)

    ml_prediction = None
    model_info = None
    benchmark = None
    shap = None
    if run_ml and ml_service.model_available():
        try:
            ml_prediction = ml_service.predict_sequences([normalized], explain=False)
            model_info = ml_service.model_info()
            benchmark = ml_service.benchmark_results()
            shap = ml_service.shap_global()
            if shap and not shap.get("available"):
                shap = None
            if benchmark and not benchmark.get("available"):
                benchmark = None
        except Exception as exc:
            warnings.append(f"Machine-learning results could not be attached: {type(exc).__name__}")
    elif run_ml:
        warnings.append(
            "No trained machine-learning model was available, so no prediction or benchmark "
            "table was included."
        )

    dataset_metadata = None
    metadata_path = get_settings().datasets_dir / "processed" / "dataset_metadata.json"
    if metadata_path.exists():
        import json

        dataset_metadata = {"acquisition": json.loads(metadata_path.read_text(encoding="utf-8"))}

    inputs = ReportInputs(
        sequence_id=record["id"],
        sequence_description=record.get("description", ""),
        sequence_length=validation.get("length", len(normalized)),
        molecule_type=validation.get("molecule_type", "DNA"),
        sequence_analysis=sequence_analysis["analysis"],
        orf_result=orf_result,
        translation_result=translation,
        protein_result=protein_result,
        ml_prediction=ml_prediction,
        model_info=model_info,
        benchmark=benchmark,
        shap=shap,
        dataset_metadata=dataset_metadata,
        warnings=warnings,
    )
    return (
        {
            "inputs": inputs,
            "sequence_record": record,
            "sequence_analysis": sequence_analysis,
            "orf_result": orf_result,
            "protein_result": protein_result,
            "ml_prediction": ml_prediction,
            "normalized": normalized,
        },
        normalized,
    )


@router.post("/generate", summary="Generate an IMRaD research report (PDF)")
def generate_report(payload: ReportRequest) -> dict[str, Any]:
    started = time.perf_counter()
    bundle, normalized = _report_payload(
        SequenceInput(sequence=payload.sequence, molecule=payload.molecule), run_ml=payload.include_ml
    )
    inputs: ReportInputs = bundle["inputs"]
    if payload.title:
        inputs.custom_title = payload.title

    settings = get_settings()
    reports_dir = settings.storage_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(normalized.encode()).hexdigest()[:12]
    filename = f"qorvex_report_{digest}.pdf"
    meta = build_report_pdf(inputs, reports_dir / filename)
    meta["filename"] = filename
    meta["duration_ms"] = int((time.perf_counter() - started) * 1000)
    meta["download_url"] = f"/api/reports/download/{filename}"
    meta["warnings"] = inputs.warnings
    return meta


@router.post("/export", summary="Generate CSV/FASTA/ZIP exports")
def export_analysis(payload: SequenceInput) -> dict[str, Any]:
    started = time.perf_counter()
    bundle, normalized = _report_payload(payload, run_ml=False)
    settings = get_settings()
    export_dir = settings.storage_dir / "exports" / hashlib.sha256(normalized.encode()).hexdigest()[:12]
    files = write_exports(
        export_dir,
        sequence={
            "record_id": bundle["sequence_record"]["id"],
            "description": bundle["sequence_record"].get("description", ""),
            "normalized_sequence": normalized,
            "sha256": bundle["sequence_record"].get("sha256", ""),
            "validation": bundle["sequence_record"]["validation"],
        },
        sequence_analysis=bundle["sequence_analysis"]["analysis"],
        orf_result=bundle["orf_result"],
        protein=bundle["protein_result"],
    )
    return {
        "files": {name: Path(path).name for name, path in files.items()},
        "downloads": {
            name: f"/api/reports/download/{Path(path).name}" for name, path in files.items()
        },
        "export_directory": str(export_dir),
        "duration_ms": int((time.perf_counter() - started) * 1000),
        "disclaimer": (
            "These are machine-readable data exports, not the research report. Numeric columns "
            "retain numeric types; ORF coordinates are 1-based inclusive."
        ),
    }


@router.get("/download/{filename}", summary="Download a generated report or export")
def download(filename: str) -> FileResponse:
    settings = get_settings()
    name = Path(filename).name
    if name != filename or name.startswith("."):
        raise HTTPException(status_code=400, detail="Invalid filename.")
    candidates = [
        settings.storage_dir / "reports" / name,
        settings.storage_dir / "exports" / name,
    ]
    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return FileResponse(candidate, filename=name)
    for directory in (settings.storage_dir / "exports").glob("*"):
        candidate = directory / name
        if candidate.exists() and candidate.is_file():
            return FileResponse(candidate, filename=name)
    raise HTTPException(status_code=404, detail=f"File '{name}' was not found.")


@router.get("/references", summary="Verified reference list used in reports")
def references() -> dict[str, Any]:
    from app.reporting.references import numbered_references

    items = numbered_references()
    return {
        "count": len(items),
        "verified": sum(1 for item in items if item["verification"] == "verified"),
        "flagged_for_review": sum(1 for item in items if item["verification"] != "verified"),
        "references": items,
    }
