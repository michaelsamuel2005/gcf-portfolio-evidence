"""A made-up portfolio for the Part B tests: several hundred invented projects with a planted pattern.

Nothing here is GCF data. No random-number generator is used: every value comes from a hash of the project's
position, so the made-up portfolio is the same on every machine and with every version of every library.

With ``gap=True`` the invented projects in more than one country are never paid in their first 250 days and are
paid faster than the others after that. Invented private-sector projects always wait 1.6 times as long. With
``confounded=True`` the projects in more than one country are also more often private, so that a comparison that
ignores sector sees a difference that sector explains. A test can then check that the analysis finds what was
planted and nothing else.
"""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

from gcf_portfolio import dictionary

CUTOFF = pd.Timestamp("2026-12-17")
RISKS = ["Category A", "Category B", "Category C", "Intermediation 1", "Intermediation 2", "Intermediation 3"]


def spread(k: int, n: int) -> np.ndarray:
    """n numbers between 0 and 1 that behave like independent random draws but never change: each is the start
    of the SHA-256 hash of the sequence number ``k`` and the position. Sequences with different ``k`` are
    unrelated to each other."""
    return np.array([int(hashlib.sha256(f"{k}|{i}".encode("ascii")).hexdigest()[:13], 16) / 16 ** 13
                     for i in range(n)])


def pick(k: int, n: int, values: list, shares: list) -> np.ndarray:
    """One of ``values`` for each project, in the given shares."""
    return np.array(values, dtype=object)[np.searchsorted(np.cumsum(shares), spread(k, n), side="right")]


def portfolio(n: int = 600, gap: bool = True, confounded: bool = True) -> tuple:
    """Returns (project_summary, disbursements) with the columns and types Part B reads."""
    approval = pd.Series(np.datetime64("2016-01-01") + np.floor(spread(0, n) * 3900).astype("timedelta64[D]"))
    multi = spread(1, n) < 0.3
    private = spread(2, n) < (np.where(multi, 0.5, 0.15) if confounded else 0.2)
    unit_wait = -np.log(1 - spread(3, n))                       # spread like an exponential waiting time
    wait = np.where(multi & gap, 250 + 220 * unit_wait, 20 + 400 * unit_wait)
    wait = np.ceil(wait * np.where(private, 1.6, 1.0)).astype(int)
    payment = approval + pd.to_timedelta(wait, unit="D")
    paid = (payment <= CUTOFF).to_numpy()
    lapsed = ~paid & (spread(4, n) < 0.15)
    dropped = ~paid & ~lapsed & (spread(5, n) < 0.10)
    status = np.where(lapsed, "Lapsed", np.where(dropped, "Discontinued",
                      np.where(paid | (spread(6, n) < 0.5), "Under Implementation", "Approved")))
    started = np.isin(status, ["Under Implementation", "Discontinued"])
    start = approval + pd.to_timedelta(np.where(spread(7, n) < 0.25, 0, np.minimum(wait, 3000) // 2), unit="D")
    summary = pd.DataFrame({
        "ref": [f"{'SAP' if small else 'FP'}{number:03d}" for number, small in enumerate(spread(8, n) < 0.15, 901)],
        "status": status,
        "approval_date": approval,
        "implementation_start": start.where(started & (start <= CUTOFF)),
        "cancelled_date": (approval + pd.to_timedelta(200, unit="D")).where(dropped),
        "first_disbursement": payment.where(paid),
        "n_countries": np.where(multi, 2 + np.floor(spread(9, n) * 13).astype(int), 1),
        "sector": np.where(private, "Private", "Public"),
        "size": pick(10, n, ["Micro", "Small", "Medium", "Large"], [0.1, 0.35, 0.35, 0.2]),
        "access": pick(11, n, ["Direct", "International"], [0.3, 0.7]),
        "risk_category": pick(12, n, RISKS, [0.07, 0.48, 0.25, 0.04, 0.12, 0.04]),
        "theme": pick(13, n, ["Adaptation", "Mitigation", "Cross-cutting"], [0.45, 0.2, 0.35]),
        "gcf_instruments": np.where(private | (spread(4, n) > 0.8), "Grants; Senior Loans", "Grants"),
        "any_sids": spread(5, n) > 0.75,
        "gcf_funding": np.round(np.exp(16 + 3 * spread(6, n))),
    })
    summary["ref_prefix"] = summary["ref"].str.extract(r"^([A-Z]+)")[0]
    rows = summary.loc[paid, ["ref", "first_disbursement"]].rename(columns={"first_disbursement": "date_effective"})
    last = pd.DataFrame({"ref": [summary["ref"].iloc[0]], "date_effective": [CUTOFF]})
    disbursements = pd.concat([rows, last], ignore_index=True).assign(amount=1000.0)
    dictionary.conform({"project_summary": summary, "disbursements": disbursements}, strict=False)
    return summary, disbursements
