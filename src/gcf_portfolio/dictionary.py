"""The data dictionary: every table and column, what it means, where it comes from and how it is stored.

``SPEC`` is the one place where tables and columns are described. The tidy tables are cast to the types declared
here before they are checked or saved, the CSV reader uses the same types, and a test fails when a table has a
column that is not described here (or a described column is missing), so the metadata cannot drift from the data.

Each table starts with a line ``[name] what one row is :: key columns :: where it comes from``.
Each column is a line ``name | type | source field | description``.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

# type name in the dictionary -> pandas type the column is stored as
TYPES = {"text": "string", "integer": "Int64", "number": "float64", "date": "datetime64[ns]", "yes/no": "boolean"}

API = "Funded-activities file saved from https://api.gcfund.org/v1/projects"
ODL = "Open Data Library export (https://data.greenclimate.fund/public/data"

SPEC = f"""
[projects] One funded activity (project or programme) :: ref :: {API}
ref | text | ApprovedRef | Project reference, for example FP001 or SAP004
project_id | integer | ProjectsID | The source's numeric identifier of the project
project_name | text | ProjectName | Project title
board_meeting | text | BoardMeeting | Board meeting at which the project was approved, for example B.11
status | text | Status | Approved, Under Implementation, Completed, Lapsed or Discontinued
theme | text | Theme | Adaptation, Mitigation or Cross-cutting
sector | text | Sector | Public or Private
size | text | Size | Project size category: Micro, Small, Medium or Large
risk_category | text | RiskCategory | Environmental and social safeguards category: Category A to C or Intermediation 1 to 3
duration_months | number | DurationMonths | Duration in months, as published
gcf_funding | number | TotalGCFFunding | GCF funding in US dollar equivalents
cofinancing | number | TotalCoFinancing | Co-financing in US dollar equivalents; missing where the source gives none
total_value | number | TotalValue | Total project value in US dollar equivalents
direct_beneficiaries | number | DirectBeneficiaries | Anticipated direct beneficiaries (people), as published
indirect_beneficiaries | number | IndirectBeneficiaries | Anticipated indirect beneficiaries (people), as published
lifetime_co2_t | number | LifeTimeCO2 | Anticipated tonnes of CO2 equivalent avoided over the lifetime, as published
project_url | text | ProjectURL | Link to the project page
approval_date | date | ApprovalDate | Date of Board approval
implementation_start | date | DateImplementationStart | Date implementation started; missing for projects not yet started
closing_date | date | DateClosing | As published; the source does not say how it differs from completion_date
completion_date | date | DateCompletion | Completion date, as published
cancelled_date | date | DateCancelled | Date of cancellation, where there is one
start_date | date | StartDate | As published; the source does not say how it differs from implementation_start
end_date | date | EndDate | End date, as published
ref_prefix | text | derived | Letters at the start of the reference, for example FP or SAP
approval_year | integer | derived | Calendar year of approval_date

[project_countries] One project and one of its countries :: ref, iso3 :: {API}, the Countries list of each project
ref | text | ApprovedRef | Project reference
country_id | integer | Countries.CountryID | The source's numeric identifier of the country
country | text | Countries.CountryName | Country name
iso3 | text | Countries.ISO3 | Three-letter country code
region | text | Countries.Region | GCF region of the country
ldc | yes/no | Countries.LDCs | Least developed country
sids | yes/no | Countries.SIDS | Small island developing State
gcf_financing | number | Countries.Financing.GCF | GCF financing attributed to this country
cofinancing | number | Countries.Financing.CoFinancing | Co-financing attributed to this country
total_financing | number | Countries.Financing.Total | Total financing attributed to this country
financing_currency | text | Countries.Financing.Currency | Currency of the three country amounts

[project_entities] One project and its accredited entity :: ref, entity_id :: {API}, the Entities list of each project
ref | text | ApprovedRef | Project reference
entity_id | integer | Entities.EntityID | The source's numeric identifier of the entity
entity_name | text | Entities.Name | Full name of the entity
entity_acronym | text | Entities.Acronym | Short name; the Open Data Library lists use the same short names
access | text | Entities.Access | Access modality: Direct or International
entity_type | text | Entities.Type | National, Regional or International
accreditation_date | date | Entities.AccreditationDate | Date of accreditation; missing for some entities
entity_sector | text | Entities.Sector | Public or Private
entity_ess | text | Entities.ESS | Safeguards category recorded for the entity, as published
n_fiduciary_standards | integer | derived | Number of entries in the entity's list of fiduciary standards
fiduciary_standards | text | Entities.FiduciaryStandards | The fiduciary standards and their size, joined with semicolons

