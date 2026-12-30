"""Part B: the waiting times are built correctly, and the analysis finds a pattern that was planted in made-up data."""
from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd
import pytest

import made_up
from gcf_portfolio import dictionary, survival, timing, timing_report

DAY = pd.Timestamp("2026-12-17")


def project(ref, status, approval, payment=None, start=None, cancelled=None, countries=1, **other) -> dict:
    row = {"ref": ref, "status": status, "approval_date": approval, "first_disbursement": payment,
           "implementation_start": start, "cancelled_date": cancelled, "n_countries": countries, "sector": "Public",
           "size": "Small", "access": "Direct", "risk_category": "Category B", "theme": "Adaptation",
           "gcf_instruments": "Grants", "ref_prefix": ref[:2], "any_sids": False, "gcf_funding": 1e7}
    row.update(other)
    return row


def summary_of(*rows) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    for column in ("approval_date", "first_disbursement", "implementation_start", "cancelled_date"):
        frame[column] = pd.to_datetime(frame[column])
    return dictionary.conform({"project_summary": frame}, strict=False)["project_summary"]


@pytest.fixture(scope="module")
def planted() -> dict:
    """The full analysis of the made-up portfolio with a planted first-year gap."""
    summary, disbursements = made_up.portfolio()
    return timing.analyse(summary, disbursements, "2026-12-28")


@pytest.fixture(scope="module")
def no_gap() -> dict:
    """The same made-up portfolio with nothing planted for the number of countries."""
    summary, disbursements = made_up.portfolio(gap=False, confounded=False)
    return timing.analyse(summary, disbursements, "2026-12-28")


def main_tests(results: dict) -> pd.DataFrame:
    tests = results["tests"]
    return tests[tests["analysis"] == "First payment"].set_index("test")


# ------------------------------------------------------------------------------------------- waiting times

def test_cutoff_is_the_latest_dated_row_but_never_after_the_download():
    rows = pd.DataFrame({"date_effective": pd.to_datetime(["2026-11-30", None, "2026-12-17"])})
    assert timing.cutoff_date(rows) == DAY
    assert timing.cutoff_date(rows, "2026-12-28") == DAY
    assert timing.cutoff_date(rows, "2026-12-01") == pd.Timestamp("2026-12-01")
    with pytest.raises(ValueError, match="no dated row"):
        timing.cutoff_date(pd.DataFrame({"date_effective": pd.to_datetime([None, None])}))


def test_a_paid_project_waits_until_its_payment_and_an_unpaid_one_until_the_cutoff():
    frame = timing.analysis_frame(summary_of(
        project("FP001", "Under Implementation", "2026-01-01", payment="2026-04-11", start="2026-02-01"),
        project("FP002", "Approved", "2026-10-18"),
        project("FP003", "Under Implementation", "2026-06-01", start="2026-06-01"),
        project("FP004", "Completed", "2020-01-01", payment="2027-01-05", start="2020-03-01")), DAY)
    waits = frame.set_index("ref")
    assert waits["days"].to_dict() == {"FP001": 100, "FP002": 60, "FP003": 199, "FP004": 2542}
    assert waits["paid"].to_dict() == {"FP001": True, "FP002": False, "FP003": False, "FP004": False}
    assert waits["start_days"].to_dict() == {"FP001": 31, "FP002": 60, "FP003": 0, "FP004": 60}
    assert waits["started"].tolist() == [True, False, True, True]
    assert waits["same_day_start"].tolist() == [False, False, True, False]     # a payment after the cut-off is not
    assert frame.attrs["left_out"] == 0                                        # yet known on the cut-off day


def test_lapsed_and_discontinued_projects_are_left_out_unless_asked_for():
    summary = summary_of(
        project("FP001", "Under Implementation", "2026-01-01", payment="2026-04-11"),
        project("FP002", "Lapsed", "2024-12-17"),
        project("FP003", "Discontinued", "2025-01-01", cancelled="2025-07-20"),
        project("FP004", "Discontinued", "2025-01-01", payment="2025-03-02", cancelled="2025-07-20"))
    assert timing.analysis_frame(summary, DAY)["ref"].tolist() == ["FP001"]
    everyone = timing.analysis_frame(summary, DAY, with_closed=True).set_index("ref")
    assert everyone["days"].to_dict() == {"FP001": 100, "FP002": 730, "FP003": 200, "FP004": 60}
    assert everyone["paid"].tolist() == [True, False, False, True]
    counts = timing.population(summary, timing.analysis_frame(summary, DAY)).set_index("status")
    assert counts.loc["Discontinued", ["projects", "analysed"]].tolist() == [2, 0]
    assert counts.loc["Under Implementation", ["projects", "analysed", "paid", "waiting"]].tolist() == [1, 1, 1, 0]


