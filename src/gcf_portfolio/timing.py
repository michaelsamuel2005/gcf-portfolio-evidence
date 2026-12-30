"""Part B: how long projects wait from Board approval to their first payment.

The question: do projects that cover more than one country wait longer than projects in one country, and does a
difference remain between projects that are alike in sector, size, access, safeguards risk, theme and approval
period?

Every project is followed from its approval day to its first payment (the first disbursement row with an amount
above zero). A project that had no payment by the cut-off day is still waiting, and counts as waiting for exactly
as long as it was observed (see ``survival.py``). The cut-off is the latest effective date among all disbursement
rows of the download: the last day for which the file is known to hold payments. A row dated after the download
cannot move it past the day of the download.

``analyse`` returns everything as tables. ``part_b.py`` writes them, draws the figures and writes the report.
"""
from __future__ import annotations

import datetime
import math

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor

from . import survival
from .sample import ELIGIBLE_STATUS, period_of

WINDOWS = (365, 730, 1095)        # one, two and three years after approval
SPLIT_DAY = 365.5                 # the model may have one ratio up to day 365 and another from day 366
MATURE_DAYS = 1095                # "mature" projects were approved at least three years before the cut-off
CLOSED_STATUS = ("Lapsed", "Discontinued")
MIN_EVENTS_PER_TERM = 10          # below this a regression is not fitted
MIN_EVENTS_PER_GROUP = 5          # below this two groups are not compared

RISK_LEVEL = {"Category C": "Low", "Intermediation 3": "Low", "Category B": "Medium", "Intermediation 2": "Medium",
              "Category A": "High", "Intermediation 1": "High"}
SIZE_GROUP = {"Micro": "Micro or small", "Small": "Micro or small", "Medium": "Medium", "Large": "Large"}
NON_GRANT_WORDS = ("Loan", "Equity", "Guarantee")

MULTI = "multi"
ADJUSTERS = ["private", "size_medium", "size_large", "international", "risk_medium", "risk_high", "mitigation",
             "cross_cutting"]
LABELS = {
    "multi": "More than one country (against one country)",
    "multi_first_year": "More than one country, days 1 to 365 after approval",
    "multi_later": "More than one country, from day 366",
    "private": "Private sector (against public)",
    "size_medium": "Medium size (against micro or small)",
    "size_large": "Large size (against micro or small)",
    "international": "International access entity (against direct access)",
    "risk_medium": "Medium safeguards risk, Category B or I-2 (against low, Category C or I-3)",
    "risk_high": "High safeguards risk, Category A or I-1 (against low, Category C or I-3)",
    "mitigation": "Mitigation (against adaptation)",
    "cross_cutting": "Cross-cutting (against adaptation)",
    "non_grant": "GCF financing includes loans, equity or guarantees (against grants only)",
    "sids": "At least one small island developing State (against none)",
    "countries_2_5": "2 to 5 countries (against one)",
    "countries_6_10": "6 to 10 countries (against one)",
    "countries_11_up": "11 or more countries (against one)",
}
GROUP_NAMES = {0: "One country", 1: "More than one country"}
NAN = float("nan")


# ------------------------------------------------------------------------------------------ the analysis table

def cutoff_date(disbursements: pd.DataFrame, downloaded=None) -> pd.Timestamp:
    """The latest effective date among all disbursement rows: the last day the file is known to cover.

    A row dated after the day of the download is a data problem (Part A flags it) and does not move the cut-off
    past that day.
    """
    latest = disbursements["date_effective"].max()
    if pd.isna(latest):
        raise ValueError("the disbursement table has no dated row, so no cut-off day can be set")
    latest = pd.Timestamp(latest)
    return latest if downloaded is None else min(latest, pd.Timestamp(downloaded))


def _flag(values: pd.Series, yes, known) -> np.ndarray:
    """1 where the value is in ``yes``, 0 where it is another known value, missing where it is anything else."""
    yes = {yes} if isinstance(yes, str) else set(yes)
    text = values.astype("object")
    return np.where(text.isin(yes), 1.0, np.where(text.isin(set(known)), 0.0, np.nan))


