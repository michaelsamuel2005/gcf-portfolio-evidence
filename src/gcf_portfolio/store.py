"""Saving the tidy tables as CSV files and reading them back with the same types.

CSV keeps no types, so the reader casts every column to the type the data dictionary declares. A test checks that
a table written and read back is identical to the original.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .dictionary import TABLES


def write_tables(tables: dict, folder: Path) -> list:
    """Write one CSV file per table. Dates are written as YYYY-MM-DD and missing values as empty cells."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for name, frame in tables.items():
        path = folder / f"{name}.csv"
        frame.to_csv(path, index=False, date_format="%Y-%m-%d", lineterminator="\n", encoding="utf-8")
        written.append(path)
    return written


def read_table(folder: Path, name: str) -> pd.DataFrame:
    """Read one table back. Only an empty cell is treated as missing, so texts such as 'NA' or 'n/a' survive."""
    columns = TABLES[name].columns
    frame = pd.read_csv(Path(folder) / f"{name}.csv", dtype=str, keep_default_na=False, na_values=[""],
                        encoding="utf-8")
    unknown = [c for c in frame.columns if c not in columns]
    if unknown:
        raise KeyError(f"{name}.csv has columns that are not in the data dictionary: {unknown}")
    for column in frame.columns:
        kind = columns[column].type
        text = frame[column].astype("string")
        if kind == "text":
            frame[column] = text
        elif kind == "integer":
            frame[column] = pd.to_numeric(text).astype("Int64")
        elif kind == "number":
            frame[column] = pd.to_numeric(text).astype("float64")
        elif kind == "date":
            frame[column] = pd.to_datetime(text, format="%Y-%m-%d").astype("datetime64[ns]")
        else:
            frame[column] = text.map({"True": True, "False": False}).astype("boolean")
    return frame


def read_tables(folder: Path) -> dict:
    """Every table of the data dictionary that has a CSV file in ``folder``."""
    return {name: read_table(folder, name) for name in TABLES if (Path(folder) / f"{name}.csv").exists()}
