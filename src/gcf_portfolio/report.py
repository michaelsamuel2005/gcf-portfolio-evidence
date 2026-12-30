"""The Part A report: what was downloaded, what was built, what the checks found.

Everything in the report is worked out from the tables at run time. No number is typed by hand, so running Part A
on a later download gives a report that is true of that download.
"""
from __future__ import annotations

import pandas as pd

from .dictionary import TABLES
from .rules import _differs

LABEL = ("Independent practice project on the Green Climate Fund's public data. Not GCF's internal data and not an "
         "official assessment.")
ATTRIBUTION = ("The data was first published by the Green Climate Fund (https://www.greenclimate.fund). "
               "This project is not endorsed by the Green Climate Fund.")


def completeness(tables: dict) -> pd.DataFrame:
    """One row per column of every table: how many values are filled, missing and distinct."""
    rows = []
    for name, frame in tables.items():
        for column in frame.columns:
            values = frame[column]
            missing = int(values.isna().sum())
            rows.append({"table": name, "column": column, "rows": len(frame), "filled": len(frame) - missing,
                         "missing": missing,
                         "missing_pct": round(100 * missing / len(frame), 1) if len(frame) else 0.0,
                         "distinct": int(values.nunique())})
    return pd.DataFrame(rows, columns=["table", "column", "rows", "filled", "missing", "missing_pct", "distinct"])


def key_is_unique(tables: dict) -> dict:
    """For each table with a key in the dictionary: whether the key columns identify every row."""
    return {name: not frame.duplicated(list(TABLES[name].key)).any()
            for name, frame in tables.items() if TABLES[name].key}


def _n(value) -> str:
    """A number for reading: whole numbers with thousands separators, others with two decimals."""
    if pd.isna(value):
        return ""
    value = float(value)
    return f"{value:,.0f}" if value == int(value) else f"{value:,.2f}"


def _counts(values: pd.Series) -> str:
    return ", ".join(f"{label} {n}" for label, n in values.value_counts().items())


def facts(t: dict) -> list:
    """Sentences about the download that matter before anyone analyses it. Each is worked out from the tables."""
    s, rows, lines, grants = t["project_summary"], t["disbursements"], t["funding_lines"], t["readiness"]
    n, out = len(s), []
    out.append(f"Projects by status: {_counts(s['status'])}.")
    out.append(f"{int(s['is_multi_country'].sum())} of {n} projects have more than one country; the largest has "
               f"{int(s['n_countries'].max())}.")

    started = int(s["implementation_start"].notna().sum())
    same_day = s[(s["implementation_start"] == s["approval_date"]).fillna(False).astype(bool)]
    sentence = (f"{started} of {n} projects have an implementation start date. For {len(same_day)} of them it is the "
                "same day as the approval")
    if len(same_day):
        since = int(s["approval_year"].max()) - 2
        recent = int((same_day["approval_year"] >= since).sum())
        approved_recently = int((s["approval_year"] >= since).sum())
        sentence += (f" ({recent} of the {approved_recently} projects approved since {since}), so a time of zero days "
                     "from approval to implementation is not always a measured value")
    out.append(sentence + ".")

    zero, negative = int((rows["amount"] == 0).sum()), int((rows["amount"] < 0).sum())
    out.append(f"{int((s['n_disbursements'] > 0).sum())} of {n} projects have at least one payment. The {len(rows):,} "
               f"disbursement rows include {zero} with a zero amount and {negative} with a negative amount. Only rows "
               "above zero are counted as payments; the net amount disbursed includes the negative rows.")
    undated = rows[rows["date_effective"].isna()]
    if len(undated):
        out.append(f"{len(undated)} disbursement rows have no date; {int((undated['amount'] == 0).sum())} of them have "
                   "a zero amount.")

    euro = lines[(lines["currency"] == "EUR").fillna(False).astype(bool)]
    if len(euro):
        rates = sorted(set(zip(euro["exchange_rate"], euro["exchange_rate_date"].dt.strftime("%Y-%m-%d"))))
        how = (f"at {rates[0][0]:g} euros per US dollar, dated {rates[0][1]}" if len(rates) == 1
               else f"at {len(rates)} different rates")
        out.append(f"{len(euro)} funding lines are in euros. Their US dollar equivalents are worked out {how}, so "
                   "US dollar equivalents of euro amounts move from one download to the next.")

    repeats = int(lines["repeats_earlier_line"].sum())
    if repeats:
        affected = s[s["ref"].isin(set(lines.loc[lines["repeats_earlier_line"], "ref"]))]
        still_off = int(_differs(affected["gcf_lines_once_usd_eq"], affected["gcf_funding"]).sum())
        out.append(f"{repeats} funding lines are listed a second time under a later Board meeting, in {len(affected)} "
                   "projects. Adding up every row overstates the funding of those projects; with every line identifier "
                   f"counted once, the GCF lines match the project's GCF funding for {len(affected) - still_off} of "
                   f"{len(affected)}.")

    blank = grants[grants["activity"].isna()]
    if len(blank) and grants["approved_year"].notna().any():
        first, latest = int(blank["approved_year"].min()), int(grants["approved_year"].max())
        out.append(f"{len(blank)} of {len(grants)} Readiness rows have no activity type, none of them approved before "
                   f"{first}; among rows approved in {latest} it is {int((blank['approved_year'] == latest).sum())} of "
                   f"{int((grants['approved_year'] == latest).sum())}. A breakdown by activity type therefore covers "
                   "older grants better than recent ones.")

    outside = s[~s["in_open_data_library"]]
    sentence = f"The Open Data Library's list has {n - len(outside)} of the API file's {n} projects"
    if len(outside):
        sentence += f"; the other {len(outside)} have status {_counts(outside['status'])}"
    out.append(sentence + ".")
    return out


