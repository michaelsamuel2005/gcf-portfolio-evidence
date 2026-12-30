"""Validation rules for the tidy tables.

Each rule looks for one thing that would make a table hard to trust or hard to analyse and returns what it flags,
with a short reason. A flag is a question for the people who own the data, and each rule carries that question.
It is not a statement that the source is wrong: an advance payment, an amended agreement or a movement in the
exchange rate can explain many of them.

Rules never change the data. The rules whose identifier starts with X compare one published list with another.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import pandas as pd

# Amounts are compared with a tolerance, because the source publishes US dollar equivalents of euro amounts at a
# current exchange rate and rounds some totals.
ABSOLUTE_TOLERANCE = 1.0      # one unit of the currency
RELATIVE_TOLERANCE = 0.005    # half of one per cent

KNOWN = {
    "status": {"Approved", "Under Implementation", "Completed", "Lapsed", "Discontinued"},
    "theme": {"Adaptation", "Mitigation", "Cross-cutting"},
    "sector": {"Public", "Private"},
    "size": {"Micro", "Small", "Medium", "Large"},
    "risk_category": {"Category A", "Category B", "Category C", "Intermediation 1", "Intermediation 2",
                      "Intermediation 3"},
}
REQUIRED_TEXT = ["project_name", "board_meeting", "status", "theme", "sector", "size", "risk_category"]
REGIONS = {"Africa", "Asia and the Pacific", "Latin America and the Caribbean",
           "Eastern Europe, Central Asia, and the Middle East"}
READINESS_REGIONS = {"AFR", "APAC", "ECM", "LAC"}
USUAL_REFERENCE = r"[A-Z]{3}-(?:RS|DAE)-\d{3}"   # for example MLI-RS-001 or GHA-DAE-001
USUAL_DATE_FORMAT = r"# [A-Z][a-z]{2} #"         # for example "1 May 2015", with the digits replaced by #


@dataclass(frozen=True)
class Rule:
    rule_id: str
    kind: str            # structure, completeness, consistency, timing, amounts or reconciliation
    unit: str            # what one checked item is
    description: str     # what should hold
    question: str        # what a flag asks the people who own the data
    checked: Callable    # tables -> number of items checked
    check: Callable      # tables, download date -> flags (columns: key, detail)


# ---------------------------------------------------------------- helpers
def _flags(keys, details) -> pd.DataFrame:
    return pd.DataFrame({"key": [str(k) for k in keys], "detail": list(details)}, columns=["key", "detail"])


def _true(mask: pd.Series) -> pd.Series:
    """A yes/no mask in which 'unknown' counts as no."""
    return mask.fillna(False).astype(bool)


def _differs(left: pd.Series, right: pd.Series) -> pd.Series:
    """True where two amounts differ by more than both tolerances. Missing on either side is not a difference."""
    left, right = left.astype("float64"), right.astype("float64")
    gap = (left - right).abs()
    allowed = (right.abs() * RELATIVE_TOLERANCE).clip(lower=ABSOLUTE_TOLERANCE)
    return _true(gap > allowed)


def _money(value) -> str:
    return "missing" if pd.isna(value) else f"{value:,.0f}"


def _day(value) -> str:
    return "missing" if pd.isna(value) else pd.Timestamp(value).strftime("%Y-%m-%d")


def _row_keys(frame: pd.DataFrame) -> pd.Series:
    return "row " + frame["row"].astype(str)


def _projects(t: dict) -> pd.DataFrame:
    return t["projects"].drop_duplicates("ref")


def _summary(t: dict) -> pd.DataFrame:
    return t["project_summary"].drop_duplicates("ref")


def _count(name: str) -> Callable:
    return lambda t: len(t[name])


# ---------------------------------------------------------------- projects
def p01_duplicate_reference(t, _):
    counts = t["projects"].groupby("ref").size()
    repeated = counts[counts > 1]
    return _flags(repeated.index, [f"reference appears {n} times" for n in repeated])


def p02_reference_form(t, _):
    p = t["projects"]
    bad = p[~_true(p["ref"].str.fullmatch(r"(?:FP|SAP)\d{3}"))]
    return _flags(bad["ref"], ["reference is not FP or SAP followed by three digits"] * len(bad))


def p03_required_text(t, _):
    p = t["projects"]
    keys, details = [], []
    for name in REQUIRED_TEXT:
        empty = _true(p[name].isna() | (p[name].str.strip() == ""))
        keys += list(p.loc[empty, "ref"])
        details += [f"{name} is empty"] * int(empty.sum())
    return _flags(keys, details)


def p04_approval_date(t, _):
    p = t["projects"]
    bad = p[p["approval_date"].isna()]
    return _flags(bad["ref"], ["approval date is missing or cannot be read"] * len(bad))


def p05_start_before_approval(t, _):
    p = t["projects"]
    bad = p[p["implementation_start"] < p["approval_date"]]
    return _flags(bad["ref"], [f"implementation start {_day(a)} is before approval {_day(b)}"
                               for a, b in zip(bad["implementation_start"], bad["approval_date"])])


def p06_completion_before_start(t, _):
    p = t["projects"]
    bad = p[p["completion_date"] < p["implementation_start"]]
    return _flags(bad["ref"], [f"completion {_day(a)} is before implementation start {_day(b)}"
                               for a, b in zip(bad["completion_date"], bad["implementation_start"])])


def p07_started_without_start_date(t, _):
    p = t["projects"]
    bad = p[_true(p["status"].isin(["Under Implementation", "Completed"]) & p["implementation_start"].isna())]
    return _flags(bad["ref"], [f"status is '{s}' but there is no implementation start date" for s in bad["status"]])


def p08_approved_but_started(t, _):
    s = _summary(t)
    bad = s[_true((s["status"] == "Approved") & (s["implementation_start"].notna() | (s["n_disbursements"] > 0)))]
    details = []
    for started, payments in zip(bad["implementation_start"], bad["n_disbursements"]):
        parts = [text for text, present in (("an implementation start date", pd.notna(started)),
                                            (f"{payments} payment(s)", payments > 0)) if present]
        details.append("status is 'Approved' but there is " + " and ".join(parts))
    return _flags(bad["ref"], details)


def p09_total_value(t, _):
    p = t["projects"]
    bad = p[_differs(p["total_value"], p["gcf_funding"] + p["cofinancing"].fillna(0))]
    return _flags(bad["ref"], [f"total value {_money(v)} is not GCF funding {_money(g)} plus co-financing {_money(c)}"
                               for v, g, c in zip(bad["total_value"], bad["gcf_funding"], bad["cofinancing"])])


def p10_result_area_shares(t, _):
    areas = t["result_areas"]
    total = areas.groupby("ref")["value_pct"].sum(min_count=1)
    unreadable = areas[areas["value_pct"].isna()].groupby("ref").size()
    keys, details = [], []
    for ref in _projects(t)["ref"]:
        if ref in unreadable.index:
            rest = total.get(ref)
            others = "none of the others can be read" if pd.isna(rest) else f"the others add up to {rest:.2f}"
            keys.append(ref)
            details.append(f"{unreadable[ref]} result-area share(s) cannot be read; {others}")
        elif ref not in total.index or pd.isna(total[ref]):
            keys.append(ref)
            details.append("no result-area shares")
        elif abs(total[ref] - 100) > 0.5:
            keys.append(ref)
            details.append(f"result-area shares add up to {total[ref]:.2f}, not 100")
    return _flags(keys, details)


def p11_theme_against_result_areas(t, _):
    s = _summary(t)
    adaptation = s["adaptation_share_pct"].fillna(0)
    mitigation = s["mitigation_share_pct"].fillna(0)
    wrong = _true(((adaptation + mitigation) > 0) & (
        ((s["theme"] == "Adaptation") & (mitigation > 0))
        | ((s["theme"] == "Mitigation") & (adaptation > 0))
        | ((s["theme"] == "Cross-cutting") & ((adaptation == 0) | (mitigation == 0)))))
    bad = s[wrong]
    return _flags(bad["ref"], [f"theme is '{theme}' but the result areas are {a:.0f}% adaptation and {m:.0f}% mitigation"
                               for theme, a, m in zip(bad["theme"], adaptation[wrong], mitigation[wrong])])


def p12_known_categories(t, _):
    p = t["projects"]
    keys, details = [], []
    for name, allowed in KNOWN.items():
        odd = p[_true(p[name].notna() & ~p[name].isin(allowed))]
        keys += list(odd["ref"])
        details += [f"{name} '{value}' is not one of the known values" for value in odd[name]]
    return _flags(keys, details)


def p13_start_on_approval_day(t, _):
    p = t["projects"]
    bad = p[_true(p["implementation_start"] == p["approval_date"])]
    return _flags(bad["ref"], [f"implementation start and approval are both {_day(d)}" for d in bad["approval_date"]])


# ---------------------------------------------------------------- countries of a project
def c01_no_country(t, _):
    s = _summary(t)
    bad = s[s["n_countries"] == 0]
    return _flags(bad["ref"], ["project has no country"] * len(bad))


def c02_country_shares(t, _):
    s = _summary(t)
    bad = s[_differs(s["country_gcf_financing"], s["gcf_funding"])]
    return _flags(bad["ref"], [f"GCF financing by country adds up to {_money(c)}, project GCF funding is {_money(g)}"
                               for c, g in zip(bad["country_gcf_financing"], bad["gcf_funding"])])


# ---------------------------------------------------------------- funding lines
def f01_no_funding_lines(t, _):
    s = _summary(t)
    bad = s[s["n_funding_lines"] == 0]
    return _flags(bad["ref"], ["project has no funding line"] * len(bad))


def f02_gcf_lines_against_total(t, _):
    s = _summary(t)
    bad = s[_differs(s["gcf_lines_usd_eq"], s["gcf_funding"])]
    return _flags(bad["ref"], [
        f"GCF funding lines add up to {_money(lines)}, project GCF funding is {_money(g)}; with every line "
        f"identifier counted once the lines add up to {_money(once)}"
        for lines, g, once in zip(bad["gcf_lines_usd_eq"], bad["gcf_funding"], bad["gcf_lines_once_usd_eq"])])


def f03_undefined_instrument(t, _):
    f = t["funding_lines"]
    bad = f[_true(f["instrument"].isna() | (f["instrument"].str.strip().str.lower() == "undefined"))]
    return _flags(bad["ref"], [f"{source} line of {_money(amount)} {currency} has no defined instrument"
                               for source, amount, currency in zip(bad["source"], bad["budget"], bad["currency"])])


def f04_line_from_another_board_meeting(t, _):
    f = t["funding_lines"].merge(_projects(t)[["ref", "board_meeting"]], on="ref", how="left",
                                 suffixes=("", "_project"))
    bad = f[_true(f["board_meeting"].notna() & f["board_meeting_project"].notna()
                  & (f["board_meeting"] != f["board_meeting_project"]))]
    return _flags(bad["ref"], [
        f"{source} line of {_money(amount)} {currency} ({instrument}) carries Board meeting {line_bm}; "
        f"the project was approved at {project_bm}"
        for source, amount, currency, instrument, line_bm, project_bm in zip(
            bad["source"], bad["budget"], bad["currency"], bad["instrument"], bad["board_meeting"],
            bad["board_meeting_project"])])


def f05_line_listed_again(t, _):
    f = t["funding_lines"]
    listed = f.groupby("budget_id").agg(times=("ref", "size"), ref=("ref", "first"),
                                        meetings=("board_meeting", lambda s: ", ".join(sorted(set(s.dropna())))))
    again = listed[listed["times"] > 1]
    return _flags(again["ref"], [f"funding line {i} is listed {n} times (Board meetings {meetings})"
                                 for i, n, meetings in zip(again.index, again["times"], again["meetings"])])


# ---------------------------------------------------------------- disbursements
def _by_currency(t) -> pd.DataFrame:
    """Per project and currency: what was paid and what the GCF funding lines in that currency add up to.

    A line that is listed a second time is counted once."""
    paid = t["disbursements"].groupby(["ref", "currency"], as_index=False).agg(paid=("amount", "sum"))
    lines = t["funding_lines"]
    lines = lines[_true((lines["source"] == "GCF") & ~lines["repeats_earlier_line"])]
    lines = lines.groupby(["ref", "currency"], as_index=False).agg(budget=("budget", "sum"))
    return paid.merge(lines, on=["ref", "currency"], how="outer")


def d01_row_without_date(t, _):
    d = t["disbursements"]
    bad = d[d["date_effective"].isna()]
    return _flags(bad["ref"], [f"row {i}: {_money(amount)} {currency}, no date"
                               for i, amount, currency in zip(bad["disbursement_id"], bad["amount"], bad["currency"])])


def d02_payment_before_approval(t, _):
    d = t["disbursements"].merge(_projects(t)[["ref", "approval_date"]], on="ref", how="left")
    bad = d[_true((d["amount"] > 0) & (d["date_effective"] < d["approval_date"]))]
    return _flags(bad["ref"], [f"row {i}: payment dated {_day(paid)} is before approval {_day(approved)}"
                               for i, paid, approved in zip(bad["disbursement_id"], bad["date_effective"],
                                                            bad["approval_date"])])


def d03_row_after_download(t, downloaded):
    d = t["disbursements"]
    bad = d[d["date_effective"] > downloaded]
    return _flags(bad["ref"], [f"row {i}: dated {_day(when)}, after the download date {_day(downloaded)}"
                               for i, when in zip(bad["disbursement_id"], bad["date_effective"])])


def d04_paid_more_than_lines(t, _):
    pairs = _by_currency(t)
    bad = pairs[_true((pairs["paid"] - pairs["budget"]) > ABSOLUTE_TOLERANCE)]
    return _flags(bad["ref"], [f"payments add up to {_money(paid)} {currency}, GCF funding lines in {currency} add up "
                               f"to {_money(budget)}"
                               for paid, budget, currency in zip(bad["paid"], bad["budget"], bad["currency"])])


def d05_zero_or_negative_amount(t, _):
    d = t["disbursements"]
    bad = d[_true(d["amount"] <= 0)]
    return _flags(bad["ref"], [
        f"row {i} dated {_day(when)}: amount is " + ("zero" if amount == 0 else f"negative ({_money(amount)} {currency})")
        for i, when, amount, currency in zip(bad["disbursement_id"], bad["date_effective"], bad["amount"],
                                             bad["currency"])])


def d06_currency_without_gcf_line(t, _):
    pairs = _by_currency(t)
    bad = pairs[_true((pairs["paid"] > 0) & pairs["budget"].isna())]
    return _flags(bad["ref"], [f"payments of {_money(paid)} {currency}, but no GCF funding line in {currency}"
                               for paid, currency in zip(bad["paid"], bad["currency"])])


def d07_usd_equivalent(t, _):
    d = t["disbursements"]
    expected = d["amount"] / d["exchange_rate"].where(d["exchange_rate"] > 0)
    off = _true((expected - d["amount_usd_eq"]).abs() > ABSOLUTE_TOLERANCE)
    bad = d[off]
    return _flags(bad["ref"], [
        f"row {i}: {_money(amount)} {currency} at the recorded rate {rate:g} is {_money(calc)} US dollars, "
        f"the file gives {_money(given)}"
        for i, amount, currency, rate, calc, given in zip(bad["disbursement_id"], bad["amount"], bad["currency"],
                                                          bad["exchange_rate"], expected[off], bad["amount_usd_eq"])])


# ---------------------------------------------------------------- the entity of a project
def e01_accredited_after_approval(t, _):
    e = t["project_entities"].merge(_projects(t)[["ref", "approval_date"]], on="ref", how="left")
    bad = e[e["accreditation_date"] > e["approval_date"]]
    return _flags(bad["ref"], [f"{name} accredited {_day(accredited)}, project approved {_day(approved)}"
                               for name, accredited, approved in zip(bad["entity_acronym"], bad["accreditation_date"],
                                                                     bad["approval_date"])])


def e02_access_against_type(t, _):
    e = t["project_entities"]
    bad = e[_true(((e["access"] == "Direct") & (e["entity_type"] == "International"))
                  | ((e["access"] == "International") & e["entity_type"].isin(["National", "Regional"])))]
    return _flags(bad["ref"], [f"{name}: access is '{access}' but the entity type is '{kind}'"
                               for name, access, kind in zip(bad["entity_acronym"], bad["access"], bad["entity_type"])])


def e03_no_accreditation_date(t, _):
    e = t["project_entities"]
    bad = e[e["accreditation_date"].isna()]
    return _flags(bad["ref"], [f"{name} has no accreditation date" for name in bad["entity_acronym"]])


# ---------------------------------------------------------------- Readiness export
def r01_reference_missing(t, _):
    r = t["readiness"]
    bad = r[r["ref"].isna()]
    return _flags(_row_keys(bad), [f"no reference ({country}, approved {_day(when)})"
                                   for country, when in zip(bad["country"], bad["approved_date"])])


def r02_reference_form(t, _):
    r = t["readiness"]
    bad = r[_true(r["ref"].notna() & ~_true(r["ref"].str.fullmatch(USUAL_REFERENCE)))]
    return _flags(_row_keys(bad), [f"reference is '{ref}'" for ref in bad["ref"]])


def r03_reference_shared(t, _):
    counts = t["readiness"].groupby("ref").size()
    shared = counts[counts > 1]
    return _flags(shared.index, [f"reference is used by {n} rows" for n in shared])


def r04_date_format(t, _):
    r = t["readiness"]
    odd = r[_true(r["approved_date_format"].notna() & ~_true(r["approved_date_format"].str.fullmatch(USUAL_DATE_FORMAT)))]
    return _flags(_row_keys(odd), [f"approved date is written '{written}' (read as {_day(when)})"
                                   for written, when in zip(odd["approved_date_format"], odd["approved_date"])])


def r05_activity_empty(t, _):
    r = t["readiness"]
    bad = r[r["activity"].isna()]
    return _flags(_row_keys(bad), [f"no activity type (status {status}, approved {_day(when)})"
                                   for status, when in zip(bad["status"], bad["approved_date"])])


def r06_partner_empty(t, _):
    r = t["readiness"]
    bad = r[r["delivery_partner"].isna()]
    return _flags(_row_keys(bad), [f"no delivery partner (status {status}, approved {_day(when)})"
                                   for status, when in zip(bad["status"], bad["approved_date"])])


def r07_region_code(t, _):
    r = t["readiness"]
    odd = r[~_true(r["region_code"].isin(READINESS_REGIONS))]
    return _flags(_row_keys(odd), [f"region is '{code}' ({n} country name(s) in the row)"
                                   for code, n in zip(odd["region_code"], odd["n_countries"])])


def r08_identical_rows(t, _):
    r = t["readiness"]
    same = r[r.drop(columns="row").duplicated(keep=False)]
    return _flags(_row_keys(same), [f"identical to another row: {ref}, {country}, {_day(when)}, {_money(amount)}"
                                    for ref, country, when, amount in zip(same["ref"], same["country"],
                                                                         same["approved_date"], same["financing"])])


def r09_country_not_in_list(t, _):
    c = t["readiness_countries"]
    bad = c[c["iso3"].isna()]
    return _flags(_row_keys(bad), [f"'{name}' is not in the country list" for name in bad["country"]])


# ---------------------------------------------------------------- Entities and Countries exports
def n01_entity_size(t, _):
    e = t["accredited_entities"]
    odd = e[_true(e["size"].isna() | e["size"].str.contains(",", regex=False))]
    return _flags(odd["entity_acronym"], ["no size" if pd.isna(size) else f"size lists more than one value: '{size}'"
                                          for size in odd["size"]])


def k01_country_region(t, _):
    c = t["countries"]
    odd = c[~_true(c["region"].isin(REGIONS))]
    return _flags(odd["iso3"], [f"region is '{region}'" for region in odd["region"]])


# ---------------------------------------------------------------- one published list against another
def _both(t) -> pd.DataFrame:
    """Projects that are in the API file and in the Open Data Library's list, side by side."""
    library = t["odl_funded_activities"].drop_duplicates("ref")
    return _summary(t).merge(library, on="ref", how="inner", suffixes=("_api", "_odl"))