def analysis_frame(summary: pd.DataFrame, cutoff: pd.Timestamp, with_closed: bool = False) -> pd.DataFrame:
    """One row per project with its waiting times and the characteristics the models use.

    ``days`` runs from approval to the first payment (``paid`` is True) or to the cut-off (still waiting).
    ``start_days`` and ``started`` do the same for the implementation start date as published. Projects whose
    approval lapsed or that were discontinued are left out unless ``with_closed``; then they count as waiting
    until their cancellation day where the source gives one, and until the cut-off otherwise.
    """
    statuses = set(ELIGIBLE_STATUS) | (set(CLOSED_STATUS) if with_closed else set())
    s = summary[summary["status"].isin(statuses) & summary["approval_date"].notna()].copy()
    cutoff = pd.Timestamp(cutoff)
    approval = s["approval_date"]
    stop = pd.Series(cutoff, index=s.index)
    if with_closed:
        cancelled = s["cancelled_date"]
        stop = stop.where(~(cancelled.notna() & (cancelled < cutoff)), cancelled)

    def wait(event_day: pd.Series) -> tuple:
        happened = event_day.notna() & (event_day <= cutoff)
        days = (event_day.where(happened, stop) - approval).dt.days
        return happened.to_numpy(dtype=bool), days.to_numpy(dtype=float)

    paid, days = wait(s["first_disbursement"])
    started, start_days = wait(s["implementation_start"])
    countries = s["n_countries"].to_numpy(dtype=float)
    risk, size = s["risk_category"].map(RISK_LEVEL), s["size"].map(SIZE_GROUP)
    instruments = s["gcf_instruments"].fillna("").astype(str)
    frame = pd.DataFrame({
        "ref": s["ref"].astype(str).to_numpy(),
        "status": s["status"].astype(str).to_numpy(),
        "approval_date": approval.to_numpy(),
        "approval_year": approval.dt.year.to_numpy(),
        "period": [period_of(year) for year in approval.dt.year],
        "n_countries": countries,
        MULTI: (countries > 1).astype(float),
        "private": _flag(s["sector"], "Private", ["Public"]),
        "size_medium": _flag(size, "Medium", SIZE_GROUP.values()),
        "size_large": _flag(size, "Large", SIZE_GROUP.values()),
        "international": _flag(s["access"], "International", ["Direct"]),
        "risk_medium": _flag(risk, "Medium", RISK_LEVEL.values()),
        "risk_high": _flag(risk, "High", RISK_LEVEL.values()),
        "mitigation": _flag(s["theme"], "Mitigation", ["Adaptation", "Cross-cutting"]),
        "cross_cutting": _flag(s["theme"], "Cross-cutting", ["Adaptation", "Mitigation"]),
        "non_grant": instruments.str.contains("|".join(NON_GRANT_WORDS)).to_numpy(dtype=float),
        "sap": (s["ref_prefix"] == "SAP").fillna(False).to_numpy(dtype=float),
        "sids": s["any_sids"].fillna(False).to_numpy(dtype=float),
        "gcf_funding": s["gcf_funding"].to_numpy(dtype=float),
        "paid": paid, "days": days,
        "started": started, "start_days": start_days,
        "same_day_start": (s["implementation_start"] == approval).fillna(False).to_numpy(dtype=bool),
    })
    frame["countries_2_5"] = ((countries >= 2) & (countries <= 5)).astype(float)
    frame["countries_6_10"] = ((countries >= 6) & (countries <= 10)).astype(float)
    frame["countries_11_up"] = (countries >= 11).astype(float)
    usable = (frame["days"] >= 0) & (frame["start_days"] >= 0) & frame["n_countries"].notna()
    kept = frame[usable].reset_index(drop=True)
    kept.attrs["left_out"] = int((~usable).sum())        # approval after the cut-off, an event before approval
    return kept


