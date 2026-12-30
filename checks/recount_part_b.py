"""Independent recount of the Part B figures for one download.

Uses only the standard library (json, csv, math, datetime) with plain loops: no pandas, no NumPy, no SciPy, no
statsmodels and none of the project's own code. It starts again from the raw project file, rebuilds the waiting
times, and works out the main statistics from their textbook formulas, with its own Kaplan-Meier, log-rank, Cox
(Newton-Raphson with Efron ties, strata and late entry), Mann-Whitney, Spearman and least-squares code. It then
compares every value with what the project wrote to reports/<snapshot>/part_b_*.csv.

    python checks/recount_part_b.py data_raw/2026-12-28 reports/2026-12-28 [download day YYYY-MM-DD] [--all]

--all lists every value; without it only differences are listed. The exit code is 0 when every value agrees.
"""
import csv
import json
import math
import sys
from datetime import date, timedelta

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
raw, reports = ARGS[0], ARGS[1]
downloaded = date.fromisoformat(ARGS[2]) if len(ARGS) > 2 else date.fromisoformat(reports.rstrip("/")[-10:])
P = json.load(open(f"{raw}/gcf_projects_api.json", encoding="utf-8"))
Z = 1.959963984540054


def day(text):
    return None if not text else date.fromisoformat(text[:10])


def phi_sf(z):                       # upper tail of the normal distribution
    return 0.5 * math.erfc(z / math.sqrt(2))


def chi2_sf(x):                      # upper tail of chi-square with one degree of freedom
    return math.erfc(math.sqrt(x / 2))


# ------------------------------------------------------------------------------------------ waiting times
dated = [day(d["DateEffective"]) for p in P for d in (p["Disbursements"] or []) if d.get("DateEffective")]
cutoff = min(max(dated), downloaded)
RISK = {"Category C": 0, "Intermediation 3": 0, "Category B": 1, "Intermediation 2": 1, "Category A": 2,
        "Intermediation 1": 2}


def period(year):
    return "2015-2018" if year <= 2018 else "2019-2021" if year <= 2021 else "2022-2024" if year <= 2024 else "2025 on"


F = []
for p in P:
    if p["Status"] not in ("Approved", "Under Implementation", "Completed"):
        continue
    approval = day(p["ApprovalDate"])
    payments = [day(d["DateEffective"]) for d in (p["Disbursements"] or [])
                if d["AmountDisbursed"] > 0 and d.get("DateEffective")]
    first = min(payments) if payments else None
    paid = first is not None and first <= cutoff
    countries = len({c["ISO3"] for c in p["Countries"] or []})
    risk = RISK[p["RiskCategory"]]
    F.append({"ref": p["ApprovedRef"], "approval": approval, "year": approval.year, "period": period(approval.year),
              "paid": paid, "days": float(((first if paid else cutoff) - approval).days), "countries": countries,
              "multi": float(countries > 1), "private": float(p["Sector"] == "Private"),
              "size_medium": float(p["Size"] == "Medium"), "size_large": float(p["Size"] == "Large"),
              "international": float(p["Entities"][0]["Access"] == "International"),
              "risk_medium": float(risk == 1), "risk_high": float(risk == 2),
              "mitigation": float(p["Theme"] == "Mitigation"), "cross_cutting": float(p["Theme"] == "Cross-cutting"),
              "funding": float(p["TotalGCFFunding"])})
    assert p["Sector"] in ("Public", "Private") and p["Size"] in ("Micro", "Small", "Medium", "Large")
    assert p["Theme"] in ("Adaptation", "Mitigation", "Cross-cutting") and p["Entities"][0]["Access"] in ("Direct", "International")
ONE = [f for f in F if not f["multi"]]
MANY = [f for f in F if f["multi"]]
ADJ = ["private", "size_medium", "size_large", "international", "risk_medium", "risk_high", "mitigation", "cross_cutting"]


