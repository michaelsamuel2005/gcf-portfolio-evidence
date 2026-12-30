"""Choosing the projects whose funding proposals are read in Part C.

    python -m gcf_portfolio.sample --snapshot 2026-12-28 --check metadata/part_c_documents.csv

The sample is fixed by rule, not by hand: the same tables and the same seed always give the same projects, on any
machine. Projects are grouped by approval period and by approval modality (FP or SAP), each group gets its share
of the sample, and within a group the projects are taken in the order of a hash of the seed and the reference.
Part of the sample is held back: nothing is tuned on those documents, and the final scores are reported on them.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import sys
from pathlib import Path

import pandas as pd

from .store import read_table

ELIGIBLE_STATUS = {"Approved", "Under Implementation", "Completed"}
PERIODS = [(2018, "2015-2018"), (2021, "2019-2021"), (2024, "2022-2024")]   # last year of each period
LATEST_PERIOD = "2025 on"
COLUMNS = ["ref", "project_name", "approval_year", "period", "modality", "theme", "sector", "size", "n_countries",
           "entity_acronym", "status", "set", "project_url"]


def period_of(year) -> str:
    for last_year, label in PERIODS:
        if year <= last_year:
            return label
    return LATEST_PERIOD


def _rank(seed: str, purpose: str, ref: str) -> str:
    """A fixed pseudo-random position for a project. It depends only on the seed, the purpose and the reference."""
    return hashlib.sha256(f"{seed}|{purpose}|{ref}".encode("utf-8")).hexdigest()


def eligible(summary: pd.DataFrame) -> pd.DataFrame:
    """Projects that are in both published lists, have an approval year and are not lapsed or discontinued."""
    keep = (summary["in_open_data_library"] & summary["status"].isin(ELIGIBLE_STATUS)
            & summary["approval_year"].notna()).fillna(False).astype(bool)
    chosen = summary[keep].drop_duplicates("ref").copy()
    chosen["period"] = chosen["approval_year"].map(period_of)
    chosen["modality"] = chosen["ref_prefix"]
    return chosen


def allocate(sizes: dict, n: int) -> dict:
    """Share ``n`` places between groups in proportion to their size (largest-remainder method).

    Every group gets at least one place when there are enough places, and never more places than it has members.
    """
    total = sum(sizes.values())
    if n > total:
        raise ValueError(f"cannot choose {n} from {total}")
    groups = sorted(sizes)
    quota = {g: n * sizes[g] / total for g in groups}
    floor = 1 if n >= len(groups) else 0
    places = {g: min(sizes[g], max(floor, math.floor(quota[g]))) for g in groups}
    while sum(places.values()) < n:      # hand out the remaining places to the largest remainders
        g = max((g for g in groups if places[g] < sizes[g]), key=lambda g: (quota[g] - places[g], g))
        places[g] += 1
    while sum(places.values()) > n:      # take back from the groups that are furthest above their quota
        g = max((g for g in groups if places[g] > floor), key=lambda g: (places[g] - quota[g], g))
        places[g] -= 1
    return places


def choose(summary: pd.DataFrame, n: int = 40, held_back: int = 10, seed: str = "gcf-part-c") -> pd.DataFrame:
    """The Part C sample: ``n`` projects, of which ``held_back`` are set aside for the final scores."""
    pool = eligible(summary)
    pool["group"] = pool["period"] + " / " + pool["modality"].fillna("?")
    places = allocate(pool.groupby("group").size().to_dict(), n)
    picked = []
    for group, members in pool.groupby("group"):
        order = sorted(members["ref"], key=lambda ref: _rank(seed, "sample", ref))
        picked += order[:places[group]]
    sample = pool[pool["ref"].isin(picked)].copy()
    aside = set(sorted(picked, key=lambda ref: _rank(seed, "held back", ref))[:held_back])
    sample["set"] = sample["ref"].map(lambda ref: "held back" if ref in aside else "development")
    return sample.sort_values("ref")[COLUMNS].reset_index(drop=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gcf_portfolio.sample",
                                     description="Choose the Part C sample from the tidy tables of one download.")
    parser.add_argument("--snapshot", required=True, help="folder of the tidy tables under --data, for example 2026-12-28")
    parser.add_argument("--data", default="data", help="where the tidy tables are (default: data)")
    parser.add_argument("--reports", default="reports", help="where the sample is written (default: reports)")
    parser.add_argument("--n", type=int, default=40, help="number of projects (default: 40)")
    parser.add_argument("--held-back", type=int, default=10, help="how many of them are held back (default: 10)")
    parser.add_argument("--check", default=None, help="a list of documents whose projects must be exactly the sample")
    args = parser.parse_args(argv)
    try:
        chosen = choose(read_table(Path(args.data) / args.snapshot, "project_summary"), args.n, args.held_back)
    except (FileNotFoundError, ValueError) as problem:
        print(f"Sampling stopped: {problem}", file=sys.stderr)
        return 2
    out = Path(args.reports) / args.snapshot / "part_c_sample.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    chosen.to_csv(out, index=False, lineterminator="\n", encoding="utf-8")
    print(f"{len(chosen)} projects chosen, {int((chosen['set'] == 'held back').sum())} of them held back; written to {out}")
    if args.check:
        listed = pd.read_csv(args.check)
        same = sorted(zip(listed["ref"], listed["set"])) == sorted(zip(chosen["ref"], chosen["set"]))
        print(f"{args.check} " + ("lists exactly these projects" if same else "DOES NOT list exactly these projects"))
        return 0 if same else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