def _listed_countries(t) -> pd.DataFrame:
    """Project-and-country rows of the API file for the projects that are also in the Open Data Library's list."""
    rows = t["project_countries"]
    return rows[rows["ref"].isin(set(t["odl_funded_activities"]["ref"].dropna()))]


def _with(frame: pd.DataFrame, key: str, values: pd.Series, name: str) -> pd.DataFrame:
    """``frame`` with a column ``name`` looked up from ``values`` by ``key``; nothing found counts as zero."""
    out = frame.copy()
    out[name] = out[key].map(values).astype("float64").fillna(0)
    return out


def x01_only_in_api(t, _):
    s = _summary(t)
    missing = s[~s["ref"].isin(set(t["odl_funded_activities"]["ref"].dropna()))]
    return _flags(missing["ref"], [f"in the API file (status '{status}') but not in the Open Data Library's list"
                                   for status in missing["status"]])


def x02_only_in_library(t, _):
    library = t["odl_funded_activities"]
    missing = library[~library["ref"].isin(set(t["projects"]["ref"]))]
    return _flags(missing["ref"], ["in the Open Data Library's list but not in the API file"] * len(missing))


def x03_gcf_funding_differs(t, _):
    both = _both(t)
    bad = both[_differs(both["gcf_funding_api"], both["gcf_funding_odl"])]
    return _flags(bad["ref"], [f"GCF funding is {_money(a)} in the API file and {_money(b)} in the Open Data Library"
                               for a, b in zip(bad["gcf_funding_api"], bad["gcf_funding_odl"])])


