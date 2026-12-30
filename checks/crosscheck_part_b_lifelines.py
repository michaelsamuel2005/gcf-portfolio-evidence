"""Cross-check of the Part B statistics against a second library, lifelines.

The project uses its own Kaplan-Meier code and statsmodels for the tests and the Cox models. This script fits the
same things with lifelines, which shares no code with either, and compares. lifelines is not a dependency of the
project and is only needed here.

    python -m pip install lifelines
    python checks/crosscheck_part_b_lifelines.py . 2026-12-28
"""
import sys
import warnings

import numpy as np
import pandas as pd

project, snapshot = sys.argv[1], sys.argv[2]
sys.path.insert(0, f"{project}/src")
from gcf_portfolio import store, survival, timing  # noqa: E402

warnings.simplefilter("ignore")
import lifelines  # noqa: E402
from lifelines import CoxPHFitter, CoxTimeVaryingFitter, KaplanMeierFitter  # noqa: E402
from lifelines.statistics import logrank_test, multivariate_logrank_test  # noqa: E402
from lifelines.utils import median_survival_times, restricted_mean_survival_time  # noqa: E402

data = f"{project}/data/{snapshot}"
summary, rows = store.read_table(data, "project_summary"), store.read_table(data, "disbursements")
frame = timing.analysis_frame(summary, timing.cutoff_date(rows, snapshot))
saved = pd.read_csv(f"{project}/reports/{snapshot}/part_b_models.csv").set_index(["model", "term"])
checks = []


def compare(name, ours, theirs, tolerance=1e-6):
    ours, theirs = np.asarray(ours, dtype=float), np.asarray(theirs, dtype=float)
    same = bool(np.allclose(ours, theirs, rtol=tolerance, atol=1e-9, equal_nan=True))
    checks.append(same)
    print(f"{'ok  ' if same else 'DIFF'} {name}: ours {np.round(ours, 6).tolist()}, lifelines {np.round(theirs, 6).tolist()}")


for label, part in (("all", frame), ("one country", frame[frame.multi == 0]), ("more than one", frame[frame.multi == 1])):
    k = KaplanMeierFitter().fit(part["days"], part["paid"])
    limits = median_survival_times(k.confidence_interval_).to_numpy().ravel()
    compare(f"Kaplan-Meier median and limits, {label}", survival.km_quantile(survival.km_table(part["days"], part["paid"])),
            [k.median_survival_time_, *limits])
    compare(f"average wait within 1,095 days, {label}", survival.rmst(part["days"], part["paid"], 1095)[0],
            restricted_mean_survival_time(k, t=1095))
    compare(f"share still waiting after 365 days, {label}",
            survival.km_at(survival.km_table(part["days"], part["paid"]), 365)["survival"], k.predict(365))
one, many = frame[frame.multi == 0], frame[frame.multi == 1]
compare("log-rank chi-square", survival.logrank(frame["days"], frame["paid"], frame["multi"])[0],
        logrank_test(one["days"], many["days"], one["paid"], many["paid"]).test_statistic)

terms = ["multi"] + timing.ADJUSTERS
table = frame[terms + ["days", "paid", "period"]].copy()
fit = CoxPHFitter().fit(table, "days", "paid", strata=["period"])
# lifelines stops its fit earlier than the project does, so the two agree to about five significant digits
compare("adjusted Cox model, hazard ratios", saved.loc["Adjusted"].loc[terms, "ratio"], np.exp(fit.params_[terms]), 1e-4)
compare("adjusted Cox model, standard errors", saved.loc["Adjusted"].loc[terms, "std_error"], fit.standard_errors_[terms], 1e-4)

parts = survival.split_episodes(frame["days"], frame["paid"], timing.SPLIT_DAY)
long = frame.iloc[parts["row"]][timing.ADJUSTERS + ["period", "multi"]].reset_index(drop=True)
long["multi_first_year"], long["multi_later"] = long["multi"] * ~parts["late"], long["multi"] * parts["late"]
long = long.drop(columns="multi").assign(id=parts["row"], start=parts["entry"], stop=parts["stop"], event=parts["event"])
terms = ["multi_first_year", "multi_later"] + timing.ADJUSTERS
cut = CoxTimeVaryingFitter().fit(long, id_col="id", event_col="event", start_col="start", stop_col="stop", strata=["period"])
compare("Cox model cut at one year, hazard ratios", saved.loc["Adjusted, cut at one year"].loc[terms, "ratio"],
        np.exp(cut.params_[terms]), 1e-4)
compare("Cox model cut at one year, standard errors", saved.loc["Adjusted, cut at one year"].loc[terms, "std_error"],
        cut.standard_errors_[terms], 1e-4)
print(f"lifelines {lifelines.__version__}: {sum(checks)} of {len(checks)} comparisons agree")
sys.exit(0 if all(checks) else 1)
