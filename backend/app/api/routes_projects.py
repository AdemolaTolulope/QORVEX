"""Project, sequence and analysis-history endpoints backed by SQLite."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from app.bioinformatics.sequence.validation import prepare_records
from app.database.db import get_database
from app.schemas.models import ProjectCreate, ProjectUpdate, SequenceAddRequest

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", summary="List projects")
def list_projects(limit: int = Query(100, ge=1, le=500)) -> dict[str, Any]:
    database = get_database()
    return {"projects": database.list_projects(limit=limit)}


@router.post("", status_code=201, summary="Create a project")
def create_project(payload: ProjectCreate) -> dict[str, Any]:
    database = get_database()
    return database.create_project(payload.name, payload.description, payload.metadata)


@router.get("/{project_id}", summary="Get a project")
def get_project(project_id: str) -> dict[str, Any]:
    return get_database().get_project(project_id)


@router.patch("/{project_id}", summary="Update a project")
def update_project(project_id: str, payload: ProjectUpdate) -> dict[str, Any]:
    return get_database().update_project(
        project_id,
        name=payload.name,
        description=payload.description,
        metadata=payload.metadata,
    )


@router.delete("/{project_id}", status_code=204, summary="Delete a project and its data")
def delete_project(project_id: str) -> None:
    get_database().delete_project(project_id)


@router.get("/{project_id}/sequences", summary="List project sequences")
def list_sequences(project_id: str, limit: int = Query(200, ge=1, le=1000)) -> dict[str, Any]:
    return {"sequences": get_database().list_sequences(project_id, limit=limit)}


@router.post("/{project_id}/sequences", status_code=201, summary="Add sequences to a project")
def add_sequences(project_id: str, payload: SequenceAddRequest) -> dict[str, Any]:
    database = get_database()
    database.get_project(project_id)
    records = prepare_records(payload.sequence)
    stored = []
    for record in records:
        stored.append(database.add_sequence(project_id, record))
    return {"added": len(stored), "sequences": stored}


@router.delete("/{project_id}/sequences/{sequence_id}", status_code=204, summary="Delete a sequence")
def delete_sequence(project_id: str, sequence_id: str) -> None:
    get_database().delete_sequence(sequence_id)


@router.get("/{project_id}/analyses", summary="List project analyses")
def list_analyses(
    project_id: str,
    analysis_type: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
) -> dict[str, Any]:
    return {
        "analyses": get_database().list_analyses(
            project_id, analysis_type=analysis_type, limit=limit
        )
    }


@router.get("/{project_id}/analyses/{analysis_id}", summary="Get an analysis result")
def get_analysis(project_id: str, analysis_id: str) -> dict[str, Any]:
    database = get_database()
    database.get_project(project_id)
    return database.get_analysis(analysis_id)


@router.get("/{project_id}/artifacts", summary="List generated artifacts")
def list_artifacts(project_id: str) -> dict[str, Any]:
    return {"artifacts": get_database().list_artifacts(project_id)}