def population(summary: pd.DataFrame, frame: pd.DataFrame) -> pd.DataFrame:
    """Projects by status: how many the download has, how many are analysed, how many of those were paid."""
    rows = []
    for status, n in summary["status"].value_counts().items():
        used = frame[frame["status"] == status]
        rows.append({"status": status, "projects": int(n), "analysed": len(used), "paid": int(used["paid"].sum()),
                     "waiting": int((~used["paid"]).sum())})
    return pd.DataFrame(rows, columns=["status", "projects", "analysed", "paid", "waiting"])


# ---------------------------------------------------------------------------------------------- describing

def describe(days, happened, group: str, period: str = "All periods") -> dict:
    """One row of the descriptive table for one set of projects."""
    days, happened = np.asarray(days, dtype=float), np.asarray(happened, dtype=bool)
    row = {"group": group, "period": period, "projects": len(days), "paid": int(happened.sum()),
           "waiting": int((~happened).sum())}
    finished = days[happened]
    names = ["paid_min", "paid_q25", "paid_median", "paid_q75", "paid_max", "paid_mean", "paid_sd"]
    if len(finished):
        q25, median, q75 = np.percentile(finished, [25, 50, 75])
        values = [finished.min(), q25, median, q75, finished.max(), finished.mean(),
                  finished.std(ddof=1) if len(finished) > 1 else NAN]
    else:
        values = [NAN] * len(names)
    row.update(dict(zip(names, (float(v) for v in values))))
    table = survival.km_table(days, happened) if len(days) else survival.km_table([0.0], [False])
    row["km_q25"] = survival.km_quantile(table, 0.25)[0]
    row["km_median"], row["km_median_lower"], row["km_median_upper"] = survival.km_quantile(table, 0.5)
    row["km_q75"] = survival.km_quantile(table, 0.75)[0]
    for window in WINDOWS:
        observed = len(days) > 0 and days.max() >= window
        at = survival.km_at(table, window) if observed else {"survival": NAN, "lower": NAN, "upper": NAN}
        row[f"share_{window}"] = 1 - at["survival"]
        row[f"share_{window}_lower"], row[f"share_{window}_upper"] = 1 - at["upper"], 1 - at["lower"]
    longest = WINDOWS[-1]
    try:
        row[f"rmst_{longest}"], row[f"rmst_{longest}_se"] = survival.rmst(days, happened, longest)
    except ValueError:
        row[f"rmst_{longest}"], row[f"rmst_{longest}_se"] = NAN, NAN
    return row


def describe_groups(frame: pd.DataFrame, days: str = "days", happened: str = "paid") -> pd.DataFrame:
    """Descriptive rows for all projects and for each group, over all periods and within each approval period."""
    rows = [describe(frame[days], frame[happened], "All projects")]
    rows += [describe(part[days], part[happened], GROUP_NAMES[int(value)])
             for value, part in frame.groupby(MULTI, sort=True)]
    for period, in_period in frame.groupby("period", sort=True):
        rows += [describe(part[days], part[happened], GROUP_NAMES[int(value)], str(period))
                 for value, part in in_period.groupby(MULTI, sort=True)]
    return pd.DataFrame(rows)


def curves(frame: pd.DataFrame, days: str = "days", happened: str = "paid") -> pd.DataFrame:
    """The Kaplan-Meier curve of each group as a table, with a first row for day 0."""
    parts = []
    for value, part in frame.groupby(MULTI, sort=True):
        table = survival.km_table(part[days], part[happened])
        start = pd.DataFrame([{"time": 0.0, "at_risk": len(part), "events": 0, "survival": 1.0, "std_error": 0.0,
                               "lower": 1.0, "upper": 1.0}])
        table = pd.concat([start, table], ignore_index=True)
        table.insert(0, "group", GROUP_NAMES[int(value)])
        table["share_paid"] = 1 - table["survival"]
        parts.append(table.rename(columns={"time": "day", "survival": "share_waiting"}))
    return pd.concat(parts, ignore_index=True)


