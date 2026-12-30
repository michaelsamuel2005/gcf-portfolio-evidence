"""The waiting-time statistics, checked against a data set whose results are printed in textbooks.

The data are the remission times in weeks of 42 leukaemia patients, half given the drug 6-MP and half a placebo
(Freireich and others, 1963), used as a worked example by Cox (1972), Kalbfleisch and Prentice, and Kleinbaum and
Klein. The values asserted here are the published ones: the Kaplan-Meier steps of the 6-MP group, the log-rank
statistic of 16.79, and the Cox coefficient of 1.572 (Efron) or 1.509 (Breslow).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from gcf_portfolio import survival

DRUG_WEEKS = [6, 6, 6, 6, 7, 9, 10, 10, 11, 13, 16, 17, 19, 20, 22, 23, 25, 32, 32, 34, 35]
DRUG_ENDED = [1, 1, 1, 0, 1, 0, 1, 0, 0, 1, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0]
PLACEBO_WEEKS = [1, 1, 2, 2, 3, 4, 4, 5, 5, 8, 8, 8, 8, 11, 11, 12, 12, 15, 17, 22, 23]
WEEKS = np.array(DRUG_WEEKS + PLACEBO_WEEKS, dtype=float)
ENDED = np.array(DRUG_ENDED + [1] * 21, dtype=bool)
PLACEBO = np.array([0] * 21 + [1] * 21)


def test_kaplan_meier_steps_match_the_textbook():
    table = survival.km_table(DRUG_WEEKS, DRUG_ENDED)
    assert table["time"].tolist() == [6, 7, 10, 13, 16, 22, 23]
    assert table["at_risk"].tolist() == [21, 17, 15, 12, 11, 7, 6]
    assert table["events"].tolist() == [3, 1, 1, 1, 1, 1, 1]
    assert table["survival"].round(3).tolist() == [0.857, 0.807, 0.753, 0.690, 0.627, 0.538, 0.448]
    assert table["std_error"].round(4).tolist() == [0.0764, 0.0869, 0.0963, 0.1068, 0.1141, 0.1282, 0.1346]


def test_kaplan_meier_limits_stay_between_0_and_1_and_contain_the_estimate():
    for weeks, ended in ((DRUG_WEEKS, DRUG_ENDED), (PLACEBO_WEEKS, [1] * 21)):
        table = survival.km_table(weeks, ended)
        assert ((table["lower"] >= 0) & (table["upper"] <= 1)).all()
        assert ((table["lower"] <= table["survival"]) & (table["survival"] <= table["upper"])).all()
    assert table.iloc[-1][["survival", "lower", "upper"]].tolist() == [0, 0, 0]      # everyone on placebo relapsed


def test_kaplan_meier_agrees_with_statsmodels():
    from statsmodels.duration.survfunc import SurvfuncRight
    theirs = SurvfuncRight(np.array(DRUG_WEEKS, dtype=float), np.array(DRUG_ENDED))
    ours = survival.km_table(DRUG_WEEKS, DRUG_ENDED)
    assert np.allclose(ours["survival"], theirs.surv_prob) and np.allclose(ours["std_error"], theirs.surv_prob_se)


def test_median_and_its_limits():
    assert survival.km_quantile(survival.km_table(PLACEBO_WEEKS, [1] * 21)) == (8, 4, 11)
    median, lower, upper = survival.km_quantile(survival.km_table(DRUG_WEEKS, DRUG_ENDED))
    assert (median, lower) == (23, 13) and math.isnan(upper)        # the upper curve never comes down to one half


def test_a_quantile_that_is_not_reached_is_missing():
    # one event among four: the curve stays at 3/4, so the median is not reached; only a lower limit can be given
    median, lower, upper = survival.km_quantile(survival.km_table([5, 6, 7, 8], [1, 0, 0, 0]), 0.5)
    assert math.isnan(median) and lower == 5 and math.isnan(upper)
    assert survival.km_table([5, 6], [0, 0]).empty


def test_without_waiting_cases_the_median_is_the_ordinary_median():
    # exactly half are left from day 2 to day 3, so the median lies midway, as for any even number of values
    assert survival.km_quantile(survival.km_table([1, 2, 3, 4], [1, 1, 1, 1]), 0.5)[0] == 2.5
    rng = np.random.default_rng(11)
    for n in (9, 10, 31, 32):
        waits = rng.permutation(np.arange(1, n + 1) * 7.0)
        table = survival.km_table(waits, np.ones(n))
        assert survival.km_quantile(table, 0.5)[0] == np.median(waits)
    # a half that is reached on the last event day has no later day to average with
    assert survival.km_quantile(survival.km_table([1, 2, 5, 6], [1, 1, 0, 0]), 0.5)[0] == 2


def test_estimate_on_a_given_day():
    table = survival.km_table(DRUG_WEEKS, DRUG_ENDED)
    assert survival.km_at(table, 5) == {"survival": 1.0, "std_error": 0.0, "lower": 1.0, "upper": 1.0}
    assert round(survival.km_at(table, 12)["survival"], 3) == 0.753
    assert survival.at_risk(DRUG_WEEKS, [0, 10, 36]) == [21, 15, 0]


def test_restricted_mean_is_the_area_under_the_curve():
    # waits 2, 4+, 6: the curve is 1 until day 2, then 2/3 until day 6; up to day 5 the area is 2 + 3 * 2/3 = 4
    mean, se = survival.rmst([2, 4, 6], [1, 0, 1], 5)
    assert mean == pytest.approx(4)
    assert se == pytest.approx(2 * math.sqrt(1 / 6))                 # area after day 2 is 2; d / (n (n - d)) = 1/6
    # without waiting cases the standard error is that of an ordinary mean: sd of the cut-off waits / sqrt(n)
    waits = np.array(PLACEBO_WEEKS, dtype=float)
    mean, se = survival.rmst(waits, np.ones(21), 20)
    assert mean == pytest.approx(np.minimum(waits, 20).mean())
    assert se == pytest.approx(np.minimum(waits, 20).std() / math.sqrt(21))
    # with no censoring the restricted mean is the mean of the waits cut off at the window
    waits = np.array([3.0, 8.0, 1.0, 12.0, 5.0, 9.0])
    assert survival.rmst(waits, np.ones(6), 10)[0] == pytest.approx(np.minimum(waits, 10).mean())
    with pytest.raises(ValueError, match="longer than the longest time"):
        survival.rmst([2, 4, 6], [1, 0, 1], 7)


def test_log_rank_statistic_matches_the_textbook():
    chi2, df, p = survival.logrank(WEEKS, ENDED, PLACEBO)
    assert round(chi2, 2) == 16.79 and df == 1 and p < 0.001
    gehan = survival.logrank(WEEKS, ENDED, PLACEBO, weights="gb")
    assert round(gehan[0], 2) == 13.46


def test_stratified_log_rank_with_one_stratum_is_the_plain_test():
    plain = survival.logrank(WEEKS, ENDED, PLACEBO)
    assert survival.logrank(WEEKS, ENDED, PLACEBO, strata=np.zeros(42)) == pytest.approx(plain)


def test_cox_coefficient_matches_the_textbook():
    exog = pd.DataFrame({"placebo": PLACEBO})
    table, details = survival.cox(WEEKS, ENDED, exog)
    row = table.iloc[0]
    assert round(row["coef"], 4) == 1.5721 and round(row["std_error"], 4) == 0.4124
    assert round(row["hr"], 2) == 4.82 and row["hr_lower"] < row["hr"] < row["hr_upper"]
    assert row["hr_lower"] == pytest.approx(math.exp(row["coef"] - survival.Z95 * row["std_error"]))
    assert details["events"] == 30 and details["rows"] == 42
    breslow, _ = survival.cox(WEEKS, ENDED, exog, ties="breslow")
    assert round(breslow.iloc[0]["coef"], 4) == 1.5092 and round(breslow.iloc[0]["std_error"], 4) == 0.4096


def test_cox_refuses_terms_it_cannot_estimate():
    with pytest.raises(ValueError, match="same for every row"):
        survival.cox(WEEKS, ENDED, pd.DataFrame({"placebo": PLACEBO, "constant": 1}))
    with pytest.raises(ValueError, match="missing values"):
        survival.cox(WEEKS, ENDED, pd.DataFrame({"placebo": np.where(PLACEBO == 1, 1.0, np.nan)}))


def test_cutting_the_waits_at_a_half_day_leaves_the_model_unchanged():
    exog = pd.DataFrame({"placebo": PLACEBO})
    whole, _ = survival.cox(WEEKS, ENDED, exog, check_ph=False)
    parts = survival.split_episodes(WEEKS, ENDED, 10.5)
    assert len(parts) == 42 + int((WEEKS > 10.5).sum())
    assert parts["event"].sum() == ENDED.sum()
    assert (parts.groupby("row")["stop"].max().to_numpy() == WEEKS).all()
    cut, _ = survival.cox(parts["stop"], parts["event"], exog.iloc[parts["row"]], entry=parts["entry"],
                          check_ph=False)
    assert cut.iloc[0]["coef"] == pytest.approx(whole.iloc[0]["coef"], abs=1e-9)
    assert cut.iloc[0]["std_error"] == pytest.approx(whole.iloc[0]["std_error"], abs=1e-9)


def test_a_cut_on_an_event_day_is_refused():
    with pytest.raises(ValueError, match="cut between two days"):
        survival.split_episodes(WEEKS, ENDED, 10)


def test_separate_ratios_before_and_after_the_cut():
    parts = survival.split_episodes(WEEKS, ENDED, 10.5)
    placebo = PLACEBO[parts["row"]]
    exog = pd.DataFrame({"early": placebo * ~parts["late"], "late": placebo * parts["late"]})
    table, details = survival.cox(parts["stop"], parts["event"], exog, entry=parts["entry"], check_ph=False)
    assert (table["hr"] > 1).all()                                   # placebo relapses sooner in both parts
    result = survival.contrast(table, details, "late", "early")
    assert result["ratio"] == pytest.approx(table["hr"][1] / table["hr"][0]) and 0 <= result["p"] <= 1


def test_proportional_hazards_check_sees_a_drifting_effect():
    rng = np.random.default_rng(7)
    group = np.repeat([0, 1], 400)
    steady = rng.exponential(1 / np.where(group == 1, 2.0, 1.0))                 # the ratio is 2 at all times
    # group 1 has a high rate early and a low rate late; group 0 has a constant rate
    early, late = rng.exponential(1 / 3.0, 800), 0.5 + rng.exponential(1 / 0.3, 800)
    drifting = np.where(group == 1, np.where(early < 0.5, early, late), rng.exponential(1.0, 800))
    exog, happened = pd.DataFrame({"group": group}), np.ones(800, dtype=bool)
    assert survival.cox(steady, happened, exog)[0].iloc[0]["ph_p"] > 0.01
    row = survival.cox(drifting, happened, exog)[0].iloc[0]
    assert row["ph_p"] < 0.001 and row["ph_rho"] < 0


def test_detectable_hazard_ratio():
    # Schoenfeld: with 200 events split evenly, exp(-(1.960 + 0.842) / sqrt(200 / 4)) = 0.673
    assert round(survival.detectable_hazard_ratio(200, 0.5), 3) == 0.673
    assert survival.detectable_hazard_ratio(800, 0.5) > survival.detectable_hazard_ratio(200, 0.5)
    assert math.isnan(survival.detectable_hazard_ratio(0, 0.5))


def test_mann_whitney_effect_size():
    result = survival.mann_whitney([5, 6, 7, 8], [1, 2, 3, 6])
    assert result["u"] == 14.5 and result["superiority"] == pytest.approx(14.5 / 16)      # 14 wins and one tie
    assert result["rank_biserial"] == pytest.approx(2 * 14.5 / 16 - 1)
    assert result["lower"] <= result["superiority"] <= result["upper"]
    same = survival.mann_whitney([1, 2, 3, 4], [1, 2, 3, 4])
    assert same["superiority"] == 0.5 and same["p"] == pytest.approx(1)
    assert math.isnan(survival.mann_whitney([1], [1, 2, 3])["p"])


def test_spearman_correlation_and_its_interval():
    result = survival.spearman([1, 2, 3, 4, 5, 6], [2, 1, 4, 3, 6, 5])
    assert result["rho"] == pytest.approx(1 - 6 * 6 / (6 * 35))                   # 1 - 6 * sum(d^2) / (n (n^2 - 1))
    assert result["lower"] < result["rho"] < result["upper"] and result["n"] == 6
    assert math.isnan(survival.spearman([1, 1, 1, 1], [1, 2, 3, 4])["rho"])


def test_times_must_be_valid():
    with pytest.raises(ValueError, match="zero or more"):
        survival.km_table([1, -2], [1, 1])
    with pytest.raises(ValueError, match="same length"):
        survival.km_table([1, 2, 3], [1, 1])