def x04_labels_differ(t, _):
    both = _both(t)
    pairs = [("theme_api", "theme_odl", "theme"), ("sector_api", "sector_odl", "sector"), ("size_api", "size_odl", "size"),
             ("board_meeting_api", "board_meeting_odl", "Board meeting"),
             ("risk_category", "ess_category", "safeguards category"),
             ("entity_acronym_api", "entity_acronym_odl", "entity")]
    keys, details = [], []
    for left, right, label in pairs:
        differ = _true(both[left].fillna("") != both[right].fillna(""))
        keys += list(both.loc[differ, "ref"])
        details += [f"{label} is '{a}' in the API file and '{b}' in the Open Data Library"
                    for a, b in zip(both.loc[differ, left], both.loc[differ, right])]
    return _flags(keys, details)


def x05_country_count_differs(t, _):
    both = _both(t)
    bad = both[_true(both["n_countries_api"] != both["n_countries_odl"])]
    return _flags(bad["ref"], [f"{a} countries in the API file and {b} in the Open Data Library"
                               for a, b in zip(bad["n_countries_api"], bad["n_countries_odl"])])


def x06_entity_project_count(t, _):
    e = _with(t["accredited_entities"], "entity_acronym", _summary(t).groupby("entity_acronym").size(), "found")
    bad = e[_true(e["n_approved"] != e["found"])]
    return _flags(bad["entity_acronym"], [f"the entity list says {said} approved projects, the API file has {found:.0f}"
                                          for said, found in zip(bad["n_approved"], bad["found"])])


