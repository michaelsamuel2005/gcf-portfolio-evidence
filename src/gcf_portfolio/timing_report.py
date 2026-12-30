"""The Part B report, written from the result tables.

Every number in the report is taken from the tables at run time, and every sentence that states a finding is
chosen by the numbers, so the same code run on a later download gives a report that is true of that download.
"""
from __future__ import annotations

import math
import platform
from importlib import metadata

import pandas as pd

from .report import ATTRIBUTION, LABEL
from .timing import (ADJUSTERS, GROUP_NAMES, MATURE_DAYS, MIN_EVENTS_PER_TERM, WINDOWS)

MAIN = "First payment"
START = "Implementation start date as published"
ISLAND = "Small island developing States, one-country projects"
ONE, MANY = GROUP_NAMES[0], GROUP_NAMES[1]
ALPHA = 0.05
FIGURES = {"curves": "figures/part_b_first_payment_curves.png", "ratios": "figures/part_b_hazard_ratios.png",
           "medians": "figures/part_b_medians_by_period.png"}


# ----------------------------------------------------------------------------------------------- formatting

def _ok(value) -> bool:
    return value is not None and not pd.isna(value) and math.isfinite(float(value))


def _days(value) -> str:
    """Days as a whole number; a median that falls midway between two days keeps its half."""
    if not _ok(value):
        return "not reached"
    value = float(value)
    return f"{value:,.0f}" if value == int(value) or abs(value) >= 10_000 else f"{value:,.1f}"


def _pct(value, digits: int = 0) -> str:
    return f"{100 * float(value):.{digits}f}%" if _ok(value) else "n/a"


def _ratio(value) -> str:
    return f"{float(value):.2f}" if _ok(value) else "n/a"


def _p(value) -> str:
    if not _ok(value):
        return "p not available"
    value = float(value)
    if value < 0.001:
        return "p < 0.001"
    return f"p = {value:.3f}" if value < 0.1 else f"p = {value:.2f}"


def _pcell(value) -> str:
    return _p(value).replace("p = ", "").replace("p ", "")


def _between(lower, upper, fmt=_ratio) -> str:
    return f"{fmt(lower)} to {fmt(upper)}"


def _table(header: list, rows: list) -> list:
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return lines + [""]


def _date(value) -> str:
    value = pd.Timestamp(value)
    return f"{value.day} {value:%B %Y}"


# ------------------------------------------------------------------------------------------------- look-ups

def _group(groups: pd.DataFrame, group: str, period: str = "All periods") -> dict:
    found = groups[(groups["group"] == group) & (groups["period"] == period)]
    return found.iloc[0].to_dict() if len(found) else {}


def _test(tests: pd.DataFrame, analysis: str, start: str) -> dict:
    found = tests[(tests["analysis"] == analysis) & tests["test"].str.startswith(start)]
    return found.iloc[0].to_dict() if len(found) else {}


def _term(models: pd.DataFrame, model: str, term: str) -> dict:
    found = models[(models["model"] == model) & (models["term"] == term)]
    return found.iloc[0].to_dict() if len(found) else {}


def _estimate(row: dict) -> str:
    """'0.47 (95% interval 0.28 to 0.79, p = 0.004)' for one model row."""
    if not row:
        return "not estimated"
    return f"{_ratio(row['ratio'])} (95% interval {_between(row['lower'], row['upper'])}, {_p(row['p'])})"


def _clear(p) -> bool:
    return _ok(p) and float(p) < ALPHA


def versions() -> str:
    names = ("pandas", "numpy", "scipy", "statsmodels", "matplotlib")
    return f"Python {platform.python_version()}, " + ", ".join(f"{name} {metadata.version(name)}" for name in names)


def figure_titles(results: dict) -> dict:
    """Titles that say what the figures show, worded from the results."""
    tests, groups = results["tests"], results["groups"]
    year = _test(tests, MAIN, f"Difference in share paid within {WINDOWS[0]} days")
    if year and _clear(year["p"]):
        fewer = "fewer" if year["estimate"] < 0 else "more"
        curves = f"With more than one country, {fewer} projects have a first payment within a year"
    else:
        curves = "First payments by days since approval: no clear difference within a year"
    periods = sorted(set(groups["period"]) - {"All periods"})
    pairs = [(_group(groups, MANY, period).get("km_median"), _group(groups, ONE, period).get("km_median"))
             for period in periods]
    pairs = [(a, b) for a, b in pairs if _ok(a) and _ok(b)]
    if pairs and all(a > b for a, b in pairs):
        medians = "In every approval period the median wait is longer with more than one country"
    elif pairs and all(a < b for a, b in pairs):
        medians = "In every approval period the median wait is shorter with more than one country"
    else:
        medians = "Median wait to first payment, by approval period and number of countries"
    return {"curves": curves, "medians": medians,
            "ratios": "Rate of first payment between projects that are otherwise alike"}


