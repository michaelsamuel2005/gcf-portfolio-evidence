"""Part C: comparing extracted values with the published ones, and counting.

One row per document and field says what was extracted, what GCF publishes and how the two compare. A value that
differs from the published one is not called wrong: the published value may have changed since the proposal was
approved. Such rows go to a list for a person to check against the document.
"""
from __future__ import annotations

import pandas as pd

from . import fields

OUTCOMES = ["agrees", "both none", "differs", "missing", "extra"]


def compare(system: str, extracted: dict, published: dict, sets: dict, lookup: dict, run: int = 0) -> pd.DataFrame:
    """``extracted``: ref -> field -> {"value", "page", ...}. Returns one row per document and field."""
    rows = []
    for ref in sorted(extracted):
        for name in fields.NAMES:
            item = extracted[ref].get(name) or {}
            value = fields.normalise(name, item.get("value"), lookup)
            expected = published[ref][name]
            rows.append({"system": system, "run": run, "ref": ref, "set": sets[ref], "field": name,
                         "extracted": fields.show(name, value), "published": fields.show(name, expected),
                         "outcome": fields.outcome(name, value, expected), "page": item.get("page"),
                         "grounded": item.get("grounded")})
    return pd.DataFrame(rows, columns=["system", "run", "ref", "set", "field", "extracted", "published", "outcome",
                                       "page", "grounded"])


def summarise(rows: pd.DataFrame, by: list) -> pd.DataFrame:
    """Counts of each outcome and the share that agrees (agrees or both none) for each group."""
    if rows.empty:
        return pd.DataFrame(columns=by + ["pairs"] + OUTCOMES + ["agreement"])
    counts = rows.groupby(by + ["outcome"], sort=False).size().unstack("outcome", fill_value=0)
    counts = counts.reindex(columns=OUTCOMES, fill_value=0)
    counts.insert(0, "pairs", counts.sum(axis=1))
    counts["agreement"] = (counts["agrees"] + counts["both none"]) / counts["pairs"]
    return counts.reset_index()
