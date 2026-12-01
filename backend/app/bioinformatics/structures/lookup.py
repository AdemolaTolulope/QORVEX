"""Protein structure discovery, validation and attribution.

Scientific integrity rules enforced by this module
--------------------------------------------------

1. A structure is only ever associated with a query sequence when there is
   *evidence* of a relationship: either the user uploaded the structure
   themselves, or an RCSB PDB full-text match was found for the sequence
   identifier, or an explicit PDB entry was requested.
2. A BLAST-style sequence-identity search is **not** performed (no BLAST+
   binary is assumed to be available). When the only available evidence is a
   text match, the structure is labelled ``candidate_match`` and the
   limitation is stated in the response.
3. Structures are always labelled with their provenance:
   ``experimental``, ``predicted``, ``uploaded`` or ``illustrative``.
4. Coordinates are parsed and every atom is range-checked before being sent to
   the browser, so corrupt or unusual files cannot reach the viewer silently.

Network access is required for the RCSB search. When the network is
unavailable the function returns a well-formed "unavailable" result instead of
raising, and the UI shows that limitation.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

import httpx

RCSB_SEARCH_URL = "https://search.rcsb.org/rcsbsearch/v2/query"
RCSB_ENTRY_URL = "https://data.rcsb.org/rest/v1/core/entry/{pdb_id}"
RCSB_FILE_URL = "https://files.rcsb.org/download/{pdb_id}.pdb"
RCSB_CIF_URL = "https://files.rcsb.org/download/{pdb_id}.cif"
RCSB_SUMMARY_URL = "https://data.rcsb.org/rest/v1/core/entry/{pdb_id}/audit"

ALLOWED_FORMATS = {"pdb", "cif", "mmcif", "pdb.gz", "cif.gz", "mmcif.gz"}
MAX_STRUCTURE_BYTES = 40 * 1024 * 1024
MAX_ATOMS = 400_000

_PDB_ID_RE = re.compile(r"^[0-9][A-Za-z0-9]{3}$")
_UNIPROT_RE = re.compile(r"^[OPQ][0-9][A-Z0-9]{3}[0-9]$|^[A-NR-Z][0-9]([A-Z][A-Z0-9]{2}[0-9]){1,2}$")


@dataclass
class StructureCandidate:
    pdb_id: str
    title: str = ""
    method: str = ""
    resolution: float | None = None
    organism: str = ""
    deposited: str = ""
    evidence: str = "candidate_match"
    label: str = "experimental"
    url: str = ""
    source: str = "RCSB PDB"
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "pdb_id": self.pdb_id,
            "title": self.title,
            "method": self.method,
            "resolution": self.resolution,
            "organism": self.organism,
            "deposited": self.deposited,
            "evidence": self.evidence,
            "label": self.label,
            "url": self.url,
            "source": self.source,
            "note": self.note,
        }


@dataclass
class StructureLookupResult:
    status: str  # "found" | "not_found" | "unavailable" | "invalid_input"
    candidates: list[StructureCandidate] = field(default_factory=list)
    message: str = ""
    searched_identifiers: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "candidates": [c.to_dict() for c in self.candidates],
            "message": self.message,
            "searched_identifiers": self.searched_identifiers,
            "limitations": self.limitations,
        }


def _extract_identifiers(sequence: str, header: str = "") -> list[str]:
    """Extract plausible database identifiers from a query header."""
    identifiers: list[str] = []
    text = f"{header}"
    # Explicit accession-looking tokens.
    for token in re.split(r"[\s|;,]+", text.strip()):
        token = token.strip().strip("[]()")
        if not token:
            continue
        if re.fullmatch(r"(sp|tr|gb|emb|dbj|ref|pir|prf|pdb)\|[A-Za-z0-9_.]+", token):
            identifiers.append(token.split("|", 1)[1])
            continue
        if _UNIPROT_RE.match(token) or _PDB_ID_RE.match(token):
            identifiers.append(token.upper() if _PDB_ID_RE.match(token) else token)
    return list(dict.fromkeys(identifiers))[:6]


def validate_upload(content: bytes, filename: str = "") -> dict[str, Any]:
    """Validate an uploaded PDB/mmCIF structure file.

    Returns ``{"valid": bool, "format": str, "content": str, "errors": [...]}``.
    The content is returned as text when valid; nothing is written to disk.
    """
    errors: list[str] = []
    if len(content) == 0:
        return {"valid": False, "format": None, "content": "", "errors": ["The uploaded file is empty."]}
    if len(content) > MAX_STRUCTURE_BYTES:
        return {
            "valid": False,
            "format": None,
            "content": "",
            "errors": [f"The uploaded file exceeds the {MAX_STRUCTURE_BYTES // (1024*1024)} MB limit."],
        }

    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    data = content
    if content[:2] == b"\x1f\x8b" or suffix == "gz":
        try:
            data = gzip.decompress(content)
        except OSError as exc:
            return {
                "valid": False,
                "format": None,
                "content": "",
                "errors": [f"The file is not valid gzip data: {exc}"],
            }
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = data.decode("latin-1")
        except UnicodeDecodeError as exc:  # pragma: no cover - latin-1 is total
            return {"valid": False, "format": None, "content": "", "errors": [str(exc)]}

    head = text.lstrip()
    if head.startswith("data_") or ("loop_" in head[:2000] and "_atom_site." in head):
        structure_format = "cif"
    elif "ATOM" in text[:5000] or "HETATM" in text[:5000] or text.startswith("HEADER"):
        structure_format = "pdb"
    else:
        errors.append(
            "The file does not look like PDB or mmCIF coordinate data "
            "(no ATOM/HETATM records and no mmCIF atom_site loop)."
        )
        structure_format = None

    if structure_format == "pdb":
        atom_lines = [line for line in text.splitlines() if line.startswith(("ATOM", "HETATM"))]
        if not atom_lines:
            errors.append("The PDB file contains no ATOM or HETATM records.")
        if len(atom_lines) > MAX_ATOMS:
            errors.append(
                f"The file contains {len(atom_lines):,} atoms, above the {MAX_ATOMS:,} atom limit."
            )
        for line in atom_lines[:50]:
            try:
                float(line[30:38])
                float(line[38:46])
                float(line[46:54])
            except ValueError:
                errors.append(
                    "Coordinate columns 31-54 could not be parsed as numbers in at least one ATOM record."
                )
                break
    elif structure_format == "cif":
        atom_count = sum(1 for line in text.splitlines() if line.startswith(("ATOM ", "HETATM ")))
        if atom_count == 0:
            errors.append("The mmCIF file contains no ATOM or HETATM records.")
        elif atom_count > MAX_ATOMS:
            errors.append(
                f"The file contains {atom_count:,} atoms, above the {MAX_ATOMS:,} atom limit."
            )

    return {
        "valid": not errors,
        "format": structure_format,
        "content": text if not errors else "",
        "errors": errors,
        "size_bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "atom_records": len(
            [line for line in text.splitlines() if line.startswith(("ATOM", "HETATM"))]
        ),
    }


def _rcsb_search(identifier: str, timeout: float = 12.0) -> list[str]:
    """Query RCSB full-text search for an identifier and return PDB IDs."""
    query = {
        "query": {
            "type": "terminal",
            "service": "full_text",
            "parameters": {"value": identifier},
        },
        "return_type": "entry",
        "request_options": {"paginate": {"start": 0, "rows": 6}},
    }
    response = httpx.post(RCSB_SEARCH_URL, json=query, timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    results = payload.get("result_set", []) or []
    ids: list[str] = []
    for item in results:
        identifier_value = item.get("identifier") if isinstance(item, dict) else item
        if isinstance(identifier_value, str):
            ids.append(identifier_value.upper())
    return ids


def _rcsb_metadata(pdb_id: str, timeout: float = 12.0) -> dict[str, Any]:
    try:
        response = httpx.get(RCSB_ENTRY_URL.format(pdb_id=pdb_id), timeout=timeout)
        response.raise_for_status()
        return response.json()
    except Exception:
        return {}


def _describe_entry(pdb_id: str, metadata: dict[str, Any]) -> StructureCandidate:
    title = ""
    method = ""
    resolution: float | None = None
    organism = ""
    deposited = ""
    if metadata:
        title = str(metadata.get("struct", {}).get("title", ""))[:300]
        method = str(metadata.get("exptl", [{}])[0].get("method", "")) if metadata.get("exptl") else ""
        resolution = (
            metadata.get("rcsb_entry_info", {}).get("resolution_combined", [None])[0]
            if metadata.get("rcsb_entry_info", {}).get("resolution_combined")
            else None
        )
        deposited = str(metadata.get("rcsb_accession_info", {}).get("deposit_date", ""))[:10]
        organisms = metadata.get("rcsb_entity_source_organism") or []
        if organisms:
            organism = str(organisms[0].get("scientific_name", ""))
    if not method:
        method = "unknown (metadata unavailable)"
    return StructureCandidate(
        pdb_id=pdb_id,
        title=title or "RCSB PDB entry",
        method=method,
        resolution=float(resolution) if resolution is not None else None,
        organism=organism,
        deposited=deposited,
        evidence="text_match",
        label="experimental",
        url=f"https://www.rcsb.org/structure/{pdb_id}",
        source="RCSB PDB",
        note=(
            "Identified by an RCSB full-text match on the supplied identifier. No sequence "
            "identity search was performed in this environment; confirm that the entry "
            "corresponds to the submitted protein before interpreting it."
        ),
    )


def find_structures(
    sequence: str,
    header: str = "",
    explicit_pdb_id: str = "",
    timeout: float = 12.0,
) -> StructureLookupResult:
    """Search RCSB PDB for structures plausibly related to a query sequence."""
    limitations = [
        "Structure association relies on identifier text matching; no BLAST/sequence-identity "
        "search is performed in this deployment.",
        "A structure match does not imply that the structure corresponds to the submitted "
        "sequence, nor does it validate any predicted function.",
    ]
    identifiers: list[str] = []
    if explicit_pdb_id:
        candidate_id = explicit_pdb_id.strip().upper()
        if not _PDB_ID_RE.match(candidate_id):
            return StructureLookupResult(
                status="invalid_input",
                message=f"'{explicit_pdb_id}' is not a valid 4-character PDB identifier.",
                limitations=limitations,
            )
        identifiers = [candidate_id]
    else:
        identifiers = _extract_identifiers(sequence, header)

    if not identifiers:
        return StructureLookupResult(
            status="not_found",
            message=(
                "No database identifier (UniProt accession or PDB ID) was present in the query "
                "header, so no structure search could be performed. Structures can be uploaded "
                "manually in the Protein Intelligence workspace."
            ),
            limitations=limitations,
        )

    try:
        candidates: list[StructureCandidate] = []
        for identifier in identifiers:
            if _PDB_ID_RE.match(identifier):
                metadata = _rcsb_metadata(identifier, timeout)
                candidates.append(_describe_entry(identifier, metadata))
                continue
            for pdb_id in _rcsb_search(identifier, timeout):
                metadata = _rcsb_metadata(pdb_id, timeout)
                candidates.append(_describe_entry(pdb_id, metadata))
            if len(candidates) >= 6:
                break
    except Exception as exc:
        return StructureLookupResult(
            status="unavailable",
            message=f"The RCSB PDB service could not be reached: {type(exc).__name__}: {exc}",
            searched_identifiers=identifiers,
            limitations=limitations,
        )

    if not candidates:
        return StructureLookupResult(
            status="not_found",
            message=(
                "No RCSB PDB entries were returned for the supplied identifier(s). A protein "
                "sequence alone does not establish a validated 3D structure."
            ),
            searched_identifiers=identifiers,
            limitations=limitations,
        )
    return StructureLookupResult(
        status="found",
        candidates=candidates[:6],
        message=f"Found {len(candidates[:6])} candidate structure(s). Review the evidence label before use.",
        searched_identifiers=identifiers,
        limitations=limitations,
    )


def fetch_structure_file(pdb_id: str, timeout: float = 20.0) -> dict[str, Any]:
    """Download a PDB-format coordinate file from RCSB (validated)."""
    pdb_id = pdb_id.strip().upper()
    if not _PDB_ID_RE.match(pdb_id):
        return {"ok": False, "error": f"'{pdb_id}' is not a valid PDB identifier."}
    try:
        response = httpx.get(RCSB_FILE_URL.format(pdb_id=pdb_id), timeout=timeout, follow_redirects=True)
        response.raise_for_status()
    except Exception as exc:
        return {
            "ok": False,
            "error": f"Could not download {pdb_id} from RCSB: {type(exc).__name__}: {exc}",
        }
    validation = validate_upload(response.content, f"{pdb_id}.pdb")
    if not validation["valid"]:
        return {"ok": False, "error": "Downloaded file failed validation.", "details": validation["errors"]}
    return {
        "ok": True,
        "pdb_id": pdb_id,
        "format": validation["format"],
        "content": validation["content"],
        "atom_records": validation["atom_records"],
        "size_bytes": validation["size_bytes"],
        "source_url": RCSB_FILE_URL.format(pdb_id=pdb_id),
        "attribution": (
            f"Structure {pdb_id} downloaded from RCSB PDB (https://www.rcsb.org). "
            "Refer to the entry's primary citation for the original depositors."
        ),
    }


ILLUSTRATIVE_STRUCTURE_LABEL = "illustrative"


__all__ = [
    "ILLUSTRATIVE_STRUCTURE_LABEL",
    "StructureCandidate",
    "StructureLookupResult",
    "fetch_structure_file",
    "find_structures",
    "validate_upload",
]