# ----------------------------------------------------------------------------------------------- the report

def _short_answer(results: dict) -> list:
    groups, tests, models = results["groups"], results["tests"], results["models"]
    one, many = _group(groups, ONE), _group(groups, MANY)
    out = []

    logrank = _test(tests, MAIN, "Log-rank test")
    if _ok(many.get("km_median")) and _ok(one.get("km_median")) and _ok(logrank.get("p")):
        word = ("longer" if many["km_median"] > one["km_median"] else
                "shorter" if many["km_median"] < one["km_median"] else "equally long")
        verdict = ("a gap this large would be unusual if the two groups really waited equally long"
                   if _clear(logrank["p"]) else "a gap this large could easily arise by chance")
        out.append(
            f"- **Projects in more than one country waited {word} for their first payment.** The estimated median "
            f"wait is {_days(many['km_median'])} days (95% interval "
            f"{_between(many['km_median_lower'], many['km_median_upper'], _days)}) against "
            f"{_days(one['km_median'])} days ({_between(one['km_median_lower'], one['km_median_upper'], _days)}) "
            f"for projects in one country. Log-rank test: {_p(logrank['p'])}, so {verdict}.")
    else:
        out.append("- The two groups could not be compared: too few payments in one of them.")
        return out

    shares = [(window, _test(tests, MAIN, f"Difference in share paid within {window} days")) for window in WINDOWS]
    shares = [(window, row) for window, row in shares if row]
    if shares:
        first_window, first = shares[0]
        last_window, last = shares[-1]
        sentence = (
            f"- **The gap is {'clear' if _clear(first['p']) else 'not clear'} in the first year"
            f"{' and not at three years' if len(shares) > 1 and not _clear(last['p']) else ''}.** Within "
            f"{first_window} days of approval {_pct(many[f'share_{first_window}'])} of projects in more than one "
            f"country had a first payment, against {_pct(one[f'share_{first_window}'])} of projects in one country "
            f"(difference {100 * first['estimate']:+.0f} percentage points, 95% interval "
            f"{100 * first['lower']:+.0f} to {100 * first['upper']:+.0f}, {_p(first['p'])}).")
        if len(shares) > 1:
            sentence += (f" Within {last_window:,} days it was {_pct(many[f'share_{last_window}'])} against "
                         f"{_pct(one[f'share_{last_window}'])} ({_p(last['p'])}).")
        out.append(sentence)

    early = _term(models, "Adjusted, cut at one year", "multi_first_year")
    late = _term(models, "Adjusted, cut at one year", "multi_later")
    whole = _term(models, "Adjusted", "multi")
    change = _test(tests, MAIN, "Adjusted, cut at one year")
    if early and late:
        differ = ("The two ratios differ" if _clear(change.get("p")) else "The two ratios do not clearly differ")
        out.append(
            f"- **Between projects that are otherwise alike, the difference is "
            f"{'a first-year difference' if _clear(early['p']) and not _clear(late['p']) else 'as follows'}.** "
            f"Holding sector, size, access, safeguards risk, theme and approval period constant, projects in more "
            f"than one country received their first payment at {_ratio(early['ratio'])} times the daily rate of "
            f"one-country projects in days 1 to 365 (95% interval {_between(early['lower'], early['upper'])}, "
            f"{_p(early['p'])}) and at {_ratio(late['ratio'])} times the rate from day 366 "
            f"({_between(late['lower'], late['upper'])}, {_p(late['p'])}). {differ} ({_p(change.get('p'))}).")
    if whole:
        drift = ("the check of that model says the ratio changes over time, so this single figure averages two "
                 "different periods and should not be read alone" if _clear(whole.get("ph_p")) else
                 "the check of that model shows no sign that the ratio changes over time")
        out.append(
            f"- **As one figure for the whole wait, the adjusted ratio is {_ratio(whole['ratio'])}** (95% interval "
            f"{_between(whole['lower'], whole['upper'])}, {_p(whole['p'])}); {drift} (check: "
            f"{_p(whole.get('ph_p'))}).")

    rank = _test(tests, MAIN, "Spearman correlation: days to first payment and number of countries")
    if _ok(rank.get("estimate")):
        reading = ("more countries go with a longer wait" if _clear(rank["p"]) and rank["estimate"] > 0 else
                   "more countries go with a shorter wait" if _clear(rank["p"]) else
                   "no clear link between the number of countries and the wait")
        bands = [_term(models, "Adjusted, by number of countries", term)
                 for term in ("countries_2_5", "countries_6_10", "countries_11_up")]
        by_band = ("" if not all(bands) else
                   " In the adjusted model, against one-country projects: "
                   + "; ".join(f"{b['label'].split(' (')[0]} {_ratio(b['ratio'])} "
                               f"({_between(b['lower'], b['upper'])})" for b in bands) + ".")
        out.append(
            f"- **Among projects with more than one country, {reading}.** Rank correlation between number of "
            f"countries and days to first payment: {rank['estimate']:+.2f} (95% interval "
            f"{rank['lower']:+.2f} to {rank['upper']:+.2f}, {_p(rank['p'])}, {int(rank['n'])} paid projects)."
            f"{by_band}")

    others = models[(models["model"] == "Adjusted, cut at one year") & models["term"].isin(ADJUSTERS)
                    & (models["p"] < ALPHA)]
    if len(others):
        listed = "; ".join(f"{r['label'].lower()}: {_ratio(r['ratio'])} ({_between(r['lower'], r['upper'])})"
                           for r in others.to_dict("records"))
        out.append(f"- **Other characteristics that go with a different rate in the same model:** {listed}.")
    elif early:
        out.append("- No other characteristic in the same model goes with a clearly different rate.")
    return out