def x07_entity_funding(t, _):
    e = _with(t["accredited_entities"], "entity_acronym",
              _summary(t).groupby("entity_acronym")["gcf_funding"].sum(), "found")
    bad = e[_differs(e["gcf_funding"], e["found"])]
    return _flags(bad["entity_acronym"], [f"the entity list says {_money(said)}, the entity's projects in the API file "
                                          f"add up to {_money(found)}"
                                          for said, found in zip(bad["gcf_funding"], bad["found"])])


def x08_entity_not_in_list(t, _):
    s = _summary(t)
    listed = set(t["accredited_entities"]["entity_acronym"].dropna())
    bad = s[_true(s["entity_acronym"].notna() & ~s["entity_acronym"].isin(listed))]
    return _flags(bad["ref"], [f"{name} is not in the entity list" for name in bad["entity_acronym"]])


def x09_country_project_count(t, _):
    c = _with(t["countries"], "iso3", _listed_countries(t).groupby("iso3")["ref"].nunique(), "found")
    bad = c[_true(c["n_funded_activities"] != c["found"])]
    return _flags(bad["iso3"], [f"the country list says {said} funded activities, the project records give {found:.0f}"
                                for said, found in zip(bad["n_funded_activities"], bad["found"])])


def x10_country_funding(t, _):
    c = _with(t["countries"], "iso3", _listed_countries(t).groupby("iso3")["gcf_financing"].sum(), "found")
    bad = c[_differs(c["gcf_funding"], c["found"])]
    return _flags(bad["iso3"], [f"the country list says {_money(said)}, the project records add up to {_money(found)}"
                                for said, found in zip(bad["gcf_funding"], bad["found"])])


