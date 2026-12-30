"""Writes the made-up test download in tests/fixtures/snapshot/.

Nothing here is Green Climate Fund data. The references (FP901 to FP909, SAP903), names, amounts and dates are
invented. The files have the shape of the real downloads (one JSON file of nested project records and four
spreadsheets in which every cell is text), and most records carry planted problems so that each check can be
shown to flag exactly the record it should. tests/test_rules.py lists what each check is expected to flag.

Run it again after changing it:  python tests/fixtures/make_fixtures.py
"""
from __future__ import annotations

import json
from pathlib import Path

from openpyxl import Workbook

OUT = Path(__file__).parent / "snapshot"
EUR_PER_USD = 0.8
RATE_DATE = "2026-12-15"
AREAS = [("Energy generation and access", "Mitigation"), ("Transport", "Mitigation"),
         ("Buildings, cities, industries, and appliances", "Mitigation"), ("Forest and land use", "Mitigation"),
         ("Livelihoods of people and communities", "Adaptation"), ("Health, food, and water security", "Adaptation"),
         ("Infrastructure and built environment", "Adaptation"), ("Ecosystems and ecosystem services", "Adaptation")]


def day(text):
    return None if text is None else f"{text}T00:00:00.000Z"


def rate(currency):
    return {"CurrencyCode": currency, "EffectiveDate": RATE_DATE, "ExchangeRate": 1 if currency == "USD" else EUR_PER_USD,
            "Source": "Made-up"}


def usd(amount, currency):
    return amount if currency == "USD" else amount / EUR_PER_USD


def line(line_id, meeting, source, instrument, amount, currency="USD"):
    return {"BM": meeting, "Budget": amount, "BudgetUSDeq": usd(amount, currency), "Currency": currency,
            "CurrentExchangeRate": rate(currency), "Instrument": instrument, "ProjectBudgetID": line_id,
            "Source": source, "SourceID": 5 if source == "GCF" else 9}


def payment(row_id, entity, amount, date, currency="USD", usd_eq=None):
    row = {"AmountDisbursed": amount, "AmountDisbursedUSDeq": usd(amount, currency) if usd_eq is None else usd_eq,
           "Currency": currency, "CurrentExchangeRate": rate(currency), "Entity": entity,
           "ProjectDisbursementID": row_id}
    if date is not None:          # a row without a date has no DateEffective at all
        row["DateEffective"] = date
    return row


def country(country_id, name, iso3, region, gcf, cofinancing, ldc=False, sids=False):
    return {"CountryID": country_id, "CountryName": name, "ISO3": iso3, "Region": region, "LDCs": ldc, "SIDS": sids,
            "Financing": [{"CoFinancing": cofinancing, "Currency": "USD", "GCF": gcf, "Total": gcf + cofinancing}]}


def entity(entity_id, acronym, name, access, kind, accredited, sector="Public"):
    return {"Access": access, "AccreditationDate": accredited, "Acronym": acronym, "ESS": "Made-up category",
            "EntityID": entity_id, "Name": name, "Sector": sector, "Type": kind,
            "FiduciaryStandards": [{"FiduciaryStandard": "Basic", "Size": "Small"},
                                   {"FiduciaryStandard": "Project Management", "Size": "Small"}]}


def shares(*values):
    return [{"Area": area, "Type": kind, "Value": value if isinstance(value, str) else f"{value:.2f}%"}
            for (area, kind), value in zip(AREAS, values)]


def project(ref, number, meeting, approved, status, theme, sector, size, risk, gcf, cofinancing, total, countries,
            entities, funding, disbursements, areas, start=None, completion=None, cancelled=None):
    return {"ApprovalDate": day(approved), "ApprovedRef": ref, "BoardMeeting": meeting, "Countries": countries,
            "DateCancelled": day(cancelled), "DateClosing": day(completion), "DateCompletion": day(completion),
            "DateImplementationStart": day(start), "DirectBeneficiaries": 1000 * number, "Disbursements": disbursements,
            "DurationMonths": 60, "EndDate": None, "Entities": entities, "Funding": funding,
            "IndirectBeneficiaries": 5000 * number, "LifeTimeCO2": None if theme == "Adaptation" else 250000,
            "ProjectName": f"Made-up test project {number}", "ProjectURL": f"https://example.org/made-up/{ref}",
            "ProjectsID": 90000 + number, "ResultAreas": areas, "RiskCategory": risk, "Sector": sector, "Size": size,
            "StartDate": None, "Status": status, "Theme": theme, "TotalCoFinancing": cofinancing,
            "TotalGCFFunding": gcf, "TotalValue": total}