# ------------------------------------------------------------------------------------------------- comparing

def _test_row(analysis: str, test: str, **values) -> dict:
    row = {"analysis": analysis, "test": test, "statistic": NAN, "df": NAN, "p": NAN, "estimate": NAN,
           "lower": NAN, "upper": NAN, "n": NAN, "note": ""}
    row.update(values)
    return row


def _comparable(frame: pd.DataFrame, by: str, happened: str) -> bool:
    """Both groups are present and each has enough events to compare."""
    events = frame.groupby(by)[happened].sum()
    return len(events) == 2 and (events >= MIN_EVENTS_PER_GROUP).all()


def curve_tests(frame: pd.DataFrame, analysis: str, by: str = MULTI, days: str = "days",
                happened: str = "paid") -> list:
    """Log-rank, Gehan-Breslow and period-stratified log-rank tests of one grouping."""
    if not _comparable(frame, by, happened):
        return [_test_row(analysis, "Log-rank test", n=len(frame), note="not run: too few events in one group")]
    t, e, g = frame[days], frame[happened], frame[by].to_numpy()
    rows = []
    for name, kwargs in (("Log-rank test", {}),
                         ("Gehan-Breslow test (generalised Wilcoxon rank test)", {"weights": "gb"}),
                         ("Log-rank test within approval periods", {"strata": frame["period"].to_numpy()})):
        try:
            chi2, df, p = survival.logrank(t, e, g, **kwargs)
        except (ValueError, ZeroDivisionError, FloatingPointError, np.linalg.LinAlgError) as problem:
            rows.append(_test_row(analysis, name, n=len(frame), note=f"not run: {problem}"))
            continue
        rows.append(_test_row(analysis, name, statistic=chi2, df=df, p=p, n=len(frame)))
    return rows


def window_tests(frame: pd.DataFrame, analysis: str) -> list:
    """Differences between the groups: share paid within one, two and three years, and average wait in three."""
    single, multi = frame[frame[MULTI] == 0], frame[frame[MULTI] == 1]
    if not len(single) or not len(multi):
        return []
    tables = [survival.km_table(part["days"], part["paid"]) for part in (single, multi)]
    rows = []
    for window in WINDOWS:
        if min(single["days"].max(), multi["days"].max()) < window:
            continue
        at_0, at_1 = (survival.km_at(table, window) for table in tables)
        d = survival.difference(1 - at_1["survival"], at_1["std_error"], 1 - at_0["survival"], at_0["std_error"])
        rows.append(_test_row(analysis, f"Difference in share paid within {window} days", statistic=d["z"],
                              p=d["p"], estimate=d["difference"], lower=d["lower"], upper=d["upper"],
                              n=len(frame), note="more than one country minus one country; a share of 1 is 100%"))
    window = WINDOWS[-1]
    try:
        mean_0, se_0 = survival.rmst(single["days"], single["paid"], window)
        mean_1, se_1 = survival.rmst(multi["days"], multi["paid"], window)
    except ValueError:
        return rows
    d = survival.difference(mean_1, se_1, mean_0, se_0)
    rows.append(_test_row(analysis, f"Difference in average wait within {window} days (restricted mean)",
                          statistic=d["z"], p=d["p"], estimate=d["difference"], lower=d["lower"],
                          upper=d["upper"], n=len(frame), note="days; more than one country minus one country"))
    return rows


def mature(frame: pd.DataFrame, cutoff: pd.Timestamp) -> pd.DataFrame:
    """Projects approved at least three years before the cut-off, so that nearly all waits are finished."""
    return frame[frame["approval_date"] <= pd.Timestamp(cutoff) - datetime.timedelta(days=MATURE_DAYS)]