def test_a_wait_that_would_be_negative_is_left_out_and_counted():
    frame = timing.analysis_frame(summary_of(
        project("FP001", "Under Implementation", "2026-01-01", payment="2026-04-11"),
        project("FP002", "Under Implementation", "2026-03-01", payment="2026-02-01"),
        project("FP003", "Approved", "2027-02-01")), DAY)
    assert frame["ref"].tolist() == ["FP001"] and frame.attrs["left_out"] == 2


def test_characteristics_are_coded_against_the_named_base_group():
    frame = timing.analysis_frame(summary_of(
        project("FP001", "Approved", "2026-01-01", countries=1, size="Micro", risk_category="Category C"),
        project("FP002", "Approved", "2026-01-01", countries=4, sector="Private", size="Medium",
                access="International", risk_category="Intermediation 2", theme="Mitigation",
                gcf_instruments="Equity; Grants", any_sids=True),
        project("SAP03", "Approved", "2026-01-01", countries=12, size="Large", risk_category="Category A",
                theme="Cross-cutting", ref_prefix="SAP", gcf_instruments="Grants; Guarantees"),
        project("FP004", "Approved", "2026-01-01", size="Tiny", risk_category="Unrated", sector="Mixed")), DAY)
    f = frame.set_index("ref")
    assert f.loc["FP001", ["multi", "private", "size_medium", "size_large", "risk_medium", "risk_high"]].sum() == 0
    assert f.loc["FP002", ["multi", "private", "size_medium", "international", "risk_medium", "mitigation",
                           "non_grant", "sids", "countries_2_5"]].tolist() == [1] * 9
    assert f.loc["SAP03", ["size_large", "risk_high", "cross_cutting", "sap", "non_grant",
                           "countries_11_up"]].tolist() == [1] * 6
    assert f.loc["SAP03", ["countries_2_5", "countries_6_10", "risk_medium", "mitigation"]].sum() == 0
    unknown = f.loc["FP004", ["private", "size_medium", "size_large", "risk_medium", "risk_high"]]
    assert unknown.isna().all()                       # a value outside the known lists is missing, not "base group"
    assert frame["period"].tolist() == ["2025 on"] * 4


def test_mature_projects_were_approved_at_least_three_years_before_the_cutoff():
    frame = timing.analysis_frame(summary_of(project("FP001", "Approved", "2023-12-18"),
                                             project("FP002", "Approved", "2023-12-19")), DAY)
    assert timing.mature(frame, DAY)["ref"].tolist() == ["FP001"]


def test_description_is_plain_statistics_when_nobody_is_waiting():
    waits = np.array([100.0, 200, 300, 400, 500, 600, 700, 800])
    row = timing.describe(waits, np.ones(8, dtype=bool), "x")
    assert (row["projects"], row["paid"], row["waiting"]) == (8, 8, 0)
    assert row["paid_median"] == row["km_median"] == 450
    assert row["share_365"] == pytest.approx(3 / 8) and row["share_730"] == pytest.approx(7 / 8)
    assert math.isnan(row["share_1095"])                       # nobody was observed for three years
    assert math.isnan(row["rmst_1095"])
    waiting = timing.describe([100.0, 200, 1200, 1300], [True, True, False, False], "x")
    # the curve is 1 for 100 days, 3/4 for the next 100 and 1/2 for the remaining 895 days of the window
    assert waiting["share_1095"] == pytest.approx(0.5) and waiting["rmst_1095"] == pytest.approx(100 + 75 + 447.5)
    assert math.isnan(waiting["km_median_upper"]) and waiting["km_median"] == 200


# ---------------------------------------------------------------------------- the analysis as a whole