AFRICA, ASIA, LAC = "Africa", "Asia and the Pacific", "Latin America and the Caribbean"
M = 1_000_000

PROJECTS = [
    # FP901: nothing wrong. No check may flag it.
    project("FP901", 1, "B.31", "2022-03-17", "Under Implementation", "Adaptation", "Public", "Small", "Category B",
            10 * M, 2 * M, 12 * M,
            [country(1, "Kenya", "KEN", AFRICA, 10 * M, 2 * M)],
            [entity(11, "MNE", "Made-up National Entity", "Direct", "National", "2019-07-08")],
            [line(1, "B.31", "GCF", "Grants", 10 * M), line(2, "B.31", "Co-Financing", "in-kind", 2 * M)],
            [payment(1, "MNE", 3 * M, "2022-10-05"), payment(2, "MNE", 2.5 * M, "2023-11-20")],
            shares(0, 0, 0, 0, 60, 40, 0, 0), start="2022-09-01", completion="2027-09-01"),
    # FP902: three countries in two regions, a euro line, and a zero-amount row without a date (D01, D05).
    project("FP902", 2, "B.24", "2019-11-13", "Under Implementation", "Cross-cutting", "Private", "Large",
            "Intermediation 2", 100 * M, 200 * M, 300 * M,
            [country(2, "Fiji", "FJI", ASIA, 30 * M, 60 * M, sids=True),
             country(3, "Malawi", "MWI", AFRICA, 30 * M, 60 * M, ldc=True),
             country(4, "Ghana", "GHA", AFRICA, 40 * M, 80 * M)],
            [entity(12, "MIB", "Made-up International Bank", "International", "International", "2016-03-09", "Private")],
            [line(3, "B.24", "GCF", "Senior Loans", 40 * M, "EUR"), line(4, "B.24", "GCF", "Equity", 50 * M),
             line(5, "B.24", "Co-Financing", "Senior Loans", 200 * M)],
            [payment(3, "MIB", 20 * M, "2020-12-01"), payment(4, "MIB", 10 * M, "2021-06-15", "EUR"),
             payment(5, "MIB", 0, None)],
            shares(50, 0, 0, 0, 0, 50, 0, 0), start="2020-08-20", completion="2030-08-20"),
    # SAP903: approved, not started, no co-financing. The Open Data Library gives another amount for it (X03).
    project("SAP903", 3, "B.46", "2026-10-28", "Approved", "Adaptation", "Public", "Micro", "Category C",
            9 * M, None, 9 * M,
            [country(5, "Nepal", "NPL", ASIA, 9 * M, 0, ldc=True)],
            [entity(13, "MRE", "Made-up Regional Entity", "Direct", "Regional", "2021-02-01")],
            [line(6, "B.46", "GCF", "Grants", 9 * M)], None, shares(0, 0, 0, 0, 0, 0, 0, 100)),
    # FP904B: odd reference (P02), under implementation with no start date (P07), a share that cannot be read (P10),
    # no funding lines (F01).
    project("FP904B", 4, "B.27", "2020-11-13", "Under Implementation", "Mitigation", "Public", "Small", "Category B",
            20 * M, 5 * M, 25 * M,
            [country(6, "Peru", "PER", LAC, 20 * M, 5 * M)],
            [entity(14, "MIA", "Made-up International Agency", "International", "International", "2015-07-09")],
            None, None, shares(0, "n/a", 0, 100, 0, 0, 0, 0)),
    # FP905: start before approval (P05), totals that do not add up (P09), a payment before approval (D02), more paid
    # than approved (D04), entity accredited after approval (E01), direct access with an international entity (E02).
    project("FP905", 5, "B.21", "2018-10-20", "Discontinued", "Mitigation", "Public", "Medium", "Category B",
            60 * M, 40 * M, 90 * M,
            [country(7, "Viet Nam", "VNM", ASIA, 60 * M, 40 * M)],
            [entity(15, "MA5", "Made-up Agency Five", "Direct", "International", "2019-02-28")],
            [line(7, "B.21", "GCF", "Grants", 60 * M), line(8, "B.21", "Co-Financing", "Grants", 40 * M)],
            [payment(6, "MA5", 30 * M, "2018-09-01"), payment(7, "MA5", 35 * M, "2019-03-01")],
            shares(100, 0, 0, 0, 0, 0, 0, 0), start="2018-06-01", cancelled="2021-05-05"),
    # FP906: completion before start (P06), status Approved with a start date and a payment (P08), adaptation theme
    # with a mitigation share (P11), unknown size (P12), country amounts (C02) and GCF lines (F02) that do not add up
    # to the GCF funding, an undefined instrument (F03), a row dated after the download (D03).
    project("FP906", 6, "B.37", "2023-10-25", "Approved", "Adaptation", "Public", "Tiny", "Category B",
            30 * M, 10 * M, 40 * M,
            [country(8, "Samoa", "WSM", ASIA, 10 * M, 5 * M, sids=True),
             country(9, "Tonga", "TON", ASIA, 10 * M, 5 * M, sids=True)],
            [entity(16, "MA6", "Made-up Agency Six", "International", "International", "2017-10-02")],
            [line(9, "B.37", "GCF", "Undefined", 25 * M), line(10, "B.37", "Co-Financing", "in-kind", 10 * M)],
            [payment(8, "MA6", 1 * M, "2031-01-15")],
            shares(0, 30, 0, 0, 70, 0, 0, 0), start="2024-02-01", completion="2023-12-31"),
    # FP907: lapsed and otherwise clean. It is not in the Open Data Library's list (X01).
    project("FP907", 7, "B.18", "2017-10-02", "Lapsed", "Mitigation", "Private", "Medium", "Category B",
            15 * M, 0, 15 * M,
            [country(4, "Ghana", "GHA", AFRICA, 15 * M, 0)],
            [entity(17, "MLE", "Made-up Local Entity", "Direct", "National", "2016-12-14", "Private")],
            [line(11, "B.18", "GCF", "Senior Loans", 15 * M)], None, shares(100, 0, 0, 0, 0, 0, 0, 0)),
    # FP908: start on the approval day (P13); a GCF line listed again under a later Board meeting (F04, F05, and F02
    # because every row is added up) and one more line from that meeting (F04); a negative row (D05); a payment in
    # euros without a euro line (D06) whose US dollar equivalent does not follow the rate (D07); an entity with no
    # accreditation date (E03) that is not in the entity list (X08).
    project("FP908", 8, "B.40", "2024-10-23", "Under Implementation", "Adaptation", "Public", "Small", "Category C",
            8 * M, 2 * M, 10 * M,
            [country(6, "Peru", "PER", LAC, 8 * M, 2 * M)],
            [entity(18, "MXX", "Made-up Unlisted Fund", "International", "International", None, "Private")],
            [line(12, "B.40", "GCF", "Grants", 8 * M), line(13, "B.40", "Co-Financing", "Grants", 2 * M),
             line(12, "B.42", "GCF", "Grants", 8 * M), line(14, "B.42", "Co-Financing", "in-kind", 0.5 * M)],
            [payment(9, "MXX", 2 * M, "2025-01-10"), payment(10, "MXX", -0.5 * M, "2025-06-30"),
             payment(11, "MXX", 1 * M, "2025-09-01", "EUR", usd_eq=1.4 * M)],
            shares(0, 0, 0, 0, 0, 0, 100, 0), start="2024-10-23", completion="2029-10-23"),
]

