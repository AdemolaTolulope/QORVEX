"""SQLite persistence for projects, analyses and artifacts.

The schema is intentionally migration-friendly: every table is created with
``CREATE TABLE IF NOT EXISTS`` and the applied schema version is recorded in a
``schema_meta`` table so future migrations can branch on it.

Large payloads (sequences, analysis JSON) are stored as JSON text. Uploaded
structure files are stored on disk under ``storage/uploads`` and referenced by
path and SHA-256 so that the database stays small.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.core.config import get_settings
from app.core.errors import NotFoundError

SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    metadata_json TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS sequences (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    record_id TEXT NOT NULL,
    description TEXT DEFAULT '',
    molecule_type TEXT DEFAULT 'DNA',
    original_sequence TEXT NOT NULL,
    normalized_sequence TEXT NOT NULL,
    length INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    source TEXT DEFAULT 'paste',
    validation_json TEXT DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sequences_project ON sequences(project_id);

CREATE TABLE IF NOT EXISTS analyses (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    sequence_id TEXT REFERENCES sequences(id) ON DELETE SET NULL,
    analysis_type TEXT NOT NULL,
    parameters_json TEXT DEFAULT '{}',
    results_json TEXT NOT NULL,
    status TEXT DEFAULT 'completed',
    duration_ms INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_analyses_project ON analyses(project_id);
CREATE INDEX IF NOT EXISTS idx_analyses_type ON analyses(analysis_type);

CREATE TABLE IF NOT EXISTS artifacts (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    analysis_id TEXT REFERENCES analyses(id) ON DELETE SET NULL,
    kind TEXT NOT NULL,
    filename TEXT NOT NULL,
    path TEXT NOT NULL,
    size_bytes INTEGER DEFAULT 0,
    sha256 TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_artifacts_project ON artifacts(project_id);

CREATE TABLE IF NOT EXISTS uploads (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    format TEXT NOT NULL,
    path TEXT NOT NULL,
    size_bytes INTEGER DEFAULT 0,
    sha256 TEXT NOT NULL,
    atom_records INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Thread-safe SQLite wrapper using one connection per thread."""

    def __init__(self, path: Path | str | None = None) -> None:
        settings = get_settings()
        self.path = Path(path or settings.db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._lock = threading.Lock()
        self.initialize()

    # -- connection management -------------------------------------------
    @property
    def connection(self) -> sqlite3.Connection:
        connection = getattr(self._local, "connection", None)
        if connection is None:
            connection = sqlite3.connect(self.path, check_same_thread=False, timeout=30)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA journal_mode = WAL")
            self._local.connection = connection
        return connection

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        connection = self.connection
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise

    def initialize(self) -> None:
        with self._lock, self.transaction() as connection:
            connection.executescript(_SCHEMA)
            connection.execute(
                "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', ?)",
                (str(SCHEMA_VERSION),),
            )

    def close(self) -> None:
        connection = getattr(self._local, "connection", None)
        if connection is not None:
            connection.close()
            self._local.connection = None

    # -- projects ---------------------------------------------------------
    def create_project(self, name: str, description: str = "", metadata: dict | None = None) -> dict[str, Any]:
        project_id = f"prj_{uuid.uuid4().hex[:12]}"
        now = utcnow()
        with self.transaction() as connection:
            connection.execute(
                "INSERT INTO projects(id, name, description, created_at, updated_at, metadata_json) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (project_id, name, description, now, now, json.dumps(metadata or {})),
            )
        return self.get_project(project_id)

    def get_project(self, project_id: str) -> dict[str, Any]:
        row = self.connection.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"Project '{project_id}' was not found.")
        return self._project_dict(row)

    def _project_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        project = dict(row)
        project["metadata"] = json.loads(project.pop("metadata_json") or "{}")
        counts = self.connection.execute(
            "SELECT COUNT(*) AS sequences FROM sequences WHERE project_id = ?", (project["id"],)
        ).fetchone()
        analysis_count = self.connection.execute(
            "SELECT COUNT(*) AS analyses FROM analyses WHERE project_id = ?", (project["id"],)
        ).fetchone()
        project["sequence_count"] = int(counts["sequences"]) if counts else 0
        project["analysis_count"] = int(analysis_count["analyses"]) if analysis_count else 0
        return project

    def list_projects(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM projects ORDER BY updated_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [self._project_dict(row) for row in rows]

    def update_project(self, project_id: str, **fields: Any) -> dict[str, Any]:
        self.get_project(project_id)
        updates = {}
        if "name" in fields and fields["name"]:
            updates["name"] = fields["name"]
        if "description" in fields:
            updates["description"] = fields["description"]
        if "metadata" in fields and fields["metadata"] is not None:
            updates["metadata_json"] = json.dumps(fields["metadata"])
        if not updates:
            return self.get_project(project_id)
        updates["updated_at"] = utcnow()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.transaction() as connection:
            connection.execute(
                f"UPDATE projects SET {assignments} WHERE id = ?",
                (*updates.values(), project_id),
            )
        return self.get_project(project_id)

    def delete_project(self, project_id: str) -> None:
        self.get_project(project_id)
        with self.transaction() as connection:
            connection.execute("DELETE FROM projects WHERE id = ?", (project_id,))

    def touch_project(self, project_id: str) -> None:
        with self.transaction() as connection:
            connection.execute(
                "UPDATE projects SET updated_at = ? WHERE id = ?", (utcnow(), project_id)
            )

    # -- sequences --------------------------------------------------------
    def add_sequence(self, project_id: str, record: dict[str, Any], source: str = "paste") -> dict[str, Any]:
        self.get_project(project_id)
        sequence_id = f"seq_{uuid.uuid4().hex[:12]}"
        now = utcnow()
        validation = record.get("validation") or {}
        with self.transaction() as connection:
            connection.execute(
                "INSERT INTO sequences(id, project_id, record_id, description, molecule_type, "
                "original_sequence, normalized_sequence, length, sha256, source, validation_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    sequence_id,
                    project_id,
                    record["id"],
                    record.get("description", ""),
                    validation.get("molecule_type", "DNA"),
                    record["original_sequence"],
                    record["normalized_sequence"],
                    validation.get("length", len(record["normalized_sequence"])),
                    record["sha256"],
                    source,
                    json.dumps(validation),
                    now,
                ),
            )
            connection.execute(
                "UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id)
            )
        return self.get_sequence(sequence_id)

    def get_sequence(self, sequence_id: str) -> dict[str, Any]:
        row = self.connection.execute(
            "SELECT * FROM sequences WHERE id = ?", (sequence_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"Sequence '{sequence_id}' was not found.")
        payload = dict(row)
        payload["validation"] = json.loads(payload.pop("validation_json") or "{}")
        return payload

    def list_sequences(self, project_id: str, limit: int = 200) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM sequences WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
            (project_id, limit),
        ).fetchall()
        results = []
        for row in rows:
            payload = dict(row)
            payload["validation"] = json.loads(payload.pop("validation_json") or "{}")
            results.append(payload)
        return results

    def delete_sequence(self, sequence_id: str) -> None:
        self.get_sequence(sequence_id)
        with self.transaction() as connection:
            connection.execute("DELETE FROM sequences WHERE id = ?", (sequence_id,))

    # -- analyses ---------------------------------------------------------
    def save_analysis(
        self,
        project_id: str,
        analysis_type: str,
        results: dict[str, Any],
        sequence_id: str | None = None,
        parameters: dict[str, Any] | None = None,
        duration_ms: int = 0,
        status: str = "completed",
    ) -> dict[str, Any]:
        self.get_project(project_id)
        analysis_id = f"ana_{uuid.uuid4().hex[:12]}"
        now = utcnow()
        with self.transaction() as connection:
            connection.execute(
                "INSERT INTO analyses(id, project_id, sequence_id, analysis_type, parameters_json, "
                "results_json, status, duration_ms, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    analysis_id,
                    project_id,
                    sequence_id,
                    analysis_type,
                    json.dumps(parameters or {}, default=str),
                    json.dumps(results, default=str),
                    status,
                    duration_ms,
                    now,
                ),
            )
            connection.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
        return self.get_analysis(analysis_id)

    def get_analysis(self, analysis_id: str, include_results: bool = True) -> dict[str, Any]:
        row = self.connection.execute(
            "SELECT * FROM analyses WHERE id = ?", (analysis_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"Analysis '{analysis_id}' was not found.")
        payload = dict(row)
        payload["parameters"] = json.loads(payload.pop("parameters_json") or "{}")
        results_json = payload.pop("results_json")
        if include_results:
            payload["results"] = json.loads(results_json)
        else:
            payload["result_keys"] = list(json.loads(results_json).keys())
        return payload

    def list_analyses(
        self, project_id: str, analysis_type: str | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        if analysis_type:
            rows = self.connection.execute(
                "SELECT id, project_id, sequence_id, analysis_type, status, duration_ms, created_at "
                "FROM analyses WHERE project_id = ? AND analysis_type = ? ORDER BY created_at DESC LIMIT ?",
                (project_id, analysis_type, limit),
            ).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT id, project_id, sequence_id, analysis_type, status, duration_ms, created_at "
                "FROM analyses WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
                (project_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def count_analyses(self) -> dict[str, int]:
        rows = self.connection.execute(
            "SELECT analysis_type, COUNT(*) AS count FROM analyses GROUP BY analysis_type"
        ).fetchall()
        return {row["analysis_type"]: int(row["count"]) for row in rows}

    # -- artifacts --------------------------------------------------------
    def save_artifact(
        self,
        project_id: str,
        kind: str,
        filename: str,
        path: str,
        size_bytes: int = 0,
        sha256: str = "",
        analysis_id: str | None = None,
    ) -> dict[str, Any]:
        artifact_id = f"art_{uuid.uuid4().hex[:12]}"
        with self.transaction() as connection:
            connection.execute(
                "INSERT INTO artifacts(id, project_id, analysis_id, kind, filename, path, size_bytes, sha256, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    artifact_id,
                    project_id,
                    analysis_id,
                    kind,
                    filename,
                    path,
                    size_bytes,
                    sha256,
                    utcnow(),
                ),
            )
        row = self.connection.execute(
            "SELECT * FROM artifacts WHERE id = ?", (artifact_id,)
        ).fetchone()
        return dict(row)

    def list_artifacts(self, project_id: str, limit: int = 100) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM artifacts WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
            (project_id, limit),
        ).fetchall()
        return [dict(row) for row in rows]

    # -- uploads ----------------------------------------------------------
    def save_upload(self, record: dict[str, Any]) -> dict[str, Any]:
        upload_id = record.get("id") or f"upl_{uuid.uuid4().hex[:12]}"
        with self.transaction() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO uploads(id, filename, format, path, size_bytes, sha256, atom_records, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    upload_id,
                    record["filename"],
                    record.get("format", "pdb"),
                    record["path"],
                    record.get("size_bytes", 0),
                    record.get("sha256", ""),
                    record.get("atom_records", 0),
                    utcnow(),
                ),
            )
        row = self.connection.execute("SELECT * FROM uploads WHERE id = ?", (upload_id,)).fetchone()
        return dict(row)

    def get_upload(self, upload_id: str) -> dict[str, Any]:
        row = self.connection.execute("SELECT * FROM uploads WHERE id = ?", (upload_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"Upload '{upload_id}' was not found.")
        return dict(row)

    def stats(self) -> dict[str, Any]:
        def scalar(query: str) -> int:
            row = self.connection.execute(query).fetchone()
            return int(row[0]) if row else 0

        return {
            "projects": scalar("SELECT COUNT(*) FROM projects"),
            "sequences": scalar("SELECT COUNT(*) FROM sequences"),
            "analyses": scalar("SELECT COUNT(*) FROM analyses"),
            "artifacts": scalar("SELECT COUNT(*) FROM artifacts"),
            "uploads": scalar("SELECT COUNT(*) FROM uploads"),
            "analyses_by_type": self.count_analyses(),
            "schema_version": SCHEMA_VERSION,
            "database_path": str(self.path),
        }


_database: Database | None = None


def get_database() -> Database:
    """Return the process-wide database instance."""
    global _database
    if _database is None:
        _database = Database()
    return _database


__all__ = ["Database", "SCHEMA_VERSION", "get_database", "utcnow"]
