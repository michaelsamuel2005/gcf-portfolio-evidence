"""Statistics for waiting times where some of the waiting is not over yet.

Part B asks how long projects wait for something (a first payment). On the day of the download some projects are
still waiting. Their waiting time is known only to be "at least this long"; such a value is called censored.
Leaving those projects out, or treating the time so far as the final time, both make the wait look shorter than it
is. The methods here use every project for as long as it was observed:

* ``km_table``        Kaplan-Meier estimate of the share still waiting after each number of days
* ``km_quantile``     for example the median wait, with a confidence interval
* ``rmst``            the average wait within a fixed window (restricted mean), which needs no model
* ``logrank``         test of whether two groups have the same curve; ``weights="gb"`` gives the Gehan-Breslow
                      (generalised Wilcoxon) rank test, which puts more weight on the early days
* ``cox``             Cox regression: the rate of the event in one group relative to another, holding other
                      characteristics constant, with a check of the proportional-hazards assumption
* ``split_episodes``  cuts every wait at a day, so that a model can estimate one ratio before and one after it

The Kaplan-Meier table, the quantiles and the restricted mean are written out here so that every step can be read.
The tests and the Cox model use statsmodels. ``tests/test_survival.py`` checks all of them against the published
results of a textbook data set.
"""
from __future__ import annotations

import math
import warnings

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.duration.hazard_regression import PHReg
from statsmodels.duration.survfunc import survdiff
from statsmodels.tools.sm_exceptions import ConvergenceWarning

Z95 = float(stats.norm.ppf(0.975))
TINY = 1e-12


def _clean(time, event) -> tuple:
    time = np.asarray(time, dtype=float)
    event = np.asarray(event).astype(bool)
    if time.shape != event.shape or time.ndim != 1:
        raise ValueError("time and event must be two columns of the same length")
    if np.isnan(time).any() or (time < 0).any():
        raise ValueError("every time must be a number of days that is zero or more")
    return time, event


def km_table(time, event) -> pd.DataFrame:
    """Kaplan-Meier estimate: one row per day on which at least one event happened.

    ``at_risk`` counts the cases still waiting just before that day, ``survival`` is the estimated share still
    waiting just after it. ``std_error`` is Greenwood's. ``lower`` and ``upper`` are 95% limits worked out on the
    log(-log) scale, which keeps them between 0 and 1. Where the estimate reaches 0 the limits are set to 0.
    """
    time, event = _clean(time, event)
    rows, survival, variance_sum = [], 1.0, 0.0
    for day in np.unique(time[event]):
        at_risk = int((time >= day).sum())
        events = int(((time == day) & event).sum())
        survival *= 1 - events / at_risk
        if events < at_risk:
            variance_sum += events / (at_risk * (at_risk - events))
            std_error = survival * math.sqrt(variance_sum)
            spread = Z95 * math.sqrt(variance_sum) / abs(math.log(survival))
            lower, upper = survival ** math.exp(spread), survival ** math.exp(-spread)
        else:
            survival, std_error, lower, upper = 0.0, float("nan"), 0.0, 0.0
        rows.append((float(day), at_risk, events, survival, std_error, lower, upper))
    return pd.DataFrame(rows, columns=["time", "at_risk", "events", "survival", "std_error", "lower", "upper"])


def km_at(table: pd.DataFrame, day: float) -> dict:
    """The estimate on a given day: share still waiting, its standard error and its 95% limits."""
    reached = table[table["time"] <= day]
    if reached.empty:
        return {"survival": 1.0, "std_error": 0.0, "lower": 1.0, "upper": 1.0}
    last = reached.iloc[-1]
    return {name: float(last[name]) for name in ("survival", "std_error", "lower", "upper")}


def km_quantile(table: pd.DataFrame, share: float = 0.5) -> tuple:
    """The day by which ``share`` of the cases have had the event, with 95% limits.

    ``share=0.5`` is the median wait: the first day on which fewer than half are still waiting. If exactly half
    are still waiting from one event day to the next, the value is taken midway between the two, so that without
    any case still waiting the result is the ordinary median of the waits. The limits are the days on which the
    lower and the upper limit of the curve cross the same level (Brookmeyer and Crowley). A value that is not
    reached within the data is NaN, which for an upper limit means "no upper limit can be given".
    """
    level = 1 - share
    days = table["time"].to_numpy(dtype=float)

    def crossing(column: str) -> float:
        values = table[column].to_numpy(dtype=float)
        on_level = np.flatnonzero(np.abs(values - level) <= TINY)
        if len(on_level):
            first = on_level[0]
            return float((days[first] + days[first + 1]) / 2) if first + 1 < len(days) else float(days[first])
        below = np.flatnonzero(values < level)
        return float(days[below[0]]) if len(below) else float("nan")

    return crossing("survival"), crossing("lower"), crossing("upper")


def at_risk(time, days) -> list:
    """How many cases were still being followed on each of the given days."""
    time = np.asarray(time, dtype=float)
    return [int((time >= day).sum()) for day in days]