[funding_lines] One funding line of a project, as listed under one Board meeting :: budget_id, board_meeting :: {API}, the Funding list of each project
ref | text | ApprovedRef | Project reference
budget_id | integer | Funding.ProjectBudgetID | The source's numeric identifier of the funding line
board_meeting | text | Funding.BM | Board meeting recorded on the line
source | text | Funding.Source | Who provides the money: GCF or Co-Financing
instrument | text | Funding.Instrument | Financial instrument, for example Grants, Senior Loans, Equity or Guarantees
budget | number | Funding.Budget | Amount in the line's own currency
budget_usd_eq | number | Funding.BudgetUSDeq | Amount in US dollar equivalents
currency | text | Funding.Currency | Currency of budget
exchange_rate | number | Funding.CurrentExchangeRate.ExchangeRate | Units of the currency per US dollar; 1 for US dollar lines
exchange_rate_date | date | Funding.CurrentExchangeRate.EffectiveDate | Date of that exchange rate
repeats_earlier_line | yes/no | derived | The same budget_id is already in an earlier row of the file

[disbursements] One disbursement row of a project :: disbursement_id :: {API}, the Disbursements list of each project
ref | text | ApprovedRef | Project reference
disbursement_id | integer | Disbursements.ProjectDisbursementID | The source's numeric identifier of the row
date_effective | date | Disbursements.DateEffective | Effective date of the disbursement
amount | number | Disbursements.AmountDisbursed | Amount in its own currency; zero and negative rows are kept as published
amount_usd_eq | number | Disbursements.AmountDisbursedUSDeq | Amount in US dollar equivalents, as published
currency | text | Disbursements.Currency | Currency of amount
entity | text | Disbursements.Entity | Short name of the entity paid
exchange_rate | number | Disbursements.CurrentExchangeRate.ExchangeRate | Units of the currency per US dollar; 1 for US dollar rows
exchange_rate_date | date | Disbursements.CurrentExchangeRate.EffectiveDate | Date of that exchange rate

[result_areas] One project and one result area :: ref, area :: {API}, the ResultAreas list of each project
ref | text | ApprovedRef | Project reference
area | text | ResultAreas.Area | Name of the result area
area_type | text | ResultAreas.Type | Adaptation or Mitigation
value_pct | number | ResultAreas.Value | Share of the project attributed to the area, in per cent ("80.00%" is stored as 80.0)

[project_summary] One project, with values worked out from the other tables :: ref :: The tables above, grouped and merged
n_countries | integer | derived | Number of distinct countries
n_regions | integer | derived | Number of distinct regions among those countries
any_sids | yes/no | derived | At least one of the countries is a small island developing State
any_ldc | yes/no | derived | At least one of the countries is a least developed country
country_gcf_financing | number | derived | Sum of gcf_financing over the project's countries
region | text | derived | The region when all countries share one, otherwise "Multiple regions"
n_entities | integer | derived | Number of entity rows
entity_acronym | text | derived | Short name of the project's entity (the first one, if there were several)
access | text | derived | Access modality of that entity
entity_type | text | derived | Type of that entity
accreditation_date | date | derived | Accreditation date of that entity
gcf_lines_usd_eq | number | derived | Sum of budget_usd_eq over the funding lines whose source is GCF
gcf_lines_once_usd_eq | number | derived | The same sum over GCF lines, with every budget_id counted once
cofinancing_lines_usd_eq | number | derived | Sum of budget_usd_eq over the funding lines whose source is Co-Financing
n_funding_lines | integer | derived | Number of funding lines
gcf_instruments | text | derived | Instruments of the GCF funding lines, in alphabetical order, joined with semicolons
n_disbursement_rows | integer | derived | Number of disbursement rows, whatever their amount
n_undated_rows | integer | derived | Number of disbursement rows without a date
n_zero_or_negative_rows | integer | derived | Number of disbursement rows whose amount is zero or below
disbursed_usd_eq | number | derived | Net sum of amount_usd_eq over all rows (negative rows reduce it)
n_disbursements | integer | derived | Number of disbursement rows with an amount above zero
first_disbursement | date | derived | Earliest date among the rows with an amount above zero
last_disbursement | date | derived | Latest date among the rows with an amount above zero
adaptation_share_pct | number | derived | Sum of value_pct over the adaptation result areas
mitigation_share_pct | number | derived | Sum of value_pct over the mitigation result areas
is_multi_country | yes/no | derived | The project has more than one country
days_approval_to_implementation | integer | derived | Days from approval_date to implementation_start
days_approval_to_first_disbursement | integer | derived | Days from approval_date to first_disbursement
disbursed_share | number | derived | disbursed_usd_eq divided by gcf_funding
in_open_data_library | yes/no | derived | The reference is also in the Open Data Library's list of funded activities

