"""Part B in one command: from the tidy tables of a download to the statistics, the figures and the report.

    python -m gcf_portfolio.part_b --snapshot 2026-12-28

reads ``data/2026-12-28/`` (written by Part A) and writes into ``reports/2026-12-28/``

* ``PART_B_REPORT.md``    the findings in words and tables, written by the code
* ``part_b_*.csv``        every number behind the report
* ``figures/part_b_*.png``  three figures

With ``--check`` nothing is written: the statistics are worked out again and compared with the saved tables, which
shows on any machine that the saved results can be reproduced from the data.
"""
from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import build, figures, store, timing, timing_report

REPORT = "PART_B_REPORT.md"
TOLERANCE = 1e-5                          # relative; the tables are written with six significant digits


def result_tables(results: dict) -> dict:
    """The result tables as they are written, by file name."""
    f, ols = results["facts"], results["facts"].get("ols") or {}
    groups = pd.concat([results["groups"].assign(analysis=timing_report.MAIN),
                        results["start_groups"].assign(analysis=timing_report.START),
                        results["island_groups"].assign(analysis=timing_report.ISLAND)], ignore_index=True)
    groups.insert(0, "analysis", groups.pop("analysis"))
    facts = [("cutoff_day", np.nan, f"{f['cutoff']:%Y-%m-%d}"), ("download_day", np.nan, f"{f['downloaded']:%Y-%m-%d}")]
    facts += [(name, float(f[name]), "") for name in (
        "projects_in_download", "analysed", "paid", "waiting", "left_out", "single", "multi", "longest_wait_so_far",
        "tied_event_days", "mature", "started", "same_day_starts")]
    facts += [(f"log_days_model_{name}", float(value), "") for name, value in ols.items()]
    return {"part_b_population.csv": results["population"], "part_b_groups.csv": groups,
            "part_b_curves.csv": results["curves"], "part_b_tests.csv": results["tests"],
            "part_b_models.csv": results["models"], "part_b_sensitivity.csv": results["sensitivity"],
            "part_b_cut_days.csv": results["split_points"], "part_b_start_dates.csv": results["same_day"],
            "part_b_facts.csv": pd.DataFrame(facts, columns=["fact", "value", "text"])}


def _csv(frame: pd.DataFrame) -> str:
    return frame.to_csv(index=False, lineterminator="\n", float_format="%.6g", date_format="%Y-%m-%d")


def analyse(snapshot: str, data_root: Path, retrieved: str = None) -> dict:
    data_dir = Path(data_root) / snapshot
    for name in ("project_summary", "disbursements"):
        if not (data_dir / f"{name}.csv").is_file():
            raise FileNotFoundError(f"{data_dir / (name + '.csv')} does not exist. Run Part A for this snapshot first.")
    results = timing.analyse(store.read_table(data_dir, "project_summary"), store.read_table(data_dir, "disbursements"),
                             build.snapshot_date(snapshot, retrieved))
    results["titles"] = timing_report.figure_titles(results)
    return results


def run(snapshot: str, data_root: Path, reports_root: Path, retrieved: str = None) -> dict:
    """Analyse one snapshot and write the tables, the figures and the report."""
    results = analyse(snapshot, data_root, retrieved)
    reports_dir = Path(reports_root) / snapshot
    reports_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in result_tables(results).items():
        (reports_dir / name).write_text(_csv(frame), encoding="utf-8")
    titles, f = results["titles"], results["facts"]
    figures.first_payment_curves(results["curves"], results["frame"], f["cutoff"],
                                 reports_dir / timing_report.FIGURES["curves"], titles["curves"])
    figures.medians_by_period(results["groups"], reports_dir / timing_report.FIGURES["medians"], titles["medians"])
    if len(results["models"][results["models"]["model"] == "Adjusted, cut at one year"]):
        figures.hazard_ratios(results["models"], "Adjusted, cut at one year",
                              reports_dir / timing_report.FIGURES["ratios"], titles["ratios"])
    (reports_dir / REPORT).write_text(timing_report.render(snapshot, results), encoding="utf-8")
    results["reports_dir"] = reports_dir
    return results


def check(snapshot: str, data_root: Path, reports_root: Path, retrieved: str = None) -> list:
    """Work the statistics out again and compare them with the saved tables. Returns the differences found."""
    results = analyse(snapshot, data_root, retrieved)
    reports_dir, problems, compared = Path(reports_root) / snapshot, [], 0
    for name, frame in result_tables(results).items():
        path = reports_dir / name
        if not path.is_file():
            problems.append(f"{name}: the saved table is missing")
            continue
        saved = pd.read_csv(path, keep_default_na=False, na_values=[""])
        fresh = pd.read_csv(io.StringIO(_csv(frame)), keep_default_na=False, na_values=[""])
        if list(saved.columns) != list(fresh.columns) or len(saved) != len(fresh):
            problems.append(f"{name}: {saved.shape[0]} rows and {saved.shape[1]} columns saved, "
                            f"{fresh.shape[0]} and {fresh.shape[1]} now")
            continue
        for column in saved.columns:
            old, new = saved[column], fresh[column]
            if pd.api.types.is_numeric_dtype(old) and pd.api.types.is_numeric_dtype(new):
                same = np.isclose(old.to_numpy(dtype=float), new.to_numpy(dtype=float), rtol=TOLERANCE, atol=1e-9,
                                  equal_nan=True)
            else:
                same = (old.astype("string").fillna("") == new.astype("string").fillna("")).to_numpy()
            compared += len(same)
            problems += [f"{name}, row {row + 2}, {column}: saved {old.iloc[row]!r}, now {new.iloc[row]!r}"
                         for row in np.flatnonzero(~same)]
    results["compared"] = compared
    return problems, results


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gcf_portfolio.part_b",
                                     description="Statistics on the time from Board approval to first payment.")
    parser.add_argument("--snapshot", required=True, help="name of the snapshot folder, normally YYYY-MM-DD")
    parser.add_argument("--data", default="data", help="folder with the tidy tables of Part A (default: data)")
    parser.add_argument("--reports", default="reports", help="where the results go (default: reports)")
    parser.add_argument("--retrieved", default=None,
                        help="day of the download as YYYY-MM-DD, if the snapshot folder is not named after it")
    parser.add_argument("--check", action="store_true",
                        help="write nothing; work the statistics out again and compare them with the saved tables")
    args = parser.parse_args(argv)
    try:
        if args.check:
            problems, results = check(args.snapshot, Path(args.data), Path(args.reports), args.retrieved)
        else:
            problems, results = [], run(args.snapshot, Path(args.data), Path(args.reports), args.retrieved)
    except (FileNotFoundError, ValueError, KeyError) as problem:
        print(f"Part B stopped: {problem}", file=sys.stderr)
        return 2
    f = results["facts"]
    print(f"Part B, snapshot {args.snapshot}")
    print(f"  {f['analysed']} projects: {f['paid']} with a first payment, {f['waiting']} still waiting on "
          f"{f['cutoff']:%Y-%m-%d}")
    if args.check:
        if problems:
            print(f"  {len(problems)} values differ from the saved tables:")
            for line in problems[:20]:
                print(f"    {line}")
            return 1
        print(f"  check passed: {results['compared']} saved values worked out again, all agree")
        return 0
    print(f"  report: {results['reports_dir'] / REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