# ------------------------------------------------------------------------------------------ Kaplan-Meier
def km(rows):
    """[(day, at risk, events, survival, lower, upper, standard error)] for each day with a payment."""
    out, s, v = [], 1.0, 0.0
    for t in sorted({r["days"] for r in rows if r["paid"]}):
        n = sum(r["days"] >= t for r in rows)
        d = sum(r["days"] == t and r["paid"] for r in rows)
        s *= 1 - d / n
        if d < n:
            v += d / (n * (n - d))
            spread = Z * math.sqrt(v) / abs(math.log(s))
            out.append((t, n, d, s, s ** math.exp(spread), s ** math.exp(-spread), s * math.sqrt(v)))
        else:
            out.append((t, n, d, 0.0, 0.0, 0.0, float("nan")))
    return out


def crossing(curve, column, level=0.5):
    for i, row in enumerate(curve):
        if abs(row[column] - level) <= 1e-12:
            return (row[0] + curve[i + 1][0]) / 2 if i + 1 < len(curve) else row[0]
        if row[column] < level:
            return row[0]
    return float("nan")


def km_at(curve, t):
    reached = [row for row in curve if row[0] <= t]
    return (reached[-1][3], reached[-1][6]) if reached else (1.0, 0.0)


def rmst(rows, window):
    curve = [row for row in km(rows) if row[0] <= window]
    days = [0.0] + [row[0] for row in curve] + [float(window)]
    heights = [1.0] + [row[3] for row in curve]
    areas = [heights[i] * (days[i + 1] - days[i]) for i in range(len(heights))]
    variance = 0.0
    for i, row in enumerate(curve):
        if row[1] > row[2]:
            variance += sum(areas[i + 1:]) ** 2 * row[2] / (row[1] * (row[1] - row[2]))
    return sum(areas), math.sqrt(variance)


# ------------------------------------------------------------------------------------------ log-rank
def logrank(rows, strata=False, gehan=False):
    oe, var = 0.0, 0.0
    for group in (sorted({r["period"] for r in rows}) if strata else [None]):
        part = [r for r in rows if group is None or r["period"] == group]
        for t in sorted({r["days"] for r in part if r["paid"]}):
            n = sum(r["days"] >= t for r in part)
            n1 = sum(r["days"] >= t and r["multi"] for r in part)
            d = sum(r["days"] == t and r["paid"] for r in part)
            d1 = sum(r["days"] == t and r["paid"] and r["multi"] for r in part)
            w = n if gehan else 1.0
            oe += w * (d1 - d * n1 / n)
            if n > 1:
                var += w * w * d * (n1 / n) * (1 - n1 / n) * (n - d) / (n - 1)
    return oe * oe / var


# ------------------------------------------------------------------------------------------ linear algebra
def inverse(a):
    n = len(a)
    m = [list(row) + [float(i == j) for j in range(n)] for i, row in enumerate(a)]
    for c in range(n):
        pivot = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[pivot] = m[pivot], m[c]
        scale = m[c][c]
        m[c] = [v / scale for v in m[c]]
        for r in range(n):
            if r != c and m[r][c] != 0:
                factor = m[r][c]
                m[r] = [v - factor * w for v, w in zip(m[r], m[c])]
    return [row[n:] for row in m]


def matvec(a, v):
    return [sum(x * y for x, y in zip(row, v)) for row in a]


# ------------------------------------------------------------------------------------------ Cox regression
def cox(episodes, names, strata=True):
    """episodes: dicts with entry, stop, event, stratum and the named terms. Efron ties. Returns (beta, cov, parts)
    where parts holds, for every event, (stop, x - risk-set mean) for the proportional-hazards check."""
    k = len(names)
    groups = {}
    for e in episodes:
        groups.setdefault(e["stratum"] if strata else "", []).append(e)
    beta = [0.0] * k
    for _ in range(50):
        grad, hess, residuals = [0.0] * k, [[0.0] * k for _ in range(k)], []
        for part in groups.values():
            xs = [[e[name] for name in names] for e in part]
            w = [math.exp(sum(b * v for b, v in zip(beta, x))) for x in xs]
            for t in sorted({e["stop"] for e in part if e["event"]}):
                risk = [i for i, e in enumerate(part) if e["entry"] < t <= e["stop"]]
                dead = [i for i in risk if part[i]["stop"] == t and part[i]["event"]]
                s0 = sum(w[i] for i in risk)
                s1 = [sum(w[i] * xs[i][a] for i in risk) for a in range(k)]
                s2 = [[sum(w[i] * xs[i][a] * xs[i][b] for i in risk) for b in range(k)] for a in range(k)]
                d0 = sum(w[i] for i in dead)
                d1 = [sum(w[i] * xs[i][a] for i in dead) for a in range(k)]
                d2 = [[sum(w[i] * xs[i][a] * xs[i][b] for i in dead) for b in range(k)] for a in range(k)]
                for i in dead:
                    residuals.append((t, [xs[i][a] - s1[a] / s0 for a in range(k)]))
                    for a in range(k):
                        grad[a] += xs[i][a]
                for j in range(len(dead)):
                    f = j / len(dead)
                    den = s0 - f * d0
                    mean = [(s1[a] - f * d1[a]) / den for a in range(k)]
                    for a in range(k):
                        grad[a] -= mean[a]
                        for b in range(k):
                            hess[a][b] += (s2[a][b] - f * d2[a][b]) / den - mean[a] * mean[b]
        cov = inverse(hess)
        step = matvec(cov, grad)
        beta = [b + s for b, s in zip(beta, step)]
        if max(abs(s) for s in step) < 1e-12:
            break
    return beta, cov, residuals