def rank_tests(frame: pd.DataFrame, cutoff: pd.Timestamp, analysis: str) -> list:
    """Rank-based statistics on finished waits: Mann-Whitney on mature projects, and rank correlations."""
    rows = []
    old = mature(frame, cutoff)
    done = old[old["paid"]]
    result = survival.mann_whitney(done.loc[done[MULTI] == 1, "days"], done.loc[done[MULTI] == 0, "days"])
    rows.append(_test_row(
        analysis, "Mann-Whitney rank-sum test, paid projects approved at least three years before the cut-off",
        statistic=result["u"], p=result["p"], estimate=result["superiority"], lower=result["lower"],
        upper=result["upper"], n=len(done),
        note=(f"estimate: chance that a project with more than one country waited longer than a project with one "
              f"(0.5 = no difference); {result['n_x']} against {result['n_y']} projects; "
              f"{int((~old['paid']).sum())} of the {len(old)} mature projects are still waiting and are not in "
              f"this test")))
    paid = frame[frame["paid"]]
    several = paid[paid[MULTI] == 1]
    for name, x, y, note in (
            ("Spearman correlation: days to first payment and number of countries, paid projects with more than "
             "one country", several["n_countries"], several["days"], ""),
            ("Spearman correlation: days to first payment and GCF funding, paid projects",
             paid["gcf_funding"], paid["days"], ""),
            ("Spearman correlation: days to first payment and approval day, paid projects",
             paid["approval_date"].astype("int64"), paid["days"],
             "biased towards a negative value: a recently approved project can only be among the paid ones if it "
             "was paid quickly")):
        result = survival.spearman(x, y)
        rows.append(_test_row(analysis, name, statistic=result["rho"], p=result["p"], estimate=result["rho"],
                              lower=result["lower"], upper=result["upper"], n=result["n"], note=note))
    if len(paid) >= 8 and (paid["days"] > 0).all():
        log_days = np.log(paid["days"].to_numpy())
        w, p = stats.shapiro(log_days)
        rows.append(_test_row(analysis, "Shapiro-Wilk test of normality, log of days, paid projects",
                              statistic=float(w), p=float(p), n=len(paid),
                              note=f"skewness of days {stats.skew(paid['days']):.2f}, of log days "
                                   f"{stats.skew(log_days):.2f}"))
    return rows


# ------------------------------------------------------------------------------------------------ regression

def _usable_terms(exog: pd.DataFrame, events: np.ndarray) -> tuple:
    """Drop terms that do not vary among the rows; say which, and whether there are enough events for the rest."""
    kept = [name for name in exog.columns if np.ptp(exog[name].to_numpy(dtype=float)) > 0]
    dropped = [name for name in exog.columns if name not in kept]
    return kept, dropped, int(events.sum()) >= MIN_EVENTS_PER_TERM * max(len(kept), 1)


def fit_cox(frame: pd.DataFrame, terms: list, model: str, strata: str = "period", split: bool = False,
            ties: str = "efron", days: str = "days", happened: str = "paid", split_day: float = SPLIT_DAY) -> tuple:
    """Fit one Cox model and return (rows for the model table, details or None, note).

    With ``split`` the term for more than one country is replaced by two: one for days 1 to 365 after approval
    and one from day 366, so that the ratio may differ between the two parts.
    """
    data = frame.dropna(subset=terms)
    note = "" if len(data) == len(frame) else f"{len(frame) - len(data)} projects left out for a missing value; "
    t, e = data[days].to_numpy(dtype=float), data[happened].to_numpy(dtype=bool)
    exog = data[terms].astype(float).reset_index(drop=True)
    groups = None if strata is None else data[strata].to_numpy()
    entry = None
    if split:
        parts = survival.split_episodes(t, e, split_day)
        exog = exog.iloc[parts["row"]].reset_index(drop=True)
        late = parts["late"].to_numpy(dtype=float)
        exog.insert(0, "multi_later", exog[MULTI] * late)
        exog.insert(0, "multi_first_year", exog.pop(MULTI) * (1 - late))
        t, e, entry = parts["stop"].to_numpy(), parts["event"].to_numpy(), parts["entry"].to_numpy()
        groups = None if groups is None else groups[parts["row"]]
    kept, dropped, enough = _usable_terms(exog, e)
    if dropped:
        note += f"left out because they do not vary here: {', '.join(dropped)}; "
    if not enough or not kept:
        return [], None, note + f"not fitted: {int(e.sum())} events are too few for {len(kept)} terms"
    try:
        table, details = survival.cox(t, e, exog[kept], strata=groups, entry=entry, ties=ties,
                                      check_ph=not split)
    except (ValueError, np.linalg.LinAlgError, FloatingPointError, Warning) as problem:
        return [], None, note + f"not fitted: {type(problem).__name__}: {problem}"
    rows = [{"model": model, "kind": "hazard ratio", "term": r["term"], "label": LABELS.get(r["term"], r["term"]),
             "ratio": r["hr"], "lower": r["hr_lower"], "upper": r["hr_upper"], "p": r["p"], "coef": r["coef"],
             "std_error": r["std_error"], "ph_rho": r.get("ph_rho", NAN), "ph_p": r.get("ph_p", NAN),
             "rows": len(data), "events": int(data[happened].sum())} for r in table.to_dict("records")]
    details["table"] = table
    return rows, details, note.strip("; ")


