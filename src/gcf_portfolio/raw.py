"""Reading the raw downloads without changing them.

The raw files are never edited. Every run records each file's size and SHA-256 so that a result can be tied to the
exact download it came from.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

PROJECTS_FILE = "gcf_projects_api.json"

# Keys every project record of the public API carried when the project was designed (28 December 2026).
EXPECTED_PROJECT_KEYS = {
    "ApprovedRef", "ProjectsID", "ProjectName", "ProjectURL", "BoardMeeting", "ApprovalDate", "DateImplementationStart",
    "DateClosing", "DateCompletion", "DateCancelled", "StartDate", "EndDate", "DurationMonths", "Status", "Theme",
    "Sector", "Size", "RiskCategory", "TotalGCFFunding", "TotalCoFinancing", "TotalValue", "DirectBeneficiaries",
    "IndirectBeneficiaries", "LifeTimeCO2", "Countries", "Entities", "Funding", "Disbursements", "ResultAreas",
}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def manifest(raw_dir: Path) -> pd.DataFrame:
    """One row per raw file: name, size in bytes and SHA-256. Notes and hidden files are left out."""
    rows = []
    for path in sorted(Path(raw_dir).iterdir()):
        if path.is_file() and not path.name.startswith(".") and path.suffix.lower() in {".json", ".xlsx", ".csv"}:
            rows.append({"file": path.name, "bytes": path.stat().st_size, "sha256": sha256_of(path)})
    return pd.DataFrame(rows, columns=["file", "bytes", "sha256"])


def load_projects(path: Path) -> list[dict]:
    """Load the funded-activities file saved from https://api.gcfund.org/v1/projects.

    Raises ValueError when the file is not a list of project records, and reports keys that have appeared or
    disappeared since the project was designed, so that a change in the source is noticed instead of ignored.
    """
    with open(path, encoding="utf-8") as handle:
        records = json.load(handle)
    if not isinstance(records, list) or not records or not all(isinstance(r, dict) for r in records):
        raise ValueError(f"{path} is not a list of project records")
    if not all("ApprovedRef" in r for r in records):
        raise ValueError(f"{path}: at least one record has no ApprovedRef")
    return records


def key_changes(records: list[dict]) -> dict[str, list[str]]:
    """Keys seen in the file but not expected, and expected keys missing from at least one record."""
    seen: set[str] = set()
    missing: set[str] = set()
    for record in records:
        seen |= set(record)
        missing |= EXPECTED_PROJECT_KEYS - set(record)
    return {"new_keys": sorted(seen - EXPECTED_PROJECT_KEYS), "missing_keys": sorted(missing)}
