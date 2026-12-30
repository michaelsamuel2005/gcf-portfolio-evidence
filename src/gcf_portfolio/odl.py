"""Reading the four exports of the Open Data Library (https://data.greenclimate.fund/public).

Each "Export as .xlsx" button gives one sheet in which every value is text: numbers, TRUE/FALSE and dates such as
"1 May 2015". These readers give each column a proper type and list the values that could not be read. They stop
with an error when the columns of an export change, so that a change in the source is noticed.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from .tidy import ISSUE_COLUMNS, stack_issues

EXPORT_KINDS = ("projects", "readiness", "entities", "countries")

FUNDED_ACTIVITY_COLUMNS = {
    "Ref #": "ref", "Modality": "modality", "Project Name": "project_name", "Entity": "entity_acronym",
    "Countries": "countries", "BM": "board_meeting", "Sector": "sector", "Theme": "theme", "Project Size": "size",
    "ESS Category": "ess_category", "FA Financing": "gcf_funding",
}
READINESS_COLUMNS = {
    "Ref #": "ref", "Activity": "activity", "Project Title": "title", "Country": "country",
    "Delivery Partner": "delivery_partner", "Region": "region_code", "SIDS": "sids", "LDCs": "ldc", "NAP": "nap",
    "Status": "status", "Approved Date": "approved_date", "Financing": "financing",
}
ENTITY_COLUMNS = {
    "Entity": "entity_acronym", "Name": "entity_name", "Country": "country", "DAE": "dae", "Type": "entity_type",
    "Stage": "stage", "BM": "board_meeting", "Size": "size", "Sector": "sector", "# Approved": "n_approved",
    "FA Financing": "gcf_funding",
}
COUNTRY_COLUMNS = {
    "ISO3": "iso3", "Country Name": "country", "Region": "region", "SIDS": "sids", "LDCs": "ldc",
    "# RP": "n_readiness", "# FA": "n_funded_activities", "RP Financing $": "readiness_financing",
    "FA Financing $": "gcf_funding",
}
READINESS_COUNTRY_COLUMNS = ["row", "ref", "country", "iso3", "n_countries_in_row", "row_financing"]


def find_export(raw_dir: Path, kind: str) -> Path:
    """The export file of one database. The download name ends in a number that grows with time; the newest wins."""
    matches = sorted(Path(raw_dir).glob(f"ODL-Export-{kind}-*.xlsx"))
    if not matches:
        raise FileNotFoundError(f"no ODL-Export-{kind}-*.xlsx in {raw_dir}")
    return matches[-1]


def export_time(path: Path):
    """When an export was made, read from the 13-digit number in its name (milliseconds, UTC). None if absent."""
    found = re.search(r"-(\d{13})\.xlsx$", Path(path).name)
    return pd.to_datetime(int(found.group(1)), unit="ms", utc=True) if found else None


def _read(path: Path, columns: dict) -> pd.DataFrame:
    frame = pd.read_excel(path, dtype=str, engine="openpyxl")
    missing = [c for c in columns if c not in frame.columns]
    extra = [c for c in frame.columns if c not in columns]
    if missing or extra:
        raise ValueError(f"{Path(path).name}: the columns have changed. Missing {missing}, new {extra}")
    frame = frame.rename(columns=columns)[list(columns.values())]
    for name in frame.columns:                        # spaces around a value do not make it a different value
        frame[name] = frame[name].astype("string").str.strip()
    frame.insert(0, "row", range(2, len(frame) + 2))  # the row number in the spreadsheet, as a stable key
    return frame


def _note(issues: list, table: str, frame: pd.DataFrame, name: str, raw: pd.Series, parsed: pd.Series) -> None:
    bad = (raw.notna() & (raw != "") & parsed.isna()).fillna(False).astype(bool)
    issues.append(pd.DataFrame({"table": table, "ref": ("row " + frame.loc[bad, "row"].astype(str)).to_numpy(),
                                "field": name, "raw_value": raw[bad].to_numpy()}, columns=ISSUE_COLUMNS))


def _number(frame: pd.DataFrame, name: str, table: str, issues: list) -> None:
    raw = frame[name]
    frame[name] = pd.to_numeric(raw, errors="coerce")
    _note(issues, table, frame, name, raw, frame[name])


def _yes_no(frame: pd.DataFrame, name: str, table: str, issues: list) -> None:
    raw = frame[name]
    frame[name] = raw.str.upper().map({"TRUE": True, "FALSE": False}).astype("boolean")
    _note(issues, table, frame, name, raw, frame[name])


def _count_names(cells: pd.Series) -> pd.Series:
    return cells.str.split(",").map(lambda parts: len(parts) if isinstance(parts, list) else 0)


def read_dates(values: pd.Series) -> pd.Series:
    """Dates written as '1 May 2015'. The source writes September as 'Sept' and every other month in three letters."""
    cleaned = values.astype("string").str.replace(r"\bSept\b", "Sep", regex=True)
    return pd.to_datetime(cleaned, format="%d %b %Y", errors="coerce")


def funded_activities(path: Path):
    issues: list = []
    frame = _read(path, FUNDED_ACTIVITY_COLUMNS)
    _number(frame, "gcf_funding", "odl_funded_activities", issues)
    frame["n_countries"] = _count_names(frame["countries"])
    return frame, stack_issues(issues)


def readiness(path: Path):
    issues: list = []
    frame = _read(path, READINESS_COLUMNS)
    for name in ("sids", "ldc", "nap"):
        _yes_no(frame, name, "readiness", issues)
    _number(frame, "financing", "readiness", issues)
    raw = frame["approved_date"]
    frame["approved_date"] = read_dates(raw)
    _note(issues, "readiness", frame, "approved_date", raw, frame["approved_date"])
    frame["approved_date_format"] = raw.str.replace(r"\d+", "#", regex=True)
    frame["n_countries"] = _count_names(frame["country"])
    frame["approved_year"] = frame["approved_date"].dt.year.astype("Int64")
    return frame, stack_issues(issues)


def accredited_entities(path: Path):
    issues: list = []
    frame = _read(path, ENTITY_COLUMNS)
    _yes_no(frame, "dae", "accredited_entities", issues)
    _number(frame, "n_approved", "accredited_entities", issues)
    _number(frame, "gcf_funding", "accredited_entities", issues)
    return frame, stack_issues(issues)


def countries(path: Path):
    issues: list = []
    frame = _read(path, COUNTRY_COLUMNS)
    for name in ("sids", "ldc"):
        _yes_no(frame, name, "countries", issues)
    for name in ("n_readiness", "n_funded_activities", "readiness_financing", "gcf_funding"):
        _number(frame, name, "countries", issues)
    return frame, stack_issues(issues)


def split_countries(cell, known) -> list:
    """The country names in one cell. Names are separated by commas, and a name may itself contain a comma, so the
    longest run of parts that is a known country name is taken first. An unknown name is kept as it is written."""
    if cell is None or pd.isna(cell):
        return []
    parts = [part.strip() for part in str(cell).split(",") if part.strip()]
    names, start = [], 0
    while start < len(parts):
        for end in range(len(parts), start, -1):
            candidate = ", ".join(parts[start:end])
            if candidate in known or end == start + 1:
                names.append(candidate)
                start = end
                break
    return names


def readiness_countries(grants: pd.DataFrame, country_list: pd.DataFrame) -> pd.DataFrame:
    """One row per Readiness row and country named in it, with the country code where the name is in the list."""
    codes = dict(zip(country_list["country"], country_list["iso3"]))
    rows = []
    for row, ref, cell, financing in zip(grants["row"], grants["ref"], grants["country"], grants["financing"]):
        names = split_countries(cell, codes)
        for name in names:
            rows.append({"row": row, "ref": ref, "country": name, "iso3": codes.get(name),
                         "n_countries_in_row": len(names), "row_financing": financing})
    return pd.DataFrame(rows, columns=READINESS_COUNTRY_COLUMNS)


def read_all(raw_dir: Path) -> dict:
    """The four export tables with proper types, the Readiness rows split by country, and the unreadable values."""
    listed, listed_issues = funded_activities(find_export(raw_dir, "projects"))
    grants, grant_issues = readiness(find_export(raw_dir, "readiness"))
    entities, entity_issues = accredited_entities(find_export(raw_dir, "entities"))
    country_list, country_issues = countries(find_export(raw_dir, "countries"))
    by_country = readiness_countries(grants, country_list)
    # count the countries of a row from the names that were recognised, so a name with a comma counts once
    grants["n_countries"] = grants["row"].map(by_country.groupby("row").size()).fillna(0).astype("int64")
    return {
        "odl_funded_activities": listed,
        "readiness": grants,
        "readiness_countries": by_country,
        "accredited_entities": entities,
        "countries": country_list,
        "odl_parse_issues": stack_issues([listed_issues, grant_issues, entity_issues, country_issues]),
    }
