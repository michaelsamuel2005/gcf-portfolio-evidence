"""Which projects does each published list count?

The API file and the four Open Data Library exports describe the same portfolio, but they do not all cover the
same projects. This module puts their counts and totals side by side, so that a difference between two figures
can be traced to a difference in coverage before anyone treats it as a mistake.
"""
from __future__ import annotations

import pandas as pd

from .rules import _differs

COLUMNS = ["topic", "measure", "value", "note"]


def _lookup(keys: pd.Series, values: pd.Series) -> pd.Series:
    """``values`` looked up for each key; a key that is not found counts as zero."""
    return keys.map(values).astype("float64").fillna(0)


def _same_count(said: pd.Series, found: pd.Series) -> int:
    return int((said.astype("float64") == found.astype("float64")).sum())


def _same_amount(said: pd.Series, found: pd.Series) -> int:
    return int((~_differs(said, found)).sum())


def compare_sources(t: dict) -> pd.DataFrame:
    """Counts and totals of the published lists, side by side. One row per measure."""
    summary = t["project_summary"].drop_duplicates("ref")
    listed = t["odl_funded_activities"].drop_duplicates("ref")
    entities, countries = t["accredited_entities"], t["countries"]
    grants, named, lines = t["readiness"], t["readiness_countries"], t["funding_lines"]
    in_both = summary[summary["in_open_data_library"]]
    api_only = summary[~summary["in_open_data_library"]]
    library_only = listed[~listed["ref"].isin(set(summary["ref"]))]
    rows = []

    def add(topic: str, measure: str, value, note: str = "") -> None:
        rows.append({"topic": topic, "measure": measure, "value": float(value), "note": note})

    topic = "Funded activities"
    add(topic, "Projects in the API file", len(summary))
    add(topic, "Projects in the Open Data Library's list", len(listed))
    add(topic, "Projects in both", len(in_both))
    add(topic, "Projects in the API file only", len(api_only),
        "; ".join(f"{status}: {n}" for status, n in api_only["status"].value_counts().items()))
    add(topic, "Projects in the Open Data Library's list only", len(library_only), ", ".join(library_only["ref"]))
    add(topic, "GCF funding of all projects in the API file", summary["gcf_funding"].sum(), "US dollar equivalents")
    add(topic, "GCF funding of the projects in both lists, from the API file", in_both["gcf_funding"].sum(),
        "US dollar equivalents")
    add(topic, "GCF funding in the Open Data Library's list", listed["gcf_funding"].sum(), "US dollar equivalents")
    add(topic, "GCF funding in the country list", countries["gcf_funding"].sum(), "US dollar equivalents")
    add(topic, "GCF funding in the entity list", entities["gcf_funding"].sum(), "US dollar equivalents")

    topic, of = "Entity list", f"of {len(entities)}"
    names = entities["entity_acronym"]
    add(topic, "Entities", len(entities))
    add(topic, "Entities whose number of approved projects equals their projects in the API file",
        _same_count(entities["n_approved"], _lookup(names, summary.groupby("entity_acronym").size())), of)
    add(topic, "Entities whose number of approved projects equals their projects in the Open Data Library's list",
        _same_count(entities["n_approved"], _lookup(names, listed.groupby("entity_acronym").size())), of)
    add(topic, "Entities whose GCF funding equals that of their projects in the API file",
        _same_amount(entities["gcf_funding"], _lookup(names, summary.groupby("entity_acronym")["gcf_funding"].sum())), of)
    add(topic, "Entities whose GCF funding equals that of their projects in the Open Data Library's list",
        _same_amount(entities["gcf_funding"], _lookup(names, listed.groupby("entity_acronym")["gcf_funding"].sum())), of)
    outside = summary[summary["entity_acronym"].notna() & ~summary["entity_acronym"].isin(set(names.dropna()))]
    add(topic, "Entities named in project records but not in the entity list", outside["entity_acronym"].nunique(),
        f"{len(outside)} projects")

    topic, of = "Country list", f"of {len(countries)}"
    codes = countries["iso3"]
    every = t["project_countries"]
    shared = every[every["ref"].isin(set(listed["ref"].dropna()))]
    add(topic, "Countries", len(countries))
    add(topic, "Countries whose number of funded activities equals the projects in both lists that name them",
        _same_count(countries["n_funded_activities"], _lookup(codes, shared.groupby("iso3")["ref"].nunique())), of)
    add(topic, "Countries whose number of funded activities equals all projects in the API file that name them",
        _same_count(countries["n_funded_activities"], _lookup(codes, every.groupby("iso3")["ref"].nunique())), of)
    add(topic, "Countries whose GCF funding equals the country amounts of the projects in both lists",
        _same_amount(countries["gcf_funding"], _lookup(codes, shared.groupby("iso3")["gcf_financing"].sum())), of)
    add(topic, "Countries whose GCF funding equals the country amounts of all projects in the API file",
        _same_amount(countries["gcf_funding"], _lookup(codes, every.groupby("iso3")["gcf_financing"].sum())), of)

    topic = "Funding lines"
    times = lines.groupby("budget_id").size()
    repeated = times[times > 1]
    affected = lines[lines["budget_id"].isin(set(repeated.index))]["ref"].nunique()
    add(topic, "Funding-line identifiers listed more than once", len(repeated),
        f"{int(repeated.sum())} rows in {affected} projects")
    add(topic, "Projects whose GCF funding lines do not add up to their GCF funding, all rows as listed",
        int(_differs(summary["gcf_lines_usd_eq"], summary["gcf_funding"]).sum()))
    add(topic, "Projects whose GCF funding lines do not add up to their GCF funding, every identifier counted once",
        int(_differs(summary["gcf_lines_once_usd_eq"], summary["gcf_funding"]).sum()))

    topic = "Readiness"
    unknown = named[named["iso3"].isna()]
    add(topic, "Rows in the Readiness export", len(grants))
    add(topic, "Financing in the Readiness export", grants["financing"].sum(), "US dollars")
    add(topic, "Readiness financing in the country list", countries["readiness_financing"].sum(), "US dollars")
    add(topic, "Financing of the rows that name a country outside the country list",
        grants[grants["row"].isin(set(unknown["row"]))]["financing"].sum(), ", ".join(sorted(set(unknown["country"]))))
    add(topic, "Readiness grants in the country list, added up over countries", countries["n_readiness"].sum())
    add(topic, "Row-and-country pairs in the Readiness export, for countries in the list", int(named["iso3"].notna().sum()))
    add(topic, "Countries whose number of Readiness grants equals the Readiness rows that name them",
        _same_count(countries["n_readiness"], _lookup(codes, named.groupby("iso3")["row"].nunique())),
        f"of {len(countries)}")
    return pd.DataFrame(rows, columns=COLUMNS)