def test_the_planted_first_year_gap_is_found(planted):
    models = planted["models"].set_index(["model", "term"])
    early = models.loc[("Adjusted, cut at one year", "multi_first_year")]
    late = models.loc[("Adjusted, cut at one year", "multi_later")]
    assert early["upper"] < 1 and early["ratio"] < 0.5        # hardly any made-up payment in the first year
    assert late["lower"] > 1                                  # and a higher rate afterwards, as planted
    private = models.loc[("Adjusted, cut at one year", "private")]
    assert private["upper"] < 1                               # made-up private projects wait 1.6 times as long
    assert models.loc[("Adjusted", "multi"), "ph_p"] < 0.001  # the check sees that one ratio does not fit
    tests = main_tests(planted)
    assert tests.loc["Gehan-Breslow test (generalised Wilcoxon rank test)", "p"] < 0.001
    assert tests.loc["Difference in share paid within 365 days", "estimate"] < -0.2
    ratio = tests.loc["Adjusted, cut at one year: ratio from day 366 against ratio in days 1 to 365"]
    assert ratio["p"] < 0.001 and ratio["estimate"] == pytest.approx(late["ratio"] / early["ratio"])
    log_days = models.loc[("Log of days (least squares)", "private")]
    assert log_days["lower"] < 1.6 < log_days["upper"]        # the planted factor of 1.6 is recovered
    assert tests.loc["Difference in share paid within 1095 days", "p"] > 0.05       # the groups meet again


def test_nothing_is_found_where_nothing_was_planted(no_gap):
    models = no_gap["models"].set_index(["model", "term"])
    for key in (("Unadjusted", "multi"), ("Adjusted", "multi"), ("Adjusted, cut at one year", "multi_first_year"),
                ("Adjusted, cut at one year", "multi_later"), ("Log of days (least squares)", "multi")):
        assert models.loc[key, "lower"] < 1 < models.loc[key, "upper"]
    assert models.loc[("Adjusted", "multi"), "ph_p"] > 0.05
    tests = main_tests(no_gap)
    assert tests.loc["Log-rank test", "p"] > 0.05
    assert tests.loc["Adjusted, cut at one year: ratio from day 366 against ratio in days 1 to 365", "p"] > 0.05
    private = models.loc[("Log of days (least squares)", "private")]
    assert private["lower"] < 1.6 < private["upper"]          # the sector factor is still there, and still found


def test_a_difference_that_comes_from_sector_goes_when_sector_is_held_constant():
    # nothing is planted for the number of countries, but the made-up projects in more than one country are more
    # often private, and private projects wait longer
    results = timing.analyse(*made_up.portfolio(gap=False, confounded=True), "2026-12-28")
    models = results["models"].set_index(["model", "term"])
    assert models.loc[("Unadjusted", "multi"), "ratio"] < 0.9
    adjusted = models.loc[("Adjusted", "multi")]
    assert adjusted["lower"] < 1 < adjusted["upper"] and adjusted["ratio"] > models.loc[("Unadjusted", "multi"), "ratio"]


def test_every_table_of_the_analysis_is_complete(planted):
    f = planted["facts"]
    assert f["analysed"] == f["paid"] + f["waiting"] == f["single"] + f["multi"] == len(planted["frame"])
    assert f["cutoff"] == made_up.CUTOFF and f["left_out"] == 0
    groups = planted["groups"]
    assert groups["group"].tolist()[:3] == ["All projects", "One country", "More than one country"]
    assert groups.loc[1:2, "projects"].sum() == groups.loc[0, "projects"] == f["analysed"]
    assert set(groups["period"]) == {"All periods", "2015-2018", "2019-2021", "2022-2024", "2025 on"}
    by_period = groups[groups["period"] != "All periods"]
    assert by_period["projects"].sum() == f["analysed"] and by_period["paid"].sum() == f["paid"]
    assert len(planted["sensitivity"]) == 8 and planted["sensitivity"]["variant"].iloc[0] == "Main analysis"
    assert planted["sensitivity"]["projects"].iloc[2] > f["analysed"]         # lapsed and discontinued are back
    assert (planted["sensitivity"]["first_year"] < 1).all()
    assert planted["split_points"]["cut_after_day"].tolist() == [182, 365, 547, 730]
    assert (planted["population"].set_index("status").loc[["Lapsed", "Discontinued"], "analysed"] == 0).all()
    curves = planted["curves"]
    for _, curve in curves.groupby("group"):
        assert curve["day"].iloc[0] == 0 and curve["share_paid"].iloc[0] == 0
        assert curve["share_paid"].is_monotonic_increasing and curve["at_risk"].is_monotonic_decreasing
    assert planted["same_day"]["projects"].sum() == f["analysed"]
    assert planted["same_day"]["same_day"].sum() == f["same_day_starts"] <= f["started"]