def _group_tables(groups: pd.DataFrame, names: list) -> list:
    found = [(name, _group(groups, name)) for name in names]
    found = [(name, g) for name, g in found if g]
    waits = [[name, g["projects"], g["paid"], g["waiting"], _days(g["paid_median"]),
              f"{_days(g['km_median'])} ({_between(g['km_median_lower'], g['km_median_upper'], _days)})"]
             for name, g in found]
    lines = _table(["", "Projects", "Paid", "Still waiting", "Median of finished waits (days)",
                    "Estimated median wait (days), 95% interval"], waits)
    shares = []
    for name, g in found:
        row = [name]
        for window in WINDOWS:
            row.append(f"{_pct(g[f'share_{window}'])} "
                       f"({_between(g[f'share_{window}_lower'], g[f'share_{window}_upper'], _pct)})"
                       if _ok(g[f"share_{window}"]) else "n/a")
        mean, se = g[f"rmst_{WINDOWS[-1]}"], g[f"rmst_{WINDOWS[-1]}_se"]
        row.append(f"{mean:,.0f} days (standard error {se:.0f})" if _ok(mean) else "n/a")
        shares.append(row)
    return lines + _table([""] + [f"Paid within {window:,} days (95% interval)" for window in WINDOWS]
                          + [f"Average wait within {WINDOWS[-1]:,} days"], shares)


def _period_table(groups: pd.DataFrame) -> list:
    periods = sorted(set(groups["period"]) - {"All periods"})
    rows = []
    for period in periods:
        row = [period]
        for name in (ONE, MANY):
            g = _group(groups, name, period)
            row += ([f"{g['projects']} ({g['paid']} paid)", f"{_days(g['km_median'])} "
                     f"({_between(g['km_median_lower'], g['km_median_upper'], _days)})"] if g else ["0", "n/a"])
        rows.append(row)
    return _table(["Approval period", f"{ONE}: projects", "Estimated median wait (days), 95% interval",
                   f"{MANY}: projects", "Estimated median wait (days), 95% interval"], rows)


def _model_rows(models: pd.DataFrame, model: str, terms: list = None) -> list:
    rows = models[models["model"] == model]
    if terms is not None:
        rows = rows[rows["term"].isin(terms)]
    return [[r["label"], _ratio(r["ratio"]), _between(r["lower"], r["upper"]), _pcell(r["p"])]
            for r in rows.to_dict("records")]