def fit_log_days(frame: pd.DataFrame, cutoff: pd.Timestamp, model: str = "log_days") -> tuple:
    """Ordinary least squares on the log of days, for paid projects approved at least three years before the
    cut-off, with a term for every approval year. Returns (rows, facts, note).

    exp(coefficient) is a ratio of waiting times: 1.25 means a wait 25% longer. Standard errors are robust to
    unequal variance (HC3). This model ignores the few mature projects that are still waiting, so it is a check
    on the Cox model and not a replacement for it.
    """
    old = mature(frame, cutoff)
    data = old[old["paid"] & (old["days"] > 0)].dropna(subset=[MULTI] + ADJUSTERS)
    exog = data[[MULTI] + ADJUSTERS].astype(float)
    years = pd.get_dummies(data["approval_year"].astype(int), prefix="year", drop_first=True, dtype=float)
    kept = [name for name in exog.columns if np.ptp(exog[name].to_numpy()) > 0]
    design = sm.add_constant(pd.concat([exog[kept], years], axis=1), has_constant="add")
    if MULTI not in kept or len(data) < 5 * design.shape[1]:
        return [], {}, f"not fitted: {len(data)} paid mature projects are too few for {design.shape[1]} terms"
    y = np.log(data["days"].to_numpy(dtype=float))
    fit = sm.OLS(y, design).fit(cov_type="HC3")
    limits = fit.conf_int()
    rows = [{"model": model, "kind": "ratio of waiting times", "term": name, "label": LABELS[name],
             "ratio": math.exp(fit.params[name]), "lower": math.exp(limits.loc[name, 0]),
             "upper": math.exp(limits.loc[name, 1]), "p": float(fit.pvalues[name]), "coef": float(fit.params[name]),
             "std_error": float(fit.bse[name]), "ph_rho": NAN, "ph_p": NAN, "rows": len(data),
             "events": len(data)} for name in kept]
    plain = sm.OLS(y, design).fit()
    position = {name: i for i, name in enumerate(design.columns)}
    facts = {"n": len(data), "r_squared": float(fit.rsquared), "adj_r_squared": float(fit.rsquared_adj),
             "still_waiting": int((~old["paid"]).sum()), "mature": len(old),
             "jarque_bera_p": float(stats.jarque_bera(plain.resid).pvalue),
             "breusch_pagan_p": float(het_breuschpagan(plain.resid, design.to_numpy())[1]),
             "max_vif": max(float(variance_inflation_factor(design.to_numpy(), position[name])) for name in kept),
             "year_terms": years.shape[1]}
    return rows, facts, ""


