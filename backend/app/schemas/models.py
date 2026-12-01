"""Pydantic request/response models for the QORVEX API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_SEQUENCE_LENGTH = 2_000_000


def _check_length(value: str) -> str:
    if len(value) > MAX_SEQUENCE_LENGTH:
        raise ValueError(
            f"Sequence exceeds the {MAX_SEQUENCE_LENGTH:,} character API limit "
            f"(received {len(value):,})."
        )
    return value


class SequenceInput(BaseModel):
    sequence: str = Field(..., description="Nucleotide sequence or FASTA text")
    molecule: Literal["auto", "DNA", "RNA"] = "auto"
    record_id: str | None = None

    _validate_length = field_validator("sequence")(_check_length)


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=2000)
    metadata: dict[str, Any] | None = None


class ProjectUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    metadata: dict[str, Any] | None = None


class SequenceAddRequest(BaseModel):
    sequence: str
    molecule: Literal["auto", "DNA", "RNA"] = "auto"
    description: str = ""

    _validate_length = field_validator("sequence")(_check_length)


class SequenceIntelligenceRequest(SequenceInput):
    window: int = Field(100, ge=5, le=10_000)
    step: int | None = Field(None, ge=1, le=10_000)


class TranscriptionRequest(SequenceInput):
    predict_structure: bool = True


class TranslationRequest(SequenceInput):
    table_id: int = Field(1, ge=1, le=33)
    frames: list[int] | None = None
    trim_stop: bool = True
    orf_mode: bool = True

    @field_validator("frames")
    @classmethod
    def _validate_frames(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return value
        allowed = {1, 2, 3, -1, -2, -3}
        invalid = [frame for frame in value if frame not in allowed]
        if invalid:
            raise ValueError(f"Invalid reading frames: {invalid}. Allowed: {sorted(allowed)}")
        return value


class ORFRequest(SequenceInput):
    min_length_nt: int = Field(150, ge=9, le=100_000)
    table_id: int = Field(1, ge=1, le=33)
    start_codons: Literal["atg", "table"] = "atg"
    include_partial: bool = True
    include_nested: bool = True
    max_orfs: int = Field(2000, ge=1, le=10_000)
    strands: list[Literal["+", "-"]] = Field(default_factory=lambda: ["+", "-"])


class ProteinRequest(BaseModel):
    sequence: str = Field(..., min_length=1, max_length=100_000)


class VariantRequest(BaseModel):
    reference: str
    alternate: str
    cds_start: int | None = Field(None, ge=0)
    cds_end: int | None = Field(None, ge=1)
    strand: Literal["+", "-"] = "+"
    table_id: int = Field(1, ge=1, le=33)
    auto_detect_cds: bool = True

    _validate_length = field_validator("reference", "alternate")(_check_length)


class StructureLookupRequest(BaseModel):
    sequence: str = ""
    header: str = Field("", max_length=500)
    pdb_id: str = Field("", max_length=8)


class PredictRequest(BaseModel):
    """Coding-potential prediction for one or more nucleotide sequences."""

    sequences: list[str] = Field(..., min_length=1, max_length=50)
    explain: bool = False


class SequenceClassificationRequest(BaseModel):
    """Coding-potential prediction for a single sequence."""

    sequence: str
    explain: bool = True

    _validate_length = field_validator("sequence")(_check_length)


class ReportRequest(BaseModel):
    """Full report request: the sequence plus optional report options."""

    sequence: str
    molecule: Literal["auto", "DNA", "RNA"] = "auto"
    title: str | None = Field(None, max_length=300)
    include_ml: bool = True

    _validate_length = field_validator("sequence")(_check_length)


class ExportRequest(BaseModel):
    formats: list[Literal["csv", "fasta", "zip", "json"]] = Field(
        default_factory=lambda: ["csv", "fasta", "zip"]
    )


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="allow")
    status: str
    version: str
    uptime_seconds: float
    checks: dict[str, Any]


class ErrorResponse(BaseModel):
    error: str
    code: str
    message: str
    details: dict[str, Any] | None = None
    request_id: str | None = None


class AnalysisEnvelope(BaseModel):
    model_config = ConfigDict(extra="allow")
    analysis_id: str | None = None
    duration_ms: int = 0
    disclaimer: str | None = None


__all__ = [
    "AnalysisEnvelope",
    "ErrorResponse",
    "ExportRequest",
    "HealthResponse",
    "ORFRequest",
    "PredictRequest",
    "ProjectCreate",
    "ProjectUpdate",
    "ProteinRequest",
    "ReportRequest",
    "SequenceAddRequest",
    "SequenceClassificationRequest",
    "SequenceInput",
    "SequenceIntelligenceRequest",
    "StructureLookupRequest",
    "TranscriptionRequest",
    "TranslationRequest",
    "VariantRequest",
]