def episodes_of(rows, cut=None):
    out = []
    for r in rows:
        base = dict(r, stratum=r["period"])
        if cut is None:
            out.append(dict(base, entry=0.0, stop=r["days"], event=r["paid"]))
        else:
            out.append(dict(base, entry=0.0, stop=min(r["days"], cut), event=r["paid"] and r["days"] <= cut,
                            multi_first_year=r["multi"], multi_later=0.0))
            if r["days"] > cut:
                out.append(dict(base, entry=cut, stop=r["days"], event=r["paid"], multi_first_year=0.0,
                                multi_later=r["multi"]))
    return out


def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out, i = [0.0] * len(values), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for m in range(i, j + 1):
            out[order[m]] = (i + j) / 2 + 1
        i = j + 1
    return out


def pearson(x, y):
    mx, my = sum(x) / len(x), sum(y) / len(y)
    return (sum((a - mx) * (b - my) for a, b in zip(x, y))
            / math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y)))


# ------------------------------------------------------------------------------------------ the recount
got = {}
got["facts|analysed"] = len(F)
got["facts|paid"] = sum(f["paid"] for f in F)
got["facts|waiting"] = sum(not f["paid"] for f in F)
got["facts|single"], got["facts|multi"] = len(ONE), len(MANY)
got["facts|longest_wait_so_far"] = max(f["days"] for f in F if not f["paid"])
paid_days = [f["days"] for f in F if f["paid"]]
got["facts|tied_event_days"] = len(paid_days) - len(set(paid_days))
got["text|cutoff_day"] = cutoff.isoformat()

for name, rows in (("All projects", F), ("One country", ONE), ("More than one country", MANY)):
    curve = km(rows)
    key = f"groups|First payment|{name}|All periods|"
    got[key + "projects"], got[key + "paid"] = len(rows), sum(r["paid"] for r in rows)
    finished = sorted(r["days"] for r in rows if r["paid"])
    half = len(finished) // 2
    got[key + "paid_median"] = finished[half] if len(finished) % 2 else (finished[half - 1] + finished[half]) / 2
    got[key + "km_median"] = crossing(curve, 3)
    got[key + "km_median_lower"], got[key + "km_median_upper"] = crossing(curve, 4), crossing(curve, 5)
    got[key + "km_q25"], got[key + "km_q75"] = crossing(curve, 3, 0.75), crossing(curve, 3, 0.25)
    for window in (365, 730, 1095):
        got[key + f"share_{window}"] = 1 - km_at(curve, window)[0]
    got[key + "rmst_1095"], got[key + "rmst_1095_se"] = rmst(rows, 1095)
for per in sorted({f["period"] for f in F}):
    for name, rows in (("One country", ONE), ("More than one country", MANY)):
        part = [r for r in rows if r["period"] == per]
        key = f"groups|First payment|{name}|{per}|"
        got[key + "projects"], got[key + "paid"] = len(part), sum(r["paid"] for r in part)
        got[key + "km_median"] = crossing(km(part), 3)