# The four exports. Every cell is text, as in the real files. FP907 is left out of the project list (X01) and FP909
# is only there (X02).
LISTED_PROJECTS = [
    ["Ref #", "Modality", "Project Name", "Entity", "Countries", "BM", "Sector", "Theme", "Project Size", "ESS Category",
     "FA Financing"],
    ["FP901", "PAP", "Made-up test project 1", "MNE", "Kenya", "B.31", "Public", "Adaptation", "Small", "Category B", "10000000"],
    ["FP902", "PAP", "Made-up test project 2", "MIB", "Fiji, Malawi, Ghana", "B.24", "Private", "Mitigation", "Large",
     "Intermediation 2", "100000000"],                                                      # X04: theme differs
    ["SAP903", "SAP", "Made-up test project 3", "MRE", "Nepal", "B.46", "Public", "Adaptation", "Micro", "Category C",
     "9500000"],                                                                            # X03: amount differs
    ["FP904B", "PAP", "Made-up test project 4", "MIA", "Peru", "B.27", "Public", "Mitigation", "Small", "Category B", "20000000"],
    ["FP905", "PAP", "Made-up test project 5", "MA5", "Viet Nam", "B.21", "Public", "Mitigation", "Medium", "Category B", "60000000"],
    ["FP906", "PAP", "Made-up test project 6", "MA6", "Samoa", "B.37", "Public", "Adaptation", "Tiny", "Category B",
     "30000000"],                                                                           # X05: one country, not two
    ["FP908", "PAP", "Made-up test project 8", "MXX", "Peru", "B.40", "Public", "Adaptation", "Small", "Category C", "8000000"],
    ["FP909", "PAP", "Made-up test project 9", "MNE", "Kenya", "B.44", "Public", "Adaptation", "Small", "Category C", "5000000"],
]

