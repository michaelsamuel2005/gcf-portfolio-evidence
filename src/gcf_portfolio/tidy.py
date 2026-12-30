"""Tidy tables from the nested funded-activities file.

The public API returns one record per project with five lists inside it (countries, entities, funding lines,
disbursements, result areas). This module turns that into one table per kind of thing, each with the project
reference as its key, and then builds one summary row per project by grouping and merging those tables.

Nothing is corrected here. A value that cannot be read becomes missing and is listed in ``parse_issues`` so that
it can be counted and questioned, not silently dropped.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .dictionary import conform

# API field -> column name, for the values that sit directly on a project record
SCALARS = {
    "ApprovedRef": "ref",
    "ProjectsID": "project_id",
    "ProjectName": "project_name",
    "BoardMeeting": "board_meeting",
    "Status": "status",
    "Theme": "theme",
    "Sector": "sector",
    "Size": "size",
    "RiskCategory": "risk_category",
    "DurationMonths": "duration_months",
    "TotalGCFFunding": "gcf_funding",
    "TotalCoFinancing": "cofinancing",
    "TotalValue": "total_value",
    "DirectBeneficiaries": "direct_beneficiaries",
    "IndirectBeneficiaries": "indirect_beneficiaries",
    "LifeTimeCO2": "lifetime_co2_t",
    "ProjectURL": "project_url",
}
DATES = {
    "ApprovalDate": "approval_date",
    "DateImplementationStart": "implementation_start",
    "DateClosing": "closing_date",
    "DateCompletion": "completion_date",
    "DateCancelled": "cancelled_date",
    "StartDate": "start_date",
    "EndDate": "end_date",
}
NUMERIC = ["duration_months", "gcf_funding", "cofinancing", "total_value", "direct_beneficiaries",
           "indirect_beneficiaries", "lifetime_co2_t"]

COUNTRY_COLUMNS = ["ref", "country_id", "country", "iso3", "region", "ldc", "sids", "gcf_financing", "cofinancing",
                   "total_financing", "financing_currency"]
ENTITY_COLUMNS = ["ref", "entity_id", "entity_name", "entity_acronym", "access", "entity_type", "accreditation_date",
                  "entity_sector", "entity_ess", "n_fiduciary_standards", "fiduciary_standards"]
FUNDING_COLUMNS = ["ref", "budget_id", "board_meeting", "source", "instrument", "budget", "budget_usd_eq", "currency",
                   "exchange_rate", "exchange_rate_date", "repeats_earlier_line"]
DISBURSEMENT_COLUMNS = ["ref", "disbursement_id", "date_effective", "amount", "amount_usd_eq", "currency", "entity",
                        "exchange_rate", "exchange_rate_date"]
RESULT_AREA_COLUMNS = ["ref", "area", "area_type", "value_pct"]
ISSUE_COLUMNS = ["table", "ref", "field", "raw_value"]


def parse_dates(values: pd.Series) -> pd.Series:
    """Text dates ('2015-11-05T00:00:00.000Z' or '2017-05-31') to calendar dates. Unreadable text becomes missing."""
    parsed = pd.to_datetime(values, errors="coerce", utc=True, format="ISO8601")
    return parsed.dt.tz_convert(None).dt.normalize()


def _nested(records: list[dict], key: str) -> pd.DataFrame:
    """One row per element of the list ``key``, with the project reference attached. A missing list counts as empty."""
    cleaned = [{"ApprovedRef": r["ApprovedRef"], key: r.get(key) or []} for r in records]
    frame = pd.json_normalize(cleaned, record_path=key, meta=["ApprovedRef"])
    return frame.rename(columns={"ApprovedRef": "ref"})


def _column(frame: pd.DataFrame, name: str) -> pd.Series:
    """A column of ``frame``, or an all-missing column when the source did not send that field at all."""
    if name in frame.columns:
        return frame[name]
    return pd.Series([None] * len(frame), index=frame.index, dtype="object")


def stack_issues(frames: list) -> pd.DataFrame:
    """The lists of unreadable values, one under the other. Empty lists are left out before they are joined."""
    filled = [frame for frame in frames if len(frame)]
    return pd.concat(filled, ignore_index=True) if filled else pd.DataFrame(columns=ISSUE_COLUMNS)


def _unreadable(table: str, refs: pd.Series, field: str, raw: pd.Series, parsed: pd.Series) -> pd.DataFrame:
    """Rows where the source had a value and it could not be read."""
    bad = raw.notna() & (raw.astype("string").str.strip() != "") & parsed.isna()
    return pd.DataFrame({"table": table, "ref": refs[bad].to_numpy(), "field": field,
                         "raw_value": raw[bad].astype("string").to_numpy()}, columns=ISSUE_COLUMNS)


def projects(records: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per project, and the values on it that could not be read."""
    frame = pd.DataFrame([{new: r.get(old) for old, new in SCALARS.items()} for r in records])
    issues = []
    for name in NUMERIC:
        raw = frame[name]
        frame[name] = pd.to_numeric(raw, errors="coerce")
        issues.append(_unreadable("projects", frame["ref"], name, raw, frame[name]))
    for old, new in DATES.items():
        raw = pd.Series([r.get(old) for r in records], dtype="object")
        frame[new] = parse_dates(raw)
        issues.append(_unreadable("projects", frame["ref"], new, raw, frame[new]))
    frame["ref_prefix"] = frame["ref"].astype("string").str.extract(r"^([A-Za-z]+)", expand=False)
    frame["approval_year"] = frame["approval_date"].dt.year.astype("Int64")
    return frame, stack_issues(issues)