def adjusted_estimates(frame: pd.DataFrame, variant: str, extra: tuple = (), strata: str = "period",
                       ties: str = "efron") -> dict:
    """The ratio for more than one country from the adjusted model, as one figure and split at one year."""
    terms = [MULTI] + ADJUSTERS + list(extra)
    row = {"variant": variant, "projects": len(frame), "paid": int(frame["paid"].sum())}
    whole, _, note = fit_cox(frame, terms, variant, strata=strata, ties=ties)
    parts, _, note_split = fit_cox(frame, terms, variant, strata=strata, ties=ties, split=True)
    for prefix, rows, term in (("hr", whole, MULTI), ("first_year", parts, "multi_first_year"),
                               ("later", parts, "multi_later")):
        found = [r for r in rows if r["term"] == term]
        for name, source in (("", "ratio"), ("_lower", "lower"), ("_upper", "upper"), ("_p", "p")):
            row[f"{prefix}{name}"] = found[0][source] if found else NAN
    row["note"] = "; ".join(text for text in dict.fromkeys([note, note_split]) if text)
    return row


def sensitivity(summary: pd.DataFrame, frame: pd.DataFrame, cutoff: pd.Timestamp,
                downloaded: pd.Timestamp) -> pd.DataFrame:
    """The adjusted comparison under other reasonable choices. The first row is the main analysis."""
    year = frame.assign(year=frame["approval_year"].astype(str))
    rows = [
        adjusted_estimates(frame, "Main analysis"),
        adjusted_estimates(analysis_frame(summary, downloaded), "Waiting counted up to the day of the download"),
        adjusted_estimates(analysis_frame(summary, cutoff, with_closed=True),
                           "With lapsed and discontinued projects, counted as waiting"),
        adjusted_estimates(frame[frame["private"] == 0], "Public-sector projects only"),
        adjusted_estimates(frame[frame["sap"] == 0], "Without simplified-approval (SAP) projects"),
        adjusted_estimates(frame, "Also holding the kind of financing constant (grants only or not)",
                           extra=("non_grant",)),
        adjusted_estimates(year, "Each approval year compared within itself", strata="year"),
        adjusted_estimates(frame, "Breslow instead of Efron handling of tied days", ties="breslow"),
    ]
    return pd.DataFrame(rows)


def split_points(frame: pd.DataFrame, days=(182.5, 365.5, 547.5, 730.5)) -> pd.DataFrame:
    """The adjusted ratio before and after other cut days, to show the result does not hang on day 365."""
    rows = []
    for day in days:
        fitted, details, note = fit_cox(frame, [MULTI] + ADJUSTERS, f"cut after day {int(day)}", split=True,
                                        split_day=day)
        row = {"cut_after_day": int(day), "note": note}
        parts = survival.split_episodes(frame["days"], frame["paid"], day)
        multi = frame[MULTI].to_numpy()[parts["row"]] == 1
        for prefix, term, late in (("before", "multi_first_year", False), ("after", "multi_later", True)):
            found = [r for r in fitted if r["term"] == term]
            row[f"{prefix}_events_multi"] = int((parts["event"] & multi & (parts["late"] == late)).sum())
            for name, source in (("hr", "ratio"), ("lower", "lower"), ("upper", "upper"), ("p", "p")):
                row[f"{prefix}_{name}"] = found[0][source] if found else NAN
        row["difference_p"] = (survival.contrast(details["table"], details, "multi_later", "multi_first_year")["p"]
                               if details else NAN)
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------------------------- everything