[odl_funded_activities] One project in the Open Data Library's list of funded activities :: ref :: {ODL}/projects)
row | integer | derived | Row number in the spreadsheet (the header is row 1)
ref | text | Ref # | Project reference
modality | text | Modality | Approval modality, as published (PAP or SAP)
project_name | text | Project Name | Project title
entity_acronym | text | Entity | Short name of the accredited entity
countries | text | Countries | Country names, separated by commas
board_meeting | text | BM | Board meeting at which the project was approved
sector | text | Sector | Public or Private
theme | text | Theme | Adaptation, Mitigation or Cross-cutting
size | text | Project Size | Project size category
ess_category | text | ESS Category | Environmental and social safeguards category
gcf_funding | number | FA Financing | GCF funding in US dollar equivalents
n_countries | integer | derived | Number of names in countries

[readiness] One row of the Readiness export :: row :: {ODL}/readiness)
row | integer | derived | Row number in the spreadsheet (the header is row 1)
ref | text | Ref # | Grant reference, for example MLI-RS-001; some rows carry a label instead, or nothing
activity | text | Activity | Activity type; empty on many rows
title | text | Project Title | Title of the grant
country | text | Country | Country name, or several names separated by commas
delivery_partner | text | Delivery Partner | Short name of the delivery partner
region_code | text | Region | Region code: AFR, APAC, ECM or LAC
sids | yes/no | SIDS | Small island developing State
ldc | yes/no | LDCs | Least developed country
nap | yes/no | NAP | The NAP column of the export (adaptation planning), as published
status | text | Status | Status of the grant, as published
approved_date | date | Approved Date | Approval date ("1 May 2015" is stored as 2015-05-01)
financing | number | Financing | Financing in US dollars, as published
approved_date_format | text | derived | How the date was written, with digits replaced by # (for example "# Sept #")
n_countries | integer | derived | Number of names in country
approved_year | integer | derived | Calendar year of approved_date

[readiness_countries] One Readiness row and one country named in it :: row, country :: The readiness table, with multi-country rows split
row | integer | derived | Row number of the Readiness export
ref | text | Ref # | Grant reference of that row
country | text | Country | One country name from the row
iso3 | text | derived | Three-letter code from the countries table; missing when the name is not in that table
n_countries_in_row | integer | derived | Number of countries named in the row
row_financing | number | Financing | Financing of the whole row (it is not divided between the countries)

[accredited_entities] One entity in the Entities export :: entity_acronym :: {ODL}/entities)
row | integer | derived | Row number in the spreadsheet (the header is row 1)
entity_acronym | text | Entity | Short name of the entity
entity_name | text | Name | Full name of the entity
country | text | Country | Country of the entity
dae | yes/no | DAE | Direct access entity
entity_type | text | Type | National, Regional or International
stage | text | Stage | Accreditation stage, as published
board_meeting | text | BM | Board meeting, as published; empty on many rows
size | text | Size | Size category; some rows list several and some have none
sector | text | Sector | Public or Private
n_approved | integer | # Approved | Number of approved projects
gcf_funding | number | FA Financing | GCF funding of those projects in US dollar equivalents