ENTITIES = [
    ["Entity", "Name", "Country", "DAE", "Type", "Stage", "BM", "Size", "Sector", "# Approved", "FA Financing"],
    ["MNE", "Made-up National Entity", "Kenya", "TRUE", "National", "Effectiveness", "B.22", "Small", "Public", "1", "10000000"],
    ["MIB", "Made-up International Bank", "Fiji", "FALSE", "International", "Effectiveness", None, "Large", "Private", "1", "100000000"],
    ["MRE", "Made-up Regional Entity", "Nepal", "TRUE", "Regional", "Accredited", None, "Micro", "Public", "2", "9000000"],  # X06
    ["MIA", "Made-up International Agency", "Peru", "FALSE", "International", "Effectiveness", None, "Small", "Public", "1", "20000000"],
    ["MA5", "Made-up Agency Five", "Viet Nam", "TRUE", "International", "Effectiveness", None, "Medium, Small", "Public", "1",
     "60000000"],                                                                           # N01: two sizes
    ["MA6", "Made-up Agency Six", "Samoa", "FALSE", "International", "Effectiveness", None, "Medium", "Public", "1", "31000000"],  # X07
    ["MLE", "Made-up Local Entity", "Ghana", "TRUE", "National", "Effectiveness", None, "Medium", "Private", "1", "15000000"],
    ["MZZ", "Made-up Entity Without Projects", "Tonga", "TRUE", "National", "Accredited", None, None, "Public", "0", "0"],  # N01
]

COUNTRIES = [
    ["ISO3", "Country Name", "Region", "SIDS", "LDCs", "# RP", "# FA", "RP Financing $", "FA Financing $"],
    ["KEN", "Kenya", AFRICA, "FALSE", "FALSE", "2", "1", "800000", "10000000"],
    ["FJI", "Fiji", ASIA, "TRUE", "FALSE", "1", "1", "450000", "30000000"],     # X12: the rows add up to 400000
    ["MWI", "Malawi", AFRICA, "FALSE", "TRUE", "0", "2", "0", "30000000"],      # X09: one listed project names Malawi
    ["GHA", "Ghana", AFRICA, "FALSE", "FALSE", "2", "1", "100000", "40000000"],  # X11: one Readiness row names Ghana
    ["NPL", "Nepal", ASIA, "FALSE", "TRUE", "1", "1", "250000", "9000000"],
    ["PER", "Peru", LAC, "FALSE", "FALSE", "2", "2", "74000", "28000000"],
    ["VNM", "Viet Nam", ASIA, "FALSE", "FALSE", "0", "1", "0", "60000000"],
    ["WSM", "Samoa", ASIA, "TRUE", "FALSE", "1", "1", "300000", "10000000"],
    ["TON", "Tonga", ASIA, "TRUE", "FALSE", "1", "1", "300000", "20000000"],    # X10: the project records give 10000000
    ["ZZZ", "Made-up Territory", "Non-Eligible", "FALSE", "FALSE", "0", "0", "0", "0"],   # K01
]