def render(snapshot: str, results: dict) -> str:
    f, groups, tests, models = results["facts"], results["groups"], results["tests"], results["models"]
    one, many, everyone = _group(groups, ONE), _group(groups, MANY), _group(groups, "All projects")
    lines = [f"# Part B: time from Board approval to first payment, download of {_date(f['downloaded'])}", "",
             f"> {LABEL} {ATTRIBUTION}", "",
             "This page is written by `python -m gcf_portfolio.part_b`. Every number comes from the tables next to "
             "it (`part_b_*.csv`), and each sentence that states a finding is chosen by the numbers.", ""]

    lines += ["## The question", "",
              "Do projects that cover more than one country wait longer for their first payment than projects in "
              "one country? And is there still a difference between projects that are alike in sector, size, "
              "access, safeguards risk, theme and approval period?", "",
              "## Short answer", ""]
    lines += _short_answer(results)
    lines += ["",
              "These are associations in public data, not effects of having more than one country. Projects were "
              "not assigned to the two groups at random, and the public data does not record everything that "
              "shapes the time to a first payment.", "",
              f"![{results['titles']['curves']}]({FIGURES['curves']})", ""]

    lines += ["## Data and definitions", "",
              f"- **Projects.** The download has {f['projects_in_download']} projects. The analysis uses the "
              f"{f['analysed']} whose status is Approved, Under Implementation or Completed: {f['single']} in one "
              f"country and {f['multi']} in more than one. Lapsed and discontinued projects are left out here and "
              f"brought back in a check below."
              + (f" {f['left_out']} more were left out because a date made the wait negative." if f["left_out"]
                 else ""),
              "- **Start of the wait.** The day of Board approval.",
              "- **End of the wait.** The first payment: the earliest disbursement row with an amount above zero.",
              f"- **Cut-off.** {_date(f['cutoff'])}, the latest effective date among all disbursement rows of the "
              f"download (never later than the day of the download). {f['paid']} projects had a first payment by "
              f"then. The other {f['waiting']} were still "
              f"waiting and are counted as waiting for exactly as long as they had been observed"
              + (f" (the longest for {_days(f['longest_wait_so_far'])} days)." if _ok(f["longest_wait_so_far"])
                 else "."),
              "- **Characteristics.** Sector (public or private), size (micro or small, medium, large), access "
              "(direct or international entity), safeguards risk (low: Category C or I-3; medium: B or I-2; high: "
              "A or I-1), theme, and approval period (2015-2018, 2019-2021, 2022-2024, 2025 on).", ""]
    lines += _table(["Status", "Projects in the download", "In the analysis", "Paid", "Still waiting"],
                    [[r["status"], r["projects"], r["analysed"], r["paid"], r["waiting"]]
                     for r in results["population"].to_dict("records")])

    lines += ["## Why the projects still waiting must be counted", "",
              f"The median of the {f['paid']} finished waits is {_days(everyone.get('paid_median'))} days. That "
              f"figure leaves out the {f['waiting']} projects still waiting, so it is too low. The Kaplan-Meier "
              f"estimate keeps each of them for as long as it was observed and gives a median of "
              f"{_days(everyone.get('km_median'))} days. All medians and shares below are Kaplan-Meier estimates "
              f"unless they are called finished waits.", "",
              "## 1. How long the two groups waited", ""]
    lines += _group_tables(groups, ["All projects", ONE, MANY])
    shapiro = _test(tests, MAIN, "Shapiro-Wilk")
    if shapiro:
        lines += [f"The finished waits are not bell-shaped, in days or in log days (Shapiro-Wilk test on log days: "
                  f"W = {shapiro['statistic']:.2f}, {_p(shapiro['p'])}; {shapiro['note']}). The tests below "
                  f"therefore use ranks and the order of the payments, not means.", ""]
    lines += [f"![{results['titles']['medians']}]({FIGURES['medians']})", ""]
    lines += _period_table(groups)

    lines += ["## 2. Is the difference more than chance?", ""]
    rows = []
    for start in ("Log-rank test", "Gehan-Breslow", "Log-rank test within approval periods"):
        t = _test(tests, MAIN, start)
        if t and _ok(t["statistic"]):
            rows.append([t["test"], f"chi-square {t['statistic']:.2f} on {int(t['df'])} degree of freedom",
                         _pcell(t["p"])])
    for window in WINDOWS:
        t = _test(tests, MAIN, f"Difference in share paid within {window} days")
        if t:
            rows.append([f"Share paid within {window:,} days, more than one country minus one country",
                         f"{100 * t['estimate']:+.1f} percentage points "
                         f"({100 * t['lower']:+.1f} to {100 * t['upper']:+.1f})", _pcell(t["p"])])
    t = _test(tests, MAIN, "Difference in average wait")
    if t:
        rows.append([f"Average wait within {WINDOWS[-1]:,} days, more than one country minus one country",
                     f"{t['estimate']:+.0f} days ({t['lower']:+.0f} to {t['upper']:+.0f})", _pcell(t["p"])])
    mw = _test(tests, MAIN, "Mann-Whitney")
    if mw and _ok(mw["p"]):
        rows.append([f"Mann-Whitney rank-sum test on finished waits of projects approved at least "
                     f"{MATURE_DAYS:,} days before the cut-off ({int(mw['n'])} projects)",
                     f"chance that a project in more than one country waited longer: "
                     f"{mw['estimate']:.2f} ({mw['lower']:.2f} to {mw['upper']:.2f}); 0.50 would mean no difference",
                     _pcell(mw["p"])])
    lines += _table(["Test", "Result (95% interval)", "p"], rows)
    power = _test(tests, MAIN, "Smallest hazard ratio")
    lines += ["The log-rank test weighs all days equally. The Gehan-Breslow test is the Wilcoxon rank-sum test "
              "extended to projects still waiting, and it weighs the early days more, when most projects are "
              "still waiting."
              + (f" With {f['paid']} payments, a comparison of these two groups would detect a daily rate about "
                 f"{_pct(1 - power['estimate'])} lower (hazard ratio {_ratio(power['estimate'])}) eight times in "
                 f"ten; smaller differences can be missed." if power and _ok(power["estimate"]) else ""), ""]

    lines += ["## 3. Between projects that are otherwise alike", "",
              "A Cox regression compares the daily rate of first payment between groups. A hazard ratio of 0.50 "
              "means half the daily rate, so a longer wait; 1.00 means no difference. Projects are compared within "
              "their approval period, so that no assumption is made about how the periods differ.", ""]
    rows = []
    for model, term, label in (("Unadjusted", "multi", "No other characteristic held constant"),
                               ("Within approval periods", "multi", "Within approval periods"),
                               ("Adjusted", "multi", "Within approval periods, holding sector, size, access, "
                                                     "safeguards risk and theme constant")):
        r = _term(models, model, term)
        if r:
            rows.append([label, _ratio(r["ratio"]), _between(r["lower"], r["upper"]), _pcell(r["p"]),
                         _pcell(r["ph_p"])])
    if rows:
        lines += ["More than one country against one country, as one ratio for the whole wait:", ""]
        lines += _table(["Model", "Hazard ratio", "95% interval", "p", "Check that the ratio is steady over time: p"],
                        rows)
        adjusted = models[(models["model"] == "Adjusted") & models["term"].isin(ADJUSTERS)]
        unsteady = adjusted[adjusted["ph_p"] < ALPHA]["label"].tolist()
        lines += ["A small p in the last column means the ratio is not steady over time (test of scaled Schoenfeld "
                  "residuals against the rank of time). Where that is so, one ratio for the whole wait is an "
                  "average of different periods, and the model below, which allows one ratio for days 1 to 365 and "
                  "another from day 366, is the one to read."
                  + ((" The same check on the other terms of the adjusted model is below 0.05 for: "
                      + "; ".join(unsteady) + ".") if unsteady else
                     " For the other terms of the adjusted model the same check gives no p below 0.05."), ""]
    cut = "Adjusted, cut at one year"
    if len(models[models["model"] == cut]):
        lines += [f"![{results['titles']['ratios']}]({FIGURES['ratios']})", ""]
        lines += _table(["Term", "Hazard ratio", "95% interval", "p"], _model_rows(models, cut))
        note = f["notes"].get(cut, "")
        lines += [f"{f['analysed']} projects, {f['paid']} payments."
                  + (f" Note: {note}." if note else "")
                  + f" For {f['tied_event_days']} payments the number of days is shared with another project; tied "
                    f"days are handled with Efron's method.", ""]
    else:
        lines += [f"The adjusted model was not fitted: {f['notes'].get(cut) or f['notes'].get('Adjusted', '')}. "
                  f"A model needs at least {MIN_EVENTS_PER_TERM} payments for each term.", ""]

    rows = _model_rows(models, "Adjusted, by number of countries",
                       ["countries_2_5", "countries_6_10", "countries_11_up"])
    if rows:
        lines += ["### Does the number of countries matter?", "",
                  "The same adjusted model with the projects in more than one country divided by their number of "
                  "countries:", ""]
        lines += _table(["Term", "Hazard ratio", "95% interval", "p"], rows)

    ols = f.get("ols") or {}
    r = _term(models, "Log of days (least squares)", "multi")
    if r and ols:
        lines += ["### A second model as a check", "",
                  f"Ordinary least squares on the log of days, for the {ols['n']} paid projects approved at least "
                  f"{MATURE_DAYS:,} days before the cut-off, with the same characteristics and a term for each "
                  f"approval year: projects in more than one country waited {_ratio(r['ratio'])} times as long "
                  f"(95% interval {_between(r['lower'], r['upper'])}, {_p(r['p'])}). "
                  f"{ols['still_waiting']} of the {ols['mature']} projects of that age are still waiting and are "
                  f"not in this model, which is why it is a check and not the main result. R-squared "
                  f"{ols['r_squared']:.2f}; residuals close to a bell shape (Jarque-Bera {_p(ols['jarque_bera_p'])})"
                  f"; unequal spread tested with Breusch-Pagan ({_p(ols['breusch_pagan_p'])}) and allowed for with "
                  f"robust (HC3) standard errors; largest variance inflation factor {ols['max_vif']:.1f}.", ""]

    lines += ["## 4. Rank correlations", ""]
    rows = []
    for t in tests[(tests["analysis"] == MAIN) & tests["test"].str.startswith("Spearman")].to_dict("records"):
        if _ok(t["estimate"]):
            what = t["test"].replace("Spearman correlation: ", "")
            rows.append([what[0].upper() + what[1:], f"{t['estimate']:+.2f}",
                         f"{t['lower']:+.2f} to {t['upper']:+.2f}", _pcell(t["p"]), int(t["n"]),
                         t["note"] or ""])
    lines += _table(["Spearman rank correlation of", "rho", "95% interval", "p", "Projects", "Caution"], rows)

    lines += ["## 5. Does the result depend on the choices made?", "",
              "The adjusted model again, each time with one choice changed. Ratios are for more than one country "
              "against one country.", ""]
    rows = [[r["variant"], r["projects"], r["paid"],
             f"{_ratio(r['first_year'])} ({_between(r['first_year_lower'], r['first_year_upper'])})",
             f"{_ratio(r['later'])} ({_between(r['later_lower'], r['later_upper'])})",
             f"{_ratio(r['hr'])} ({_between(r['hr_lower'], r['hr_upper'])})"]
            for r in results["sensitivity"].to_dict("records")]
    lines += _table(["Choice", "Projects", "Paid", "Ratio in days 1 to 365 (95% interval)",
                     "Ratio from day 366 (95% interval)", "One ratio for the whole wait (95% interval)"], rows)
    lines += ["The cut after day 365 is a round figure set in the code, not picked from the results. With other "
              "cut days:", ""]
    rows = [[f"after day {r['cut_after_day']}",
             f"{_ratio(r['before_hr'])} ({_between(r['before_lower'], r['before_upper'])})",
             r["before_events_multi"],
             f"{_ratio(r['after_hr'])} ({_between(r['after_lower'], r['after_upper'])})", r["after_events_multi"],
             _pcell(r["difference_p"])] for r in results["split_points"].to_dict("records")]
    lines += _table(["Cut", "Ratio before the cut (95% interval)",
                     "Payments before the cut, more than one country", "Ratio after the cut (95% interval)",
                     "Payments after the cut, more than one country", "Do the two ratios differ? p"], rows)

    lines += ["## 6. Two further looks", "",
              "### Implementation start date as published", ""]
    s_one, s_many = _group(results["start_groups"], ONE), _group(results["start_groups"], MANY)
    start_test = _test(tests, START, "Log-rank test")
    start_within = _test(tests, START, "Log-rank test within approval periods")
    if s_one and s_many:
        lines += [f"The download also gives an implementation start date. For {f['same_day_starts']} of the "
                  f"{f['started']} projects that have one, it is the day of approval, and the source does not say "
                  f"whether that records an event on that day. Taken as published, the estimated median from "
                  f"approval to that date is {_days(s_many['km_median'])} days with more than one country and "
                  f"{_days(s_one['km_median'])} days with one (log-rank {_p(start_test.get('p'))}; within approval "
                  f"periods {_p(start_within.get('p'))}). Dates equal to the approval day, by approval period:", ""]
        lines += _table(["Approval period", "Group", "Projects", "With a start date", "Start date is the approval day"],
                        [[r["period"], r["group"], r["projects"], r["started"], r["same_day"]]
                         for r in results["same_day"].to_dict("records")])
    lines += ["### Small island developing States", ""]
    island = results["island_groups"]
    yes = _group(island, "One country, small island developing State")
    no = _group(island, "One country, not a small island developing State")
    island_test = _test(tests, ISLAND, "Log-rank test")
    sids = _term(models, "Adjusted, with small island developing States", "sids")
    if yes and no:
        lines += [f"Among one-country projects, the {yes['projects']} in small island developing States have an "
                  f"estimated median wait of {_days(yes['km_median'])} days (95% interval "
                  f"{_between(yes['km_median_lower'], yes['km_median_upper'], _days)}) and the other "
                  f"{no['projects']} of {_days(no['km_median'])} days "
                  f"({_between(no['km_median_lower'], no['km_median_upper'], _days)}); log-rank "
                  f"{_p(island_test.get('p'))}."
                  + (f" In the adjusted model over all projects, having at least one small island developing State "
                     f"goes with a hazard ratio of {_estimate(sids)}." if sids else ""), ""]

    lines += ["## What this does and does not show", "",
              "- It describes one download of public data. The sources change, so a later download gives other "
              "figures.",
              "- It shows associations. It does not show that covering more than one country causes a later first "
              "payment: the two groups differ in ways the public data does not record.",
              "- A first payment is one milestone. It says nothing about what happened after it.",
              "- One comparison was chosen as the main one: the log-rank test of the two groups. The other tests "
              "and models explore it, and their p-values are not corrected for the number of comparisons.",
              "- It is not an evaluation of the Green Climate Fund or of any project or entity.", "",
              "## Methods", "",
              "- **Kaplan-Meier estimate** of the share still waiting, with Greenwood standard errors and 95% limits "
              "on the log(-log) scale; the median is the day on which the estimate falls below one half (midway "
              "between two payment days if exactly one half is left between them), with Brookmeyer-Crowley limits.",
              f"- **Average wait within {WINDOWS[-1]:,} days** (restricted mean): the area under the Kaplan-Meier "
              f"curve up to that day.",
              "- **Log-rank and Gehan-Breslow tests** (statsmodels `survdiff`), also stratified by approval period.",
              "- **Cox regression** (statsmodels `PHReg`), Efron's method for tied days, approval period as strata. "
              "The check of proportional hazards is Grambsch and Therneau's test with the rank of time. For the "
              "model with two ratios every wait is cut after day 365.",
              "- **Mann-Whitney test** with the chance of a longer wait as effect size (Hanley-McNeil interval), "
              "**Spearman rank correlation** (interval by Fisher's z with Bonett and Wright's standard error), "
              "**Shapiro-Wilk test** (SciPy).",
              "- **Least squares on log days** (statsmodels `OLS`) with HC3 standard errors.",
              "- All intervals are 95% and all tests two-sided. The code is in `src/gcf_portfolio/survival.py` and "
              "`timing.py`; `tests/test_survival.py` checks the statistics against the published results of a "
              "textbook data set.",
              f"- Run with {versions()}.", "",
              "## Reproduce", "",
              "```", f"python -m gcf_portfolio.part_a --snapshot {snapshot}",
              f"python -m gcf_portfolio.part_b --snapshot {snapshot}",
              f"python -m gcf_portfolio.part_b --snapshot {snapshot} --check   # recompute and compare with the "
              f"saved tables", "```", ""]
    return "\n".join(lines)