def x11_country_readiness_count(t, _):
    c = _with(t["countries"], "iso3", t["readiness_countries"].groupby("iso3")["row"].nunique(), "found")
    bad = c[_true(c["n_readiness"] != c["found"])]
    return _flags(bad["iso3"], [
        f"the country list says {said} Readiness grants, {found:.0f} Readiness rows name the country"
        for said, found in zip(bad["n_readiness"], bad["found"])])


def _single_country_only(t) -> pd.DataFrame:
    """Countries that no multi-country Readiness row names: for them, a row's financing belongs to one country."""
    named = t["readiness_countries"]
    shared = set(named.loc[named["n_countries_in_row"] > 1, "iso3"].dropna())
    return t["countries"][~t["countries"]["iso3"].isin(shared)]


def x12_country_readiness_funding(t, _):
    named = t["readiness_countries"]
    c = _with(_single_country_only(t), "iso3", named.groupby("iso3")["row_financing"].sum(), "found")
    bad = c[_differs(c["readiness_financing"], c["found"])]
    return _flags(bad["iso3"], [f"the country list says {_money(said)}, the Readiness rows add up to {_money(found)}"
                                for said, found in zip(bad["readiness_financing"], bad["found"])])


def _pairs_with_lines(t) -> int:
    pairs = _by_currency(t)
    return int((pairs["paid"].notna() & pairs["budget"].notna()).sum())