T = "tests|First payment|"
got[T + "Log-rank test|statistic"] = logrank(F)
got[T + "Log-rank test|p"] = chi2_sf(logrank(F))
got[T + "Gehan-Breslow test (generalised Wilcoxon rank test)|statistic"] = logrank(F, gehan=True)
got[T + "Log-rank test within approval periods|statistic"] = logrank(F, strata=True)
curve_0, curve_1 = km(ONE), km(MANY)
for window in (365, 730, 1095):
    (s0, e0), (s1, e1) = km_at(curve_0, window), km_at(curve_1, window)
    diff, se = (1 - s1) - (1 - s0), math.sqrt(e0 * e0 + e1 * e1)
    got[T + f"Difference in share paid within {window} days|estimate"] = diff
    got[T + f"Difference in share paid within {window} days|lower"] = diff - Z * se
    got[T + f"Difference in share paid within {window} days|p"] = 2 * phi_sf(abs(diff / se))
(m0, e0), (m1, e1) = rmst(ONE, 1095), rmst(MANY, 1095)
got[T + "Difference in average wait within 1095 days (restricted mean)|estimate"] = m1 - m0
got[T + "Difference in average wait within 1095 days (restricted mean)|upper"] = m1 - m0 + Z * math.sqrt(e0 * e0 + e1 * e1)

mature = [f for f in F if f["approval"] <= cutoff - timedelta(days=1095)]
x = [f["days"] for f in mature if f["paid"] and f["multi"]]
y = [f["days"] for f in mature if f["paid"] and not f["multi"]]
u = sum((a > b) + 0.5 * (a == b) for a in x for b in y)
pooled = ranks(x + y)
ties = {}
for value in x + y:
    ties[value] = ties.get(value, 0) + 1
n = len(x) + len(y)
sd = math.sqrt(len(x) * len(y) / 12 * ((n + 1) - sum(t ** 3 - t for t in ties.values()) / (n * (n - 1))))
MW = T + "Mann-Whitney rank-sum test, paid projects approved at least three years before the cut-off|"
got[MW + "statistic"], got[MW + "estimate"], got[MW + "n"] = u, u / (len(x) * len(y)), n
got[MW + "p"] = 2 * phi_sf((abs(u - len(x) * len(y) / 2) - 0.5) / sd)
got["facts|mature"] = len(mature)

several = [f for f in MANY if f["paid"]]
got[T + "Spearman correlation: days to first payment and number of countries, paid projects with more than one country|estimate"] = \
    pearson(ranks([f["countries"] for f in several]), ranks([f["days"] for f in several]))
everyone = [f for f in F if f["paid"]]
got[T + "Spearman correlation: days to first payment and GCF funding, paid projects|estimate"] = \
    pearson(ranks([f["funding"] for f in everyone]), ranks([f["days"] for f in everyone]))


def record(model, names, beta, cov):
    for a, name in enumerate(names):
        se = math.sqrt(cov[a][a])
        key = f"models|{model}|{name}|"
        got[key + "ratio"], got[key + "lower"], got[key + "upper"] = (math.exp(beta[a]), math.exp(beta[a] - Z * se),
                                                                     math.exp(beta[a] + Z * se))
        got[key + "p"] = 2 * phi_sf(abs(beta[a] / se))


whole = episodes_of(F)
beta, cov, _ = cox(whole, ["multi"], strata=False)
record("Unadjusted", ["multi"], beta, cov)
beta, cov, _ = cox(whole, ["multi"])
record("Within approval periods", ["multi"], beta, cov)
names = ["multi"] + ADJ
beta, cov, residuals = cox(whole, names)
record("Adjusted", names, beta, cov)
events = len(residuals)                                    # proportional-hazards check for the first term
g = ranks([t for t, _ in residuals])
centre = sum(g) / events
scaled = [events * sum(r[b] * cov[b][0] for b in range(len(names))) for _, r in residuals]
top = sum((gi - centre) * si for gi, si in zip(g, scaled)) ** 2
got["models|Adjusted|multi|ph_p"] = chi2_sf(top / (events * cov[0][0] * sum((gi - centre) ** 2 for gi in g)))
got["models|Adjusted|multi|ph_rho"] = pearson(g, scaled)