READINESS = [
    ["Ref #", "Activity", "Project Title", "Country", "Delivery Partner", "Region", "SIDS", "LDCs", "NAP", "Status",
     "Approved Date", "Financing"],
    ["KEN-RS-001", "Made-up activity A", "Made-up grant one", "Kenya", "PartnerA", "AFR", "FALSE", "FALSE", "FALSE", "Completed",
     "1 May 2015", "300000"],                                                                        # row 2: clean
    ["KEN-RS-002", None, "Made-up grant two", "Kenya", "PartnerA", "AFR", "FALSE", "FALSE", "FALSE", "Disbursed",
     "3 Mar 2021", "500000"],                                                                        # row 3: R05
    ["FJI-RS-001", "Made-up activity B", "Made-up grant three", "Fiji", None, "APAC", "TRUE", "FALSE", "FALSE", "Approved",
     "14 Sept 2022", "400000"],                                                                      # row 4: R04, R06
    [None, "Made-up activity A", "Made-up grant four", "Ghana", "PartnerB", "AFR", "FALSE", "FALSE", "FALSE", "Completed",
     "9 Jun 2016", "100000"],                                                                        # row 5: R01
    ["RosterFirm", "Made-up activity C", "Made-up support", "Peru", "PartnerC", "LAC", "FALSE", "FALSE", "FALSE", "Completed",
     "26 Jun 2015", "37000"],                                                                        # row 6: R02, R03, R08
    ["RosterFirm", "Made-up activity C", "Made-up support", "Peru", "PartnerC", "LAC", "FALSE", "FALSE", "FALSE", "Completed",
     "26 Jun 2015", "37000"],                                                                        # row 7: the same row again
    ["NPL-DAE-001", "Made-up activity B", "Made-up grant five", "Nepal", "PartnerD", "APAC, AP", "FALSE", "TRUE", "TRUE",
     "Disbursed", "2 Feb 2020", "250000"],                                                           # row 8: R07
    ["WSM-RS-001", "Made-up activity A", "Made-up grant six", "Samoa, Tonga", "PartnerE", "APAC", "TRUE", "FALSE", "FALSE",
     "Disbursed", "5 Jul 2019", "600000"],                                                           # row 9: two countries
    ["ATL-RS-001", "Made-up activity A", "Made-up grant seven", "Atlantis", "PartnerF", "APAC", "FALSE", "FALSE", "FALSE",
     "Approved", "12 Dec 2026", "90000"],                                                            # row 10: R09
]


def write_sheet(path: Path, rows: list) -> None:
    book = Workbook()
    sheet = book.active
    sheet.title = "Sheet 1"
    for row in rows:
        sheet.append(row)
    book.save(path)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "gcf_projects_api.json", "w", encoding="utf-8") as handle:
        json.dump(PROJECTS, handle, indent=1)
        handle.write("\n")
    write_sheet(OUT / "ODL-Export-projects-1700000000001.xlsx", LISTED_PROJECTS)
    write_sheet(OUT / "ODL-Export-readiness-1700000000002.xlsx", READINESS)
    write_sheet(OUT / "ODL-Export-entities-1700000000003.xlsx", ENTITIES)
    write_sheet(OUT / "ODL-Export-countries-1700000000004.xlsx", COUNTRIES)
    print(f"wrote {len(list(OUT.iterdir()))} files to {OUT}")


if __name__ == "__main__":
    main()