def _pairs_paid(t) -> int:
    return int(_true(_by_currency(t)["paid"] > 0).sum())


PROJECT, LINE, ROW, LINK = "project", "funding line", "disbursement row", "project and entity"
PAIR = "project and currency"
N_PROJECTS, N_LINES = _count("projects"), _count("funding_lines")
N_ROWS, N_LINKS = _count("disbursements"), _count("project_entities")

API_RULES = [
    Rule("P01", "structure", PROJECT, "Every project reference appears once",
         "Which record is the current one?", N_PROJECTS, p01_duplicate_reference),
    Rule("P02", "structure", PROJECT, "References are FP or SAP followed by three digits",
         "Is the reference a variant of another project?", N_PROJECTS, p02_reference_form),
    Rule("P03", "completeness", PROJECT,
         "Name, Board meeting, status, theme, sector, size and safeguards category are filled",
         "Is the value missing in the source system or only in the download?", N_PROJECTS, p03_required_text),
    Rule("P04", "completeness", PROJECT, "Every project has an approval date that can be read",
         "Is the value missing in the source system or only in the download?", N_PROJECTS, p04_approval_date),
    Rule("P05", "timing", PROJECT, "Implementation does not start before approval",
         "Was implementation under way before approval, or is one of the dates a correction?", N_PROJECTS,
         p05_start_before_approval),
    Rule("P06", "timing", PROJECT, "Completion is not before the implementation start",
         "Which of the two dates is current?", N_PROJECTS, p06_completion_before_start),
    Rule("P07", "consistency", PROJECT, "A project under implementation or completed has an implementation start date",
         "Has implementation started, or is the status ahead of the dates?", N_PROJECTS,
         p07_started_without_start_date),
    Rule("P08", "consistency", PROJECT,
         "A project with status 'Approved' has no implementation start date and no payment",
         "Is the status waiting to be updated?", N_PROJECTS, p08_approved_but_started),
    Rule("P09", "amounts", PROJECT, "Total value equals GCF funding plus co-financing",
         "Which of the three amounts was updated last?", N_PROJECTS, p09_total_value),
    Rule("P10", "amounts", PROJECT, "The result-area shares can all be read and add up to 100",
         "Is the share that cannot be read a zero?", N_PROJECTS, p10_result_area_shares),
    Rule("P11", "consistency", PROJECT, "The theme agrees with the result-area shares",
         "Is the theme set separately from the result-area shares?", N_PROJECTS, p11_theme_against_result_areas),
    Rule("P12", "structure", PROJECT, "Status, theme, sector, size and safeguards category use known values",
         "Is this a new category?", N_PROJECTS, p12_known_categories),
    Rule("P13", "timing", PROJECT, "Implementation does not start on the day of approval",
         "Did implementation start on the approval day, or does the approval date stand in until a start date is "
         "entered?", N_PROJECTS, p13_start_on_approval_day),
    Rule("C01", "completeness", PROJECT, "Every project has at least one country",
         "Which country does the project belong to?", N_PROJECTS, c01_no_country),
    Rule("C02", "amounts", PROJECT, "GCF financing by country adds up to the project's GCF funding",
         "Was the project's funding changed after approval without the country amounts being updated?", N_PROJECTS,
         c02_country_shares),
    Rule("F01", "completeness", PROJECT, "Every project has at least one funding line",
         "Is the funding breakdown held somewhere else?", N_PROJECTS, f01_no_funding_lines),
    Rule("F02", "amounts", PROJECT, "The GCF funding lines add up to the project's GCF funding",
         "Do the lines include amendments that replace earlier lines instead of adding to them?", N_PROJECTS,
         f02_gcf_lines_against_total),
    Rule("F03", "completeness", LINE, "Every funding line names its instrument",
         "Which instrument does the line use?", N_LINES, f03_undefined_instrument),
    Rule("F04", "consistency", LINE, "Every funding line carries the Board meeting at which the project was approved",
         "Is the line an amendment from a later Board meeting, and does it replace or add to the earlier lines?",
         N_LINES, f04_line_from_another_board_meeting),
    Rule("F05", "structure", "funding-line identifier", "No funding line is listed more than once",
         "Should a line that is listed again under a later Board meeting be counted once?",
         lambda t: int(t["funding_lines"]["budget_id"].nunique()), f05_line_listed_again),
    Rule("D01", "completeness", ROW, "Every disbursement row has a date",
         "What does a row without a date record?", N_ROWS, d01_row_without_date),
    Rule("D02", "timing", ROW, "No payment is dated before the project's approval",
         "Was this an advance?", N_ROWS, d02_payment_before_approval),
    Rule("D03", "timing", ROW, "No disbursement row is dated after the download",
         "Is the date a typing slip or a scheduled payment?", N_ROWS, d03_row_after_download),
    Rule("D04", "amounts", PAIR, "In each currency, payments do not exceed the GCF funding lines in that currency",
         "Was the funding reduced after the payments were made?", _pairs_with_lines, d04_paid_more_than_lines),
    Rule("D05", "amounts", ROW, "Every disbursement row has an amount above zero",
         "What do zero-amount rows record, and are negative rows refunds?", N_ROWS, d05_zero_or_negative_amount),
    Rule("D06", "consistency", PAIR, "Payments are made in a currency of the project's GCF funding lines",
         "Was the payment made in a different currency from the approved line?", _pairs_paid,
         d06_currency_without_gcf_line),
    Rule("D07", "amounts", ROW, "The US dollar equivalent of a row is its amount at the recorded exchange rate",
         "Was a different exchange rate used for this row?", N_ROWS, d07_usd_equivalent),
    Rule("E01", "timing", LINK, "The entity was accredited before the project was approved",
         "Was the project approved before the accreditation was complete?", N_LINKS, e01_accredited_after_approval),
    Rule("E02", "consistency", LINK, "The access modality agrees with the entity type",
         "Which of the two fields is right?", N_LINKS, e02_access_against_type),
    Rule("E03", "completeness", LINK, "The project's entity has an accreditation date",
         "Is the entity accredited, and if so when?", N_LINKS, e03_no_accreditation_date),
]

