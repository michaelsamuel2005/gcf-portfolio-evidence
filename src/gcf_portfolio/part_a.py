"""Part A in one command: from the five raw files of a download to tidy tables, metadata and a report.

    python -m gcf_portfolio.part_a --snapshot 2026-12-28

reads ``data_raw/2026-12-28/`` and writes

* ``data/2026-12-28/``     one CSV file per tidy table
* ``reports/2026-12-28/``  the report, the checks and their flags, completeness, the comparison of the lists
* ``metadata/``            the data dictionary, the table catalogue and the list of checks
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from . import build, dictionary, odl, raw, reconcile, report, rules, store


def raw_files(raw_dir: Path) -> pd.DataFrame:
    """The raw files with size, SHA-256 and, for the exports, the time the export was made."""
    files = raw.manifest(raw_dir)
    times = [odl.export_time(raw_dir / name) for name in files["file"]]
    files["exported_utc"] = [None if when is None else when.strftime("%Y-%m-%d %H:%M:%S") for when in times]
    return files


def _save(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, date_format="%Y-%m-%d", lineterminator="\n", encoding="utf-8")


def write_metadata(metadata_dir: Path) -> None:
    """The data dictionary, the table catalogue and the list of checks. They depend on the code, not on the data."""
    _save(dictionary.data_dictionary(), Path(metadata_dir) / "data_dictionary.csv")
    _save(dictionary.table_catalogue(), Path(metadata_dir) / "tables.csv")
    _save(rules.catalogue(), Path(metadata_dir) / "validation_rules.csv")


def run(snapshot: str, raw_root: Path, data_root: Path, reports_root: Path, metadata_dir: Path,
        retrieved: str = None) -> dict:
    """Build, check and write everything for one snapshot. Returns the main results for the caller to print."""
    raw_dir = Path(raw_root) / snapshot
    downloaded = build.snapshot_date(snapshot, retrieved)
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"{raw_dir} does not exist. docs/DATA_SOURCES.md says how to download the five files.")
    files = raw_files(raw_dir)
    key_changes = raw.key_changes(raw.load_projects(raw_dir / raw.PROJECTS_FILE))
    tables = build.build(raw_dir)
    summary, flags = rules.run(tables, downloaded)
    comparison = reconcile.compare_sources(tables)

    data_dir, reports_dir = Path(data_root) / snapshot, Path(reports_root) / snapshot
    store.write_tables(tables, data_dir)
    _save(files, reports_dir / "raw_files.csv")
    _save(summary, reports_dir / "validation_summary.csv")
    _save(flags, reports_dir / "validation_flags.csv")
    _save(report.completeness(tables), reports_dir / "completeness.csv")
    _save(comparison, reports_dir / "source_reconciliation.csv")
    text = report.render(snapshot, downloaded, files, key_changes, tables, comparison, summary, flags)
    (reports_dir / "PART_A_REPORT.md").write_text(text, encoding="utf-8")
    write_metadata(metadata_dir)
    return {"tables": tables, "summary": summary, "flags": flags, "data_dir": data_dir, "reports_dir": reports_dir}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gcf_portfolio.part_a",
                                     description="Build the tidy tables, the metadata and the report for one download.")
    parser.add_argument("--snapshot", required=True,
                        help="name of the download folder under --raw, normally the day of the download as YYYY-MM-DD")
    parser.add_argument("--raw", default="data_raw", help="folder that holds the snapshot folders (default: data_raw)")
    parser.add_argument("--data", default="data", help="where the tidy tables go (default: data)")
    parser.add_argument("--reports", default="reports", help="where the reports go (default: reports)")
    parser.add_argument("--metadata", default="metadata", help="where the data dictionary goes (default: metadata)")
    parser.add_argument("--retrieved", default=None,
                        help="day of the download as YYYY-MM-DD, if the snapshot folder is not named after it")
    args = parser.parse_args(argv)
    try:
        result = run(args.snapshot, Path(args.raw), Path(args.data), Path(args.reports), Path(args.metadata),
                     args.retrieved)
    except (FileNotFoundError, ValueError, KeyError) as problem:
        print(f"Part A stopped: {problem}", file=sys.stderr)
        return 2
    summary = result["summary"]
    print(f"Part A, snapshot {args.snapshot}")
    print(f"  {len(result['tables'])} tables written to {result['data_dir']}")
    print(f"  {len(summary)} checks: {int((summary['flagged'] > 0).sum())} flagged at least one item "
          f"({int(summary['flagged'].sum())} flags in all)")
    print(f"  report: {result['reports_dir'] / 'PART_A_REPORT.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
