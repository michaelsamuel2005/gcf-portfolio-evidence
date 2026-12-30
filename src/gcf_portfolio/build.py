"""From a folder of raw downloads to the full set of tidy tables."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import odl, raw, tidy
from .dictionary import conform


def build(raw_dir: Path) -> dict:
    """Read the five files of one download and return every tidy table in the types of the data dictionary."""
    raw_dir = Path(raw_dir)
    records = raw.load_projects(raw_dir / raw.PROJECTS_FILE)
    tables = tidy.build_tables(records)
    library = odl.read_all(raw_dir)
    tables["parse_issues"] = tidy.stack_issues([tables["parse_issues"], library.pop("odl_parse_issues")])
    tables.update(library)
    listed = set(tables["odl_funded_activities"]["ref"].dropna())
    tables["project_summary"]["in_open_data_library"] = tables["project_summary"]["ref"].isin(listed)
    return conform(tables, strict=True)


def snapshot_date(snapshot: str, retrieved: str = None) -> pd.Timestamp:
    """The day the files were downloaded: ``retrieved`` if given, otherwise the snapshot name read as a date."""
    text = retrieved or snapshot
    try:
        return pd.Timestamp(pd.to_datetime(text, format="%Y-%m-%d"))
    except (ValueError, TypeError):
        raise ValueError(f"{text!r} is not a date written as YYYY-MM-DD. Name the snapshot folder after the day "
                         "of the download, or pass --retrieved.") from None