GRANT, N_GRANTS = "Readiness row", _count("readiness")
ENTITY, N_ENTITIES = "entity", _count("accredited_entities")
COUNTRY, N_COUNTRIES = "country", _count("countries")
IN_BOTH = "project in both lists"

SOURCE_RULES = [
    Rule("R01", "completeness", GRANT, "Every Readiness row has a reference",
         "What is the grant's reference?", N_GRANTS, r01_reference_missing),
    Rule("R02", "structure", GRANT, "Readiness references look like MLI-RS-001 or GHA-DAE-001",
         "Is the row a grant, or support delivered through a roster firm?", N_GRANTS, r02_reference_form),
    Rule("R03", "structure", "Readiness reference", "No Readiness reference is used by more than one row",
         "Are these separate grants that share a label?", lambda t: int(t["readiness"]["ref"].nunique()),
         r03_reference_shared),
    Rule("R04", "structure", GRANT, "Approved dates are all written the same way",
         "Is the date stored as text in the source?", N_GRANTS, r04_date_format),
    Rule("R05", "completeness", GRANT, "Every Readiness row names its activity type",
         "Is the activity type no longer recorded for newer grants?", N_GRANTS, r05_activity_empty),
    Rule("R06", "completeness", GRANT, "Every Readiness row names its delivery partner",
         "Is the delivery partner still to be assigned?", N_GRANTS, r06_partner_empty),
    Rule("R07", "structure", GRANT, "The region is one of the four region codes",
         "Does the row cover more than one region?", N_GRANTS, r07_region_code),
    Rule("R08", "structure", GRANT, "No two Readiness rows are the same in every column",
         "Are these two grants, or one grant listed twice?", N_GRANTS, r08_identical_rows),
    Rule("R09", "consistency", "Readiness row and country", "Every country named in a Readiness row is in the country list",
         "Should the country or territory be in the country list?", _count("readiness_countries"),
         r09_country_not_in_list),
    Rule("N01", "structure", ENTITY, "Every entity has exactly one size",
         "Which size applies?", N_ENTITIES, n01_entity_size),
    Rule("K01", "structure", COUNTRY, "Every country belongs to one of the four regions",
         "Is the row meant to be in the list?", N_COUNTRIES, k01_country_region),
    Rule("X01", "reconciliation", PROJECT, "Every project in the API file is in the Open Data Library's list",
         "Does the Open Data Library leave these projects out on purpose?", N_PROJECTS, x01_only_in_api),
    Rule("X02", "reconciliation", "listed project", "Every project in the Open Data Library's list is in the API file",
         "Is the project missing from the API?", _count("odl_funded_activities"), x02_only_in_library),
    Rule("X03", "reconciliation", IN_BOTH, "GCF funding is the same in both project lists",
         "Which source is updated first?", lambda t: len(_both(t)), x03_gcf_funding_differs),
    Rule("X04", "reconciliation", IN_BOTH,
         "Theme, sector, size, Board meeting, safeguards category and entity are the same in both project lists",
         "Which source is updated first?", lambda t: len(_both(t)), x04_labels_differ),
    Rule("X05", "reconciliation", IN_BOTH, "The number of countries is the same in both project lists",
         "Which source is updated first?", lambda t: len(_both(t)), x05_country_count_differs),
    Rule("X06", "reconciliation", ENTITY,
         "The entity list's number of approved projects equals the entity's projects in the API file",
         "Does the entity list count a project that the API file assigns to another entity?", N_ENTITIES,
         x06_entity_project_count),
    Rule("X07", "reconciliation", ENTITY,
         "The entity list's GCF funding equals the GCF funding of the entity's projects in the API file",
         "Does the entity list count a project that the API file assigns to another entity?", N_ENTITIES,
         x07_entity_funding),
    Rule("X08", "reconciliation", PROJECT, "Every project's entity is in the entity list",
         "Is the entity left out of the entity list on purpose?", N_PROJECTS, x08_entity_not_in_list),
    Rule("X09", "reconciliation", COUNTRY,
         "The country list's number of funded activities equals the projects in both lists that name the country",
         "Which projects does the country list count?", N_COUNTRIES, x09_country_project_count),
    Rule("X10", "reconciliation", COUNTRY,
         "The country list's GCF funding equals the country amounts of the projects in both lists",
         "How does the country list divide a multi-country project between its countries?", N_COUNTRIES,
         x10_country_funding),
    Rule("X11", "reconciliation", COUNTRY,
         "The country list's number of Readiness grants equals the Readiness rows that name the country",
         "Which Readiness rows does the country list count?", N_COUNTRIES, x11_country_readiness_count),
    Rule("X12", "reconciliation", "country named only in single-country Readiness rows",
         "The country list's Readiness financing equals the financing of the country's Readiness rows",
         "Which Readiness rows does the country list add up?", lambda t: len(_single_country_only(t)),
         x12_country_readiness_funding),
]

