"""What changed between two downloads.

The sources are updated continuously, so the same commands run a week later give different tables. This module
compares the per-project summary of two snapshots and lists the projects that were added or removed and the
tracked values that changed.

    python -m gcf_portfolio.changes --old data/2026-12-28 --new data/2027-01-02
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from .store import read_table

# US dollar equivalents of euro amounts move with the exchange rate, so the amounts tracked here will show small
# changes for euro projects even when nothing else has changed.
TRACKED = ["status", "board_meeting", "theme", "sector", "size", "risk_category", "entity_acronym", "n_countries",
           "gcf_funding", "cofinancing", "total_value", "approval_date", "implementation_start", "completion_date",
           "cancelled_date", "n_funding_lines", "n_disbursements", "first_disbursement", "last_disbursement",
           "disbursed_usd_eq", "in_open_data_library"]
COLUMNS = ["ref", "change", "field", "old", "new"]
AMOUNT_TOLERANCE = 0.5   # half a US dollar


def _text(value) -> str:
    if pd.isna(value):
        return ""
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, float):
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return str(value)


def compare(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """Rows of change between two project_summary tables: projects added, projects removed, values changed."""
    old = old.drop_duplicates("ref").set_index("ref")
    new = new.drop_duplicates("ref").set_index("ref")
    rows = []
    for ref in new.index.difference(old.index):
        rows.append({"ref": ref, "change": "added", "field": "status", "old": "", "new": _text(new.at[ref, "status"])})
    for ref in old.index.difference(new.index):
        rows.append({"ref": ref, "change": "removed", "field": "status", "old": _text(old.at[ref, "status"]), "new": ""})
    shared = old.index.intersection(new.index)
    for field in TRACKED:
        if field not in old.columns or field not in new.columns:
            continue
        before, after = old.loc[shared, field], new.loc[shared, field]
        if str(before.dtype) == "float64":
            same = (before - after).abs() <= AMOUNT_TOLERANCE
        else:
            same = before == after
        # two missing values are the same; one missing value is a change
        differs = ~(same.fillna(False).astype(bool) | (before.isna() & after.isna()))
        for ref in shared[differs.to_numpy()]:
            rows.append({"ref": ref, "change": "changed", "field": field, "old": _text(before[ref]),
                         "new": _text(after[ref])})
    result = pd.DataFrame(rows, columns=COLUMNS)
    return result.sort_values(["ref", "change", "field"], kind="stable").reset_index(drop=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gcf_portfolio.changes",
                                     description="List what changed between two Part A snapshots.")
    parser.add_argument("--old", required=True, help="folder of the earlier tidy tables, for example data/2026-12-28")
    parser.add_argument("--new", required=True, help="folder of the later tidy tables")
    parser.add_argument("--out", default=None, help="CSV file to write (default: reports/changes_<old>_to_<new>.csv)")
    args = parser.parse_args(argv)
    try:
        changes = compare(read_table(args.old, "project_summary"), read_table(args.new, "project_summary"))
    except FileNotFoundError as problem:
        print(f"Comparison stopped: {problem}", file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else Path("reports") / f"changes_{Path(args.old).name}_to_{Path(args.new).name}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    changes.to_csv(out, index=False, lineterminator="\n", encoding="utf-8")
    counts = changes["change"].value_counts()
    print(f"{Path(args.old).name} to {Path(args.new).name}: {int(counts.get('added', 0))} projects added, "
          f"{int(counts.get('removed', 0))} removed, {int(counts.get('changed', 0))} values changed "
          f"in {changes.loc[changes['change'] == 'changed', 'ref'].nunique()} projects")
    print(f"written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