def rmst(time, event, window: float) -> tuple:
    """Restricted mean: the average wait when every wait is counted only up to ``window`` days.

    It is the area under the Kaplan-Meier curve from day 0 to ``window``. Returns the mean and its standard error.
    The window may not reach past the longest time observed, because the curve is unknown beyond it.
    """
    time, event = _clean(time, event)
    if window > time.max():
        raise ValueError(f"the window of {window:g} days is longer than the longest time observed ({time.max():g})")
    table = km_table(time, event)
    table = table[table["time"] <= window]
    days = np.concatenate([[0.0], table["time"].to_numpy(), [float(window)]])
    heights = np.concatenate([[1.0], table["survival"].to_numpy()])
    areas = heights * np.diff(days)                      # area of each step of the curve
    mean = float(areas.sum())
    after = np.cumsum(areas[::-1])[::-1][1:]             # area to the right of each event day
    n, d = table["at_risk"].to_numpy(dtype=float), table["events"].to_numpy(dtype=float)
    open_days = n > d                                    # where n == d the curve is at 0 and the area after is 0
    variance = float((after[open_days] ** 2 * d[open_days] / (n[open_days] * (n[open_days] - d[open_days]))).sum())
    return mean, math.sqrt(variance)


def difference(estimate_1: float, se_1: float, estimate_0: float, se_0: float) -> dict:
    """Difference of two independent estimates with a 95% interval and a two-sided normal test."""
    diff, se = estimate_1 - estimate_0, math.sqrt(se_1 ** 2 + se_0 ** 2)
    if not se > 0:
        return {"difference": diff, "std_error": se, "lower": float("nan"), "upper": float("nan"),
                "z": float("nan"), "p": float("nan")}
    z = diff / se
    return {"difference": diff, "std_error": se, "lower": diff - Z95 * se, "upper": diff + Z95 * se,
            "z": z, "p": float(2 * stats.norm.sf(abs(z)))}


def logrank(time, event, group, strata=None, weights: str = None) -> tuple:
    """Test that the groups share one curve. Returns (chi-square, degrees of freedom, p).

    ``weights=None`` is the log-rank test. ``weights="gb"`` is the Gehan-Breslow test, the form of the Wilcoxon
    rank-sum test that allows for cases still waiting. With ``strata`` the comparison is made within each stratum
    and then combined.
    """
    time, event = _clean(time, event)
    group = np.asarray(group)
    kwargs = {} if strata is None else {"strata": np.asarray(strata)}
    chi2, p = survdiff(time, event.astype(int), group, weight_type=weights, **kwargs)
    return float(chi2), len(np.unique(group)) - 1, float(p)


def split_episodes(time, event, day: float) -> pd.DataFrame:
    """Cut every wait at ``day``: one row for the part up to it and, if the wait went on, one row for the rest.

    ``row`` is the position of the case in the input, ``entry`` and ``stop`` bound the part, ``event`` says whether
    the event ended this part and ``late`` marks the part after the cut. ``day`` must not be a day on which an
    event can fall (use 365.5 for whole days): the Cox model counts a case as waiting on its entry day, so a cut
    on an event day would count that case twice on that day. The tests show that a cut at a half day leaves the
    model unchanged.
    """
    time, event = _clean(time, event)
    if (time[event] == day).any():
        raise ValueError(f"an event falls exactly on day {day:g}; cut between two days, for example at {day + 0.5:g}")
    early = pd.DataFrame({"row": np.arange(len(time)), "entry": 0.0, "stop": np.minimum(time, day),
                          "event": event & (time <= day), "late": False})
    longer = np.flatnonzero(time > day)
    late = pd.DataFrame({"row": longer, "entry": float(day), "stop": time[longer], "event": event[longer],
                         "late": True})
    return pd.concat([early, late], ignore_index=True).sort_values(["row", "entry"], ignore_index=True)


def cox(time, event, exog: pd.DataFrame, strata=None, entry=None, ties: str = "efron",
        check_ph: bool = True) -> tuple:
    """Cox proportional-hazards regression. Returns (table, details).

    The table has one row per column of ``exog``: the coefficient, its standard error, z, p, and the hazard ratio
    ``hr`` = exp(coefficient) with 95% limits. A hazard ratio below 1 means the event comes at a lower daily rate,
    so the wait is longer. With ``strata`` every stratum has its own baseline, so nothing is assumed about how the
    strata differ. With ``check_ph`` three more columns test, for each term, whether its ratio drifts over time
    (scaled Schoenfeld residuals against the rank of the event times; a small ``ph_p`` means it drifts).
    """
    time, event = _clean(time, event)
    names = list(exog.columns)
    x = exog.to_numpy(dtype=float)
    if np.isnan(x).any():
        raise ValueError("the model terms have missing values; leave those rows out first")
    flat = [name for name, column in zip(names, x.T) if np.ptp(column) == 0]
    if flat:
        raise ValueError(f"these terms are the same for every row and cannot be estimated: {flat}")
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)     # a fit that did not converge must not pass
        warnings.simplefilter("error", RuntimeWarning)         # silently, and neither must an overflow
        model = PHReg(time, x, status=event.astype(int), ties=ties,
                      strata=None if strata is None else np.asarray(strata),
                      entry=None if entry is None else np.asarray(entry, dtype=float))
        fit = model.fit(method="newton", maxiter=200, tol=1e-12)
    coef, se = np.asarray(fit.params, dtype=float), np.asarray(fit.bse, dtype=float)
    table = pd.DataFrame({"term": names, "coef": coef, "std_error": se, "z": coef / se,
                          "p": np.asarray(fit.pvalues, dtype=float), "hr": np.exp(coef),
                          "hr_lower": np.exp(coef - Z95 * se), "hr_upper": np.exp(coef + Z95 * se)})
    covariance = np.asarray(fit.cov_params(), dtype=float)
    if check_ph:
        table = table.join(_ph_check(fit, time, covariance))
    details = {"rows": len(time), "events": int(event.sum()), "loglik": float(fit.llf),
               "covariance": pd.DataFrame(covariance, index=names, columns=names)}
    return table, details