[countries] One country in the Countries export :: iso3 :: {ODL}/countries)
row | integer | derived | Row number in the spreadsheet (the header is row 1)
iso3 | text | ISO3 | Three-letter country code
country | text | Country Name | Country name
region | text | Region | GCF region of the country
sids | yes/no | SIDS | Small island developing State
ldc | yes/no | LDCs | Least developed country
n_readiness | integer | # RP | Number of Readiness grants
n_funded_activities | integer | # FA | Number of funded activities
readiness_financing | number | RP Financing $ | Readiness financing in US dollars
gcf_funding | number | FA Financing $ | GCF funding of funded activities in US dollar equivalents

[parse_issues] One source value that could not be read ::  :: Written while the tables are built
table | text | derived | Table the value belongs to
ref | text | derived | Project reference, or the spreadsheet row
field | text | derived | Column the value belongs to
raw_value | text | derived | The value exactly as it was in the source
"""

# project_summary starts with every column of projects, then adds the columns listed under it above
INHERITS = {"project_summary": "projects"}


@dataclass(frozen=True)
class Column:
    name: str
    type: str
    source: str
    description: str


@dataclass(frozen=True)
class Table:
    name: str
    grain: str
    key: tuple
    source: str
    columns: dict


def _parse(spec: str) -> dict:
    tables: dict = {}
    current = None
    for line in spec.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("["):
            name, rest = line[1:].split("]", 1)
            grain, key, source = (part.strip() for part in rest.split("::"))
            current = Table(name, grain, tuple(k.strip() for k in key.split(",") if k.strip()), source, {})
            tables[name] = current
            continue
        name, kind, source, description = (part.strip() for part in line.split("|", 3))
        if kind not in TYPES:
            raise ValueError(f"{current.name}.{name}: unknown type {kind!r}")
        current.columns[name] = Column(name, kind, source, description)
    for child, parent in INHERITS.items():
        own = dict(tables[child].columns)
        tables[child].columns.clear()
        tables[child].columns.update(tables[parent].columns)
        tables[child].columns.update(own)
    return tables


TABLES: dict = _parse(SPEC)


def _cast(values: pd.Series, kind: str) -> pd.Series:
    if kind == "text":
        text = values.astype("string")
        return text.mask(text.str.len() == 0)          # an empty text and a missing one are stored the same way
    if kind == "integer":
        return pd.to_numeric(values).astype("Int64")   # fails loudly if a value is not a whole number
    if kind == "number":
        return pd.to_numeric(values).astype("float64")
    if kind == "date":
        return pd.to_datetime(values).astype("datetime64[ns]")
    return values.astype("boolean")


def conform(tables: dict, strict: bool = True) -> dict:
    """Cast every column to the type the dictionary declares, in place, and return the tables.

    With ``strict`` a table or column that the dictionary does not describe, or a described column that is
    missing, raises an error. Without it, only what is present and described is cast.
    """
    for name, frame in tables.items():
        if name not in TABLES:
            if strict:
                raise KeyError(f"table {name!r} is not in the data dictionary")
            continue
        described = TABLES[name].columns
        unknown = [c for c in frame.columns if c not in described]
        missing = [c for c in described if c not in frame.columns]
        if strict and (unknown or missing):
            raise KeyError(f"table {name!r}: not in the dictionary {unknown}, missing from the table {missing}")
        for column in frame.columns:
            if column in described:
                frame[column] = _cast(frame[column], described[column].type)
    return tables


def data_dictionary() -> pd.DataFrame:
    """One row per column of every table: its type, the source field it comes from and what it means."""
    rows = [{"table": table.name, "column": column.name, "type": column.type, "source_field": column.source,
             "description": column.description}
            for table in TABLES.values() for column in table.columns.values()]
    return pd.DataFrame(rows, columns=["table", "column", "type", "source_field", "description"])


def table_catalogue() -> pd.DataFrame:
    """One row per table: what one row is, which columns identify it and where it comes from."""
    rows = [{"table": table.name, "one_row_is": table.grain, "key": ", ".join(table.key), "columns": len(table.columns),
             "source": table.source} for table in TABLES.values()]
    return pd.DataFrame(rows, columns=["table", "one_row_is", "key", "columns", "source"])