def analyse(summary: pd.DataFrame, disbursements: pd.DataFrame, downloaded) -> dict:
    """Run Part B on the tidy tables of one download. Returns tables and single facts for the report."""
    downloaded = pd.Timestamp(downloaded)
    cutoff = cutoff_date(disbursements, downloaded)
    frame = analysis_frame(summary, cutoff)
    main = "First payment"
    groups = describe_groups(frame)
    tests = curve_tests(frame, main) + window_tests(frame, main) + rank_tests(frame, cutoff, main)

    model_rows, notes, details = [], {}, {}
    for name, terms, kwargs in (
            ("Unadjusted", [MULTI], {"strata": None}),
            ("Within approval periods", [MULTI], {}),
            ("Within approval periods, cut at one year", [MULTI], {"split": True}),
            ("Adjusted", [MULTI] + ADJUSTERS, {}),
            ("Adjusted, cut at one year", [MULTI] + ADJUSTERS, {"split": True}),
            ("Adjusted, by number of countries", ["countries_2_5", "countries_6_10", "countries_11_up"] + ADJUSTERS,
             {}),
            ("Adjusted, with small island developing States", [MULTI, "sids"] + ADJUSTERS, {})):
        rows, details[name], notes[name] = fit_cox(frame, terms, name, **kwargs)
        model_rows += rows
    for name in ("Within approval periods, cut at one year", "Adjusted, cut at one year"):
        if details[name]:
            c = survival.contrast(details[name]["table"], details[name], "multi_later", "multi_first_year")
            tests.append(_test_row(main, f"{name}: ratio from day 366 against ratio in days 1 to 365",
                                   statistic=c["z"], p=c["p"], estimate=c["ratio"], n=len(frame),
                                   note="estimate: the later hazard ratio divided by the first-year hazard ratio"))
    ols_rows, ols_facts, notes["Log of days"] = fit_log_days(frame, cutoff, "Log of days (least squares)")
    model_rows += ols_rows

    events = int(frame["paid"].sum())
    share_multi = float(frame[MULTI].mean()) if len(frame) else NAN
    tests.append(_test_row(main, "Smallest hazard ratio below 1 detectable with 80% power at the 5% level",
                           estimate=survival.detectable_hazard_ratio(events, share_multi), n=len(frame),
                           note=f"Schoenfeld's formula with {events} payments and {share_multi:.1%} of projects "
                                f"in more than one country; no adjustment"))

    start = "Implementation start date as published"
    start_groups = describe_groups(frame, "start_days", "started")
    tests += curve_tests(frame, start, days="start_days", happened="started")
    one = frame[frame[MULTI] == 0]
    island = "Small island developing States, one-country projects"
    island_groups = pd.DataFrame([describe(part["days"], part["paid"], label)
                                  for label, part in (("One country, small island developing State",
                                                       one[one["sids"] == 1]),
                                                      ("One country, not a small island developing State",
                                                       one[one["sids"] == 0]))])
    tests += curve_tests(one, island, by="sids")

    models = pd.DataFrame(model_rows, columns=["model", "kind", "term", "label", "ratio", "lower", "upper", "p",
                                               "coef", "std_error", "ph_rho", "ph_p", "rows", "events"])
    same_day = (frame.assign(group=frame[MULTI].map(lambda v: GROUP_NAMES[int(v)]))
                .groupby(["period", "group"], sort=True)
                .agg(projects=("ref", "size"), started=("started", "sum"), same_day=("same_day_start", "sum"))
                .reset_index())
    facts = {"cutoff": cutoff, "downloaded": downloaded, "projects_in_download": len(summary),
             "analysed": len(frame), "paid": events, "waiting": int((~frame["paid"]).sum()),
             "left_out": frame.attrs.get("left_out", 0), "multi": int(frame[MULTI].sum()),
             "single": int((frame[MULTI] == 0).sum()),
             "longest_wait_so_far": float(frame.loc[~frame["paid"], "days"].max()) if (~frame["paid"]).any() else NAN,
             "tied_event_days": int(frame.loc[frame["paid"], "days"].duplicated().sum()),
             "mature": len(mature(frame, cutoff)), "ols": ols_facts, "notes": notes,
             "same_day_starts": int(frame["same_day_start"].sum()), "started": int(frame["started"].sum())}
    return {"facts": facts, "frame": frame, "population": population(summary, frame), "groups": groups,
            "curves": curves(frame), "tests": pd.DataFrame(tests), "models": models,
            "sensitivity": sensitivity(summary, frame, cutoff, downloaded), "split_points": split_points(frame),
            "start_groups": start_groups, "same_day": same_day, "island_groups": island_groups}