def _table(headers: list, rows: list) -> str:
    def cell(value) -> str:
        return str(value).replace("|", "/").replace("\n", " ")
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(" --- " for _ in headers) + "|"]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


def render(snapshot: str, downloaded: pd.Timestamp, files: pd.DataFrame, key_changes: dict, tables: dict,
           reconciliation: pd.DataFrame, summary: pd.DataFrame, flags: pd.DataFrame) -> str:
    """The report as Markdown."""
    unique = key_is_unique(tables)
    flagged = summary[summary["flagged"] > 0]
    parts = [
        f"# Part A report: download of {downloaded:%Y-%m-%d}",
        f"{LABEL} {ATTRIBUTION}",
        f"Every figure below describes the files downloaded on {downloaded:%Y-%m-%d} (snapshot `{snapshot}`) and "
        "nothing else. This file is written by `python -m gcf_portfolio.part_a`; no number in it is typed by hand.",
        "## 1. The download",
        _table(["File", "Bytes", "SHA-256 (first 16 characters)", "Exported (UTC)"],
               [[f, _n(b), h[:16], e] for f, b, h, e in zip(files["file"], files["bytes"], files["sha256"],
                                                             files["exported_utc"].fillna(""))]),
        "Project records in the API file carry the expected fields"
        + ("." if not (key_changes["new_keys"] or key_changes["missing_keys"]) else
           f", with changes: new {key_changes['new_keys']}, missing {key_changes['missing_keys']}."),
        "## 2. Tables built",
        _table(["Table", "Rows", "Columns", "One row is", "Key", "Key identifies every row"],
               [[name, _n(len(frame)), len(frame.columns), TABLES[name].grain, ", ".join(TABLES[name].key) or "none",
                 {True: "yes", False: "no"}.get(unique.get(name), "")] for name, frame in tables.items()]),
        "`metadata/data_dictionary.csv` describes every column. `completeness.csv`, next to this file, counts the "
        "filled and missing values of each one.",
        "## 3. Do the published lists agree?",
        _table(["Topic", "Measure", "Value", "Note"],
               [[topic, measure, _n(value), note] for topic, measure, value, note in
                zip(reconciliation["topic"], reconciliation["measure"], reconciliation["value"], reconciliation["note"])]),
        "## 4. Checks",
        f"{len(summary)} checks were run; {len(flagged)} of them flagged at least one item, {_n(summary['flagged'].sum())} "
        "flags in all. A flag is a question for the people who own the data, not a statement that the data is wrong. "
        "`validation_flags.csv` lists every flag with its reason, and `metadata/validation_rules.csv` gives the question "
        "each check asks. Amounts are compared with a tolerance of one unit of the currency or half of one per cent, "
        "whichever is larger.",
        _table(["Check", "Kind", "What should hold", "Checked item", "Checked", "Flagged", "Distinct keys"],
               [[r, k, d, u, _n(c), _n(f), _n(q)] for r, k, d, u, c, f, q in
                zip(summary["rule_id"], summary["kind"], summary["description"], summary["unit"], summary["checked"],
                    summary["flagged"], summary["keys_flagged"])]),
        "## 5. To know before analysing this download",
        "\n".join(f"- {sentence}" for sentence in facts(tables)),
        "## 6. Values that could not be read",
        (_table(["Table", "Key", "Column", "Value in the source"],
                tables["parse_issues"][["table", "ref", "field", "raw_value"]].values.tolist())
         if len(tables["parse_issues"]) else "None."),
        "## 7. Limits",
        "\n".join([
            "- One download on one day. The sources change, so the same commands run later give different figures.",
            "- Public data only. A flag cannot be settled from public data alone; that takes the people who hold the "
            "records.",
            "- The checks encode assumptions about how the data should behave. They are listed in "
            "`metadata/validation_rules.csv` so that each one can be challenged.",
            "- The Open Data Library exports carry fewer columns than its pages display.",
            "- Nothing in the source files is corrected. Values that could not be read are listed above and stored as "
            "missing.",
        ]),
    ]
    return "\n\n".join(parts) + "\n"