cut = episodes_of(F, 365.5)
names = ["multi_first_year", "multi_later"] + ADJ
beta, cov, _ = cox(cut, names)
record("Adjusted, cut at one year", names, beta, cov)
diff = beta[1] - beta[0]
se = math.sqrt(cov[0][0] + cov[1][1] - 2 * cov[0][1])
got[T + "Adjusted, cut at one year: ratio from day 366 against ratio in days 1 to 365|p"] = 2 * phi_sf(abs(diff / se))
beta, cov, _ = cox(cut, ["multi_first_year", "multi_later"])
record("Within approval periods, cut at one year", ["multi_first_year", "multi_later"], beta, cov)
for f in whole:
    f["countries_2_5"], f["countries_6_10"] = float(2 <= f["countries"] <= 5), float(6 <= f["countries"] <= 10)
    f["countries_11_up"] = float(f["countries"] >= 11)
names = ["countries_2_5", "countries_6_10", "countries_11_up"] + ADJ
beta, cov, _ = cox(whole, names)
record("Adjusted, by number of countries", names[:3], beta[:3], [row[:3] for row in cov[:3]])

# least squares on log days, paid mature projects, with a term for every approval year; HC3 standard errors
rows = [f for f in mature if f["paid"]]
years = sorted({f["year"] for f in rows})[1:]
names = ["multi"] + ADJ
X = [[1.0] + [f[name] for name in names] + [float(f["year"] == year) for year in years] for f in rows]
Y = [math.log(f["days"]) for f in rows]
k = len(X[0])
xtx_inv = inverse([[sum(r[a] * r[b] for r in X) for b in range(k)] for a in range(k)])
coef = matvec(xtx_inv, [sum(r[a] * yi for r, yi in zip(X, Y)) for a in range(k)])
meat = [[0.0] * k for _ in range(k)]
for r, yi in zip(X, Y):
    resid = yi - sum(c * v for c, v in zip(coef, r))
    leverage = sum(v * w for v, w in zip(r, matvec(xtx_inv, r)))
    weight = (resid / (1 - leverage)) ** 2
    for a in range(k):
        for b in range(k):
            meat[a][b] += weight * r[a] * r[b]
left = [[sum(xtx_inv[a][c] * meat[c][b] for c in range(k)) for b in range(k)] for a in range(k)]
se = math.sqrt(sum(left[1][c] * xtx_inv[c][1] for c in range(k)))
key = "models|Log of days (least squares)|multi|"
got[key + "ratio"], got[key + "lower"], got[key + "upper"] = math.exp(coef[1]), math.exp(coef[1] - Z * se), math.exp(coef[1] + Z * se)
got["facts|log_days_model_n"] = len(rows)

# numbers printed under the first figure
at_risk = {name: [sum(r["days"] >= mark for r in rows) for mark in (0, 365, 730, 1095, 1460)]
           for name, rows in (("One country", ONE), ("More than one country", MANY))}


# ------------------------------------------------------------------------------------------ compare
def table(name):
    with open(f"{reports}/{name}", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


saved = {}
for r in table("part_b_facts.csv"):
    saved[f"facts|{r['fact']}"] = r["value"]
    saved[f"text|{r['fact']}"] = r["text"]
for r in table("part_b_groups.csv"):
    for column, value in r.items():
        saved[f"groups|{r['analysis']}|{r['group']}|{r['period']}|{column}"] = value
for r in table("part_b_tests.csv"):
    for column, value in r.items():
        saved[f"tests|{r['analysis']}|{r['test']}|{column}"] = value
for r in table("part_b_models.csv"):
    for column, value in r.items():
        saved[f"models|{r['model']}|{r['term']}|{column}"] = value

bad = 0
for key, mine in got.items():
    theirs = saved.get(key)
    if key.startswith("text|"):
        same = theirs == mine
    elif theirs in (None, ""):
        same = isinstance(mine, float) and math.isnan(mine)
    else:
        same = math.isclose(float(mine), float(theirs), rel_tol=2e-5, abs_tol=1e-9)
    bad += not same
    if not same or "--all" in sys.argv:
        print(f"{'ok  ' if same else 'DIFF'} {key}: recount {mine!r}, saved {theirs!r}")
print(f"at risk at approval and after 1, 2, 3, 4 years: {at_risk}")
print(f"cut-off {cutoff}, {len(F)} projects, {got['facts|paid']} paid")
print(f"{len(got) - bad} of {len(got)} recounted values agree with the saved tables" + ("" if not bad else f"; {bad} DIFFER"))
sys.exit(1 if bad else 0)