ALL_RULES = API_RULES + SOURCE_RULES
SUMMARY_COLUMNS = ["rule_id", "kind", "unit", "description", "checked", "flagged", "keys_flagged"]
FLAG_COLUMNS = ["rule_id", "key", "detail"]


def catalogue(rules=None) -> pd.DataFrame:
    """The rules themselves: what each one expects and what a flag asks."""
    rules = ALL_RULES if rules is None else rules
    return pd.DataFrame([{"rule_id": r.rule_id, "kind": r.kind, "checked_item": r.unit,
                          "what_should_hold": r.description, "what_a_flag_asks": r.question} for r in rules])


def run(tables: dict, downloaded, rules=None):
    """Run the rules. Returns one summary row per rule and one row per flag.

    ``downloaded`` is the day the files were downloaded. Without ``rules``, every rule runs; pass ``API_RULES`` to
    check the tables of the API file alone.
    """
    rules = ALL_RULES if rules is None else rules
    downloaded = pd.Timestamp(downloaded)
    summary_rows, flag_frames = [], []
    for rule in rules:
        found = rule.check(tables, downloaded)
        found.insert(0, "rule_id", rule.rule_id)
        flag_frames.append(found)
        summary_rows.append({"rule_id": rule.rule_id, "kind": rule.kind, "unit": rule.unit,
                             "description": rule.description, "checked": int(rule.checked(tables)),
                             "flagged": len(found), "keys_flagged": int(found["key"].nunique())})
    summary = pd.DataFrame(summary_rows, columns=SUMMARY_COLUMNS)
    flags = pd.concat(flag_frames, ignore_index=True)[FLAG_COLUMNS]
    return summary, flags