def _ph_check(fit, time: np.ndarray, covariance: np.ndarray) -> pd.DataFrame:
    """Does a term's effect drift over time? Grambsch and Therneau's test with the rank of time."""
    residuals = np.asarray(fit.schoenfeld_residuals, dtype=float)
    happened = ~np.isnan(residuals).any(axis=1)
    residuals, n_events = residuals[happened], int(happened.sum())
    scaled = n_events * residuals @ covariance
    ranks = stats.rankdata(time[happened])
    centred = ranks - ranks.mean()
    rho = [float(np.corrcoef(ranks, column)[0, 1]) if np.ptp(column) > 0 else float("nan") for column in scaled.T]
    chi2 = (centred @ scaled) ** 2 / (n_events * np.diag(covariance) * (centred ** 2).sum())
    return pd.DataFrame({"ph_rho": rho, "ph_chi2": chi2, "ph_p": stats.chi2.sf(chi2, 1)})


def contrast(table: pd.DataFrame, details: dict, term_a: str, term_b: str) -> dict:
    """Test whether two coefficients of one model are equal. Returns the ratio of the two hazard ratios and p."""
    coef = table.set_index("term")["coef"]
    cov = details["covariance"]
    diff = float(coef[term_a] - coef[term_b])
    se = math.sqrt(float(cov.loc[term_a, term_a] + cov.loc[term_b, term_b] - 2 * cov.loc[term_a, term_b]))
    return {"ratio": math.exp(diff), "z": diff / se, "p": float(2 * stats.norm.sf(abs(diff / se)))}


def detectable_hazard_ratio(events: int, share: float, alpha: float = 0.05, power: float = 0.8) -> float:
    """The hazard ratio below 1 that a two-group comparison would detect with the given power (Schoenfeld).

    ``events`` is the number of events in both groups together and ``share`` the share of cases in one group.
    """
    if events <= 0 or not 0 < share < 1:
        return float("nan")
    needed = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    return float(math.exp(-needed / math.sqrt(events * share * (1 - share))))


def mann_whitney(x, y) -> dict:
    """Wilcoxon-Mann-Whitney rank-sum test of two samples of finished waits, with its effect size.

    ``superiority`` is the chance that a value drawn from ``x`` is larger than one drawn from ``y`` (ties count
    half); 0.5 means no difference. Its 95% limits use Hanley and McNeil's standard error. ``rank_biserial`` is
    the same thing on a scale from -1 to 1.
    """
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    n_x, n_y = len(x), len(y)
    if min(n_x, n_y) < 2:
        return {"u": float("nan"), "p": float("nan"), "superiority": float("nan"), "lower": float("nan"),
                "upper": float("nan"), "rank_biserial": float("nan"), "n_x": n_x, "n_y": n_y}
    u, p = stats.mannwhitneyu(x, y, alternative="two-sided", method="asymptotic", use_continuity=True)
    a = float(u) / (n_x * n_y)
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    se = math.sqrt((a * (1 - a) + (n_x - 1) * (q1 - a * a) + (n_y - 1) * (q2 - a * a)) / (n_x * n_y))
    return {"u": float(u), "p": float(p), "superiority": a, "lower": max(0.0, a - Z95 * se),
            "upper": min(1.0, a + Z95 * se), "rank_biserial": 2 * a - 1, "n_x": n_x, "n_y": n_y}


def spearman(x, y) -> dict:
    """Spearman's rank correlation with a 95% interval (Fisher's z with Bonett and Wright's standard error)."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    n = len(x)
    if n < 4 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return {"rho": float("nan"), "lower": float("nan"), "upper": float("nan"), "p": float("nan"), "n": n}
    rho, p = stats.spearmanr(x, y)
    rho = float(rho)
    if abs(rho) >= 1:
        return {"rho": rho, "lower": rho, "upper": rho, "p": float(p), "n": n}
    half = Z95 * math.sqrt((1 + rho * rho / 2) / (n - 3))
    return {"rho": rho, "lower": math.tanh(math.atanh(rho) - half), "upper": math.tanh(math.atanh(rho) + half),
            "p": float(p), "n": n}