def project_countries(records: list[dict]) -> pd.DataFrame:
    """One row per project and country, with that country's share of the financing where the source gives one."""
    frame = _nested(records, "Countries")
    if frame.empty:
        return pd.DataFrame(columns=COUNTRY_COLUMNS)
    frame = frame.explode("Financing", ignore_index=True)
    money = pd.json_normalize([v if isinstance(v, dict) else {} for v in frame["Financing"]])
    out = pd.DataFrame({
        "ref": frame["ref"],
        "country_id": _column(frame, "CountryID"),
        "country": _column(frame, "CountryName"),
        "iso3": _column(frame, "ISO3"),
        "region": _column(frame, "Region"),
        "ldc": _column(frame, "LDCs").astype("boolean"),
        "sids": _column(frame, "SIDS").astype("boolean"),
        "gcf_financing": pd.to_numeric(_column(money, "GCF"), errors="coerce"),
        "cofinancing": pd.to_numeric(_column(money, "CoFinancing"), errors="coerce"),
        "total_financing": pd.to_numeric(_column(money, "Total"), errors="coerce"),
        "financing_currency": _column(money, "Currency"),
    })
    return out[COUNTRY_COLUMNS]


def project_entities(records: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per project and accredited entity."""
    frame = _nested(records, "Entities")
    if frame.empty:
        return pd.DataFrame(columns=ENTITY_COLUMNS), pd.DataFrame(columns=ISSUE_COLUMNS)
    standards = _column(frame, "FiduciaryStandards").map(lambda v: v if isinstance(v, list) else [])
    raw_date = _column(frame, "AccreditationDate")
    out = pd.DataFrame({
        "ref": frame["ref"],
        "entity_id": _column(frame, "EntityID"),
        "entity_name": _column(frame, "Name"),
        "entity_acronym": _column(frame, "Acronym"),
        "access": _column(frame, "Access"),
        "entity_type": _column(frame, "Type"),
        "accreditation_date": parse_dates(raw_date),
        "entity_sector": _column(frame, "Sector"),
        "entity_ess": _column(frame, "ESS"),
        "n_fiduciary_standards": standards.map(len),
        "fiduciary_standards": standards.map(
            lambda items: "; ".join(f"{i.get('FiduciaryStandard')} ({i.get('Size')})" for i in items)),
    })
    issues = _unreadable("project_entities", out["ref"], "accreditation_date", raw_date, out["accreditation_date"])
    return out[ENTITY_COLUMNS], issues


def funding_lines(records: list[dict]) -> pd.DataFrame:
    """One row per funding line: who pays (GCF or a co-financier), with which instrument, how much."""
    frame = _nested(records, "Funding")
    if frame.empty:
        return pd.DataFrame(columns=FUNDING_COLUMNS)
    out = pd.DataFrame({
        "ref": frame["ref"],
        "budget_id": _column(frame, "ProjectBudgetID"),
        "board_meeting": _column(frame, "BM"),
        "source": _column(frame, "Source"),
        "instrument": _column(frame, "Instrument"),
        "budget": pd.to_numeric(_column(frame, "Budget"), errors="coerce"),
        "budget_usd_eq": pd.to_numeric(_column(frame, "BudgetUSDeq"), errors="coerce"),
        "currency": _column(frame, "Currency"),
        "exchange_rate": pd.to_numeric(_column(frame, "CurrentExchangeRate.ExchangeRate"), errors="coerce"),
        "exchange_rate_date": parse_dates(_column(frame, "CurrentExchangeRate.EffectiveDate")),
    })
    # The source lists some lines a second time under a later Board meeting, with the same identifier.
    out["repeats_earlier_line"] = out["budget_id"].notna() & out["budget_id"].duplicated(keep="first")
    return out[FUNDING_COLUMNS]


def disbursements(records: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per payment from GCF to the entity."""
    frame = _nested(records, "Disbursements")
    if frame.empty:
        return pd.DataFrame(columns=DISBURSEMENT_COLUMNS), pd.DataFrame(columns=ISSUE_COLUMNS)
    raw_date = _column(frame, "DateEffective")
    out = pd.DataFrame({
        "ref": frame["ref"],
        "disbursement_id": _column(frame, "ProjectDisbursementID"),
        "date_effective": parse_dates(raw_date),
        "amount": pd.to_numeric(_column(frame, "AmountDisbursed"), errors="coerce"),
        "amount_usd_eq": pd.to_numeric(_column(frame, "AmountDisbursedUSDeq"), errors="coerce"),
        "currency": _column(frame, "Currency"),
        "entity": _column(frame, "Entity"),
        "exchange_rate": pd.to_numeric(_column(frame, "CurrentExchangeRate.ExchangeRate"), errors="coerce"),
        "exchange_rate_date": parse_dates(_column(frame, "CurrentExchangeRate.EffectiveDate")),
    })
    issues = _unreadable("disbursements", out["ref"], "date_effective", raw_date, out["date_effective"])
    return out[DISBURSEMENT_COLUMNS], issues


def result_areas(records: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per project and result area (long form), with the share as a number."""
    frame = _nested(records, "ResultAreas")
    if frame.empty:
        return pd.DataFrame(columns=RESULT_AREA_COLUMNS), pd.DataFrame(columns=ISSUE_COLUMNS)
    raw = _column(frame, "Value")
    share = pd.to_numeric(raw.astype("string").str.replace("%", "", regex=False).str.strip(), errors="coerce")
    out = pd.DataFrame({"ref": frame["ref"], "area": _column(frame, "Area"), "area_type": _column(frame, "Type"),
                        "value_pct": share})
    issues = _unreadable("result_areas", out["ref"], "value_pct", raw, out["value_pct"])
    return out[RESULT_AREA_COLUMNS], issues


def project_summary(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per project: the project table plus counts, flags, totals and timings worked out from the others."""
    base = tables["projects"]
    summary = base.copy()

    countries = tables["project_countries"]
    by_country = countries.groupby("ref").agg(
        n_countries=("iso3", "nunique"),
        n_regions=("region", "nunique"),
        any_sids=("sids", "any"),
        any_ldc=("ldc", "any"),
        first_region=("region", "first"),
        country_gcf_financing=("gcf_financing", lambda s: s.sum(min_count=1)),
    ).reset_index()
    by_country["region"] = np.where(by_country["n_regions"] == 1, by_country["first_region"], "Multiple regions")
    summary = summary.merge(by_country.drop(columns="first_region"), on="ref", how="left", validate="many_to_one")

    entities = tables["project_entities"]
    n_entities = entities.groupby("ref").size().rename("n_entities").reset_index()
    first_entity = entities.drop_duplicates("ref")[["ref", "entity_acronym", "access", "entity_type",
                                                    "accreditation_date"]]
    summary = summary.merge(n_entities, on="ref", how="left", validate="many_to_one")
    summary = summary.merge(first_entity, on="ref", how="left", validate="many_to_one")

    funding = tables["funding_lines"]
    by_source = funding.pivot_table(index="ref", columns="source", values="budget_usd_eq", aggfunc="sum")
    by_source = by_source.reindex(columns=["GCF", "Co-Financing"]).rename(
        columns={"GCF": "gcf_lines_usd_eq", "Co-Financing": "cofinancing_lines_usd_eq"}).reset_index()
    by_source.columns.name = None
    n_lines = funding.groupby("ref").size().rename("n_funding_lines").reset_index()
    gcf_only = funding[funding["source"] == "GCF"]
    instruments = gcf_only.groupby("ref")["instrument"].agg(
        lambda s: "; ".join(sorted(set(s.dropna())))).rename("gcf_instruments").reset_index()
    first_listing = gcf_only[~gcf_only["repeats_earlier_line"].astype(bool)]
    gcf_once = first_listing.groupby("ref")["budget_usd_eq"].sum().rename("gcf_lines_once_usd_eq").reset_index()
    for piece in (by_source, gcf_once, n_lines, instruments):
        summary = summary.merge(piece, on="ref", how="left", validate="many_to_one")

    # Every row counts towards the net amount. Only rows with an amount above zero count as payments: the source
    # also carries zero-amount rows (some without a date) and a few negative rows.
    rows = tables["disbursements"]
    by_row = rows.groupby("ref").agg(
        n_disbursement_rows=("disbursement_id", "size"),
        n_undated_rows=("date_effective", lambda s: int(s.isna().sum())),
        n_zero_or_negative_rows=("amount", lambda s: int((s <= 0).sum())),
        disbursed_usd_eq=("amount_usd_eq", lambda s: s.sum(min_count=1)),
    ).reset_index()
    by_payment = rows[rows["amount"] > 0].groupby("ref").agg(
        n_disbursements=("disbursement_id", "size"),
        first_disbursement=("date_effective", "min"),
        last_disbursement=("date_effective", "max"),
    ).reset_index()
    for piece in (by_row, by_payment):
        summary = summary.merge(piece, on="ref", how="left", validate="many_to_one")

    areas = tables["result_areas"]
    shares = areas.pivot_table(index="ref", columns="area_type", values="value_pct", aggfunc="sum")
    shares = shares.reindex(columns=["Adaptation", "Mitigation"]).rename(
        columns={"Adaptation": "adaptation_share_pct", "Mitigation": "mitigation_share_pct"}).reset_index()
    shares.columns.name = None
    summary = summary.merge(shares, on="ref", how="left", validate="many_to_one")

    # Counts are zero, not missing, for a project with no rows in a table. Amounts and dates stay missing.
    for name in ("n_countries", "n_regions", "n_entities", "n_funding_lines", "n_disbursement_rows", "n_undated_rows",
                 "n_zero_or_negative_rows", "n_disbursements"):
        summary[name] = pd.to_numeric(summary[name]).fillna(0).astype("int64")
    # When a table has no rows at all, its merged columns arrive without a type; give them one before the arithmetic.
    for name in ("first_disbursement", "last_disbursement", "accreditation_date"):
        summary[name] = pd.to_datetime(summary[name])
    for name in ("country_gcf_financing", "gcf_lines_usd_eq", "gcf_lines_once_usd_eq", "cofinancing_lines_usd_eq",
                 "disbursed_usd_eq", "adaptation_share_pct", "mitigation_share_pct"):
        summary[name] = pd.to_numeric(summary[name])
    summary["is_multi_country"] = summary["n_countries"] > 1
    summary["days_approval_to_implementation"] = (
        summary["implementation_start"] - summary["approval_date"]).dt.days.astype("Int64")
    summary["days_approval_to_first_disbursement"] = (
        summary["first_disbursement"] - summary["approval_date"]).dt.days.astype("Int64")
    summary["disbursed_share"] = summary["disbursed_usd_eq"] / summary["gcf_funding"].where(summary["gcf_funding"] > 0)
    return summary


def build_tables(records: list[dict]) -> dict[str, pd.DataFrame]:
    """All tidy tables, the per-project summary and the list of unreadable values, in the dictionary's types."""
    project_table, project_issues = projects(records)
    entity_table, entity_issues = project_entities(records)
    payment_table, payment_issues = disbursements(records)
    area_table, area_issues = result_areas(records)
    tables = {
        "projects": project_table,
        "project_countries": project_countries(records),
        "project_entities": entity_table,
        "funding_lines": funding_lines(records),
        "disbursements": payment_table,
        "result_areas": area_table,
    }
    tables["project_summary"] = project_summary(tables)
    tables["parse_issues"] = stack_issues([project_issues, entity_issues, payment_issues, area_issues])
    return conform(tables, strict=False)