def test_sensitivity_main_row_is_the_main_model(planted):
    main = planted["sensitivity"].iloc[0]
    models = planted["models"].set_index(["model", "term"])
    assert main["hr"] == pytest.approx(models.loc[("Adjusted", "multi"), "ratio"])
    assert main["first_year"] == pytest.approx(models.loc[("Adjusted, cut at one year", "multi_first_year"), "ratio"])
    cut = planted["split_points"].set_index("cut_after_day").loc[365]
    assert cut["before_hr"] == pytest.approx(main["first_year"]) and cut["after_hr"] == pytest.approx(main["later"])
    frame = planted["frame"]
    paid_multi = frame[frame["paid"] & (frame["multi"] == 1)]
    assert cut["before_events_multi"] == (paid_multi["days"] <= 365).sum()
    assert cut["before_events_multi"] + cut["after_events_multi"] == len(paid_multi)


def test_group_medians_agree_with_the_curves(planted):
    frame, groups = planted["frame"], planted["groups"].set_index(["group", "period"])
    many = frame[frame["multi"] == 1]
    table = survival.km_table(many["days"], many["paid"])
    row = groups.loc[("More than one country", "All periods")]
    assert row["km_median"] == survival.km_quantile(table)[0]
    assert row["share_365"] == pytest.approx(1 - survival.km_at(table, 365)["survival"])
    assert row["paid_median"] == np.median(many.loc[many["paid"], "days"])


def test_too_little_data_gives_notes_instead_of_models(tables):
    results = timing.analyse(tables["project_summary"], tables["disbursements"], "2026-12-28")
    assert results["models"].empty
    assert all("not fitted" in note for note in results["facts"]["notes"].values())
    assert results["facts"]["cutoff"] == pd.Timestamp("2026-12-28")       # the made-up download has a row dated 2031
    assert "not run: too few events" in results["tests"]["note"].iloc[0]
    results["titles"] = timing_report.figure_titles(results)
    text = timing_report.render("2026-12-28", results)
    assert "could not be compared" in text and "The adjusted model was not fitted" in text


def test_a_model_drops_projects_with_an_unknown_characteristic_and_says_so(planted):
    frame = planted["frame"].copy()
    frame.loc[frame.index[:7], "private"] = np.nan
    rows, details, note = timing.fit_cox(frame, ["multi", "private"], "x")
    assert note == "7 projects left out for a missing value" and rows[0]["rows"] == len(frame) - 7
    public = frame[frame["private"] == 0]
    rows, _, note = timing.fit_cox(public, ["multi", "private"], "x")
    assert [r["term"] for r in rows] == ["multi"] and "do not vary here: private" in note
    rows, details, note = timing.fit_cox(frame.head(25), ["multi"] + timing.ADJUSTERS, "x")
    assert rows == [] and details is None and "too few" in note


# ------------------------------------------------------------------------------------------- the report

def test_report_sentences_follow_the_numbers(planted, no_gap):
    for results in (planted, no_gap):
        results["titles"] = timing_report.figure_titles(results)
    found = timing_report.render("2026-12-28", planted)
    assert found.startswith("# Part B: time from Board approval to first payment, download of 28 December 2026")
    assert "Not GCF's internal data and not an official assessment" in found
    assert "**Projects in more than one country waited longer for their first payment.**" in found
    assert "**The gap is clear in the first year" in found and "The two ratios differ (p < 0.001)" in found
    assert "so this single figure averages two different periods and should not be read alone" in found
    assert planted["titles"]["curves"] == "With more than one country, fewer projects have a first payment within a year"
    nothing = timing_report.render("2026-12-28", no_gap)
    assert "a gap this large could easily arise by chance" in nothing
    assert "**The gap is not clear in the first year" in nothing
    assert "the check of that model shows no sign that the ratio changes over time" in nothing
    assert no_gap["titles"]["curves"].startswith("First payments by days since approval: no clear difference")
    for text in (found, nothing):
        assert "It is not an evaluation of the Green Climate Fund" in text
        assert not re.search(r"\bnan\b", text, flags=re.IGNORECASE)        # no missing value leaks into the text


def test_report_numbers_are_the_table_numbers(planted):
    planted["titles"] = timing_report.figure_titles(planted)
    text = timing_report.render("2026-12-28", planted)
    f, groups = planted["facts"], planted["groups"].set_index(["group", "period"])
    many = groups.loc[("More than one country", "All periods")]
    assert f"uses the {f['analysed']} whose status is" in text
    assert f"| More than one country | {many['projects']:.0f} | {many['paid']:.0f} | {many['waiting']:.0f} |" in text
    assert f"The estimated median wait is {many['km_median']:,.0f} days" in text
    early = planted["models"].set_index(["model", "term"]).loc[("Adjusted, cut at one year", "multi_first_year")]
    assert (f"| More than one country, days 1 to 365 after approval | {early['ratio']:.2f} | "
            f"{early['lower']:.2f} to {early['upper']:.2f} |") in text
