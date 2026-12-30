# Part A report: download of 2026-12-28

Independent practice project on the Green Climate Fund's public data. Not GCF's internal data and not an official assessment. The data was first published by the Green Climate Fund (https://www.greenclimate.fund). This project is not endorsed by the Green Climate Fund.

Every figure below describes the files downloaded on 2026-12-28 (snapshot `2026-12-28`) and nothing else. This file is written by `python -m gcf_portfolio.part_a`; no number in it is typed by hand.

## 1. The download

| File | Bytes | SHA-256 (first 16 characters) | Exported (UTC) |
| --- | --- | --- | --- |
| ODL-Export-countries-1798494099771.xlsx | 15,972 | 69a37392503c5ae0 | 2026-12-28 21:41:39 |
| ODL-Export-entities-1798494089531.xlsx | 20,136 | f8d03588b7107f9c | 2026-12-28 21:41:29 |
| ODL-Export-projects-1798494062785.xlsx | 42,135 | 33f63a90560725cb | 2026-12-28 21:41:02 |
| ODL-Export-readiness-1798494076210.xlsx | 89,666 | 50fbea1e04e709d2 | 2026-12-28 21:41:16 |
| gcf_projects_api.json | 2,870,246 | b13d9abae7c482e3 |  |

Project records in the API file carry the expected fields.

## 2. Tables built

| Table | Rows | Columns | One row is | Key | Key identifies every row |
| --- | --- | --- | --- | --- | --- |
| projects | 394 | 26 | One funded activity (project or programme) | ref | yes |
| project_countries | 1,129 | 11 | One project and one of its countries | ref, iso3 | yes |
| project_entities | 394 | 11 | One project and its accredited entity | ref, entity_id | yes |
| funding_lines | 1,814 | 11 | One funding line of a project, as listed under one Board meeting | budget_id, board_meeting | yes |
| disbursements | 1,172 | 9 | One disbursement row of a project | disbursement_id | yes |
| result_areas | 3,152 | 4 | One project and one result area | ref, area | yes |
| project_summary | 394 | 56 | One project, with values worked out from the other tables | ref | yes |
| parse_issues | 1 | 4 | One source value that could not be read | none |  |
| odl_funded_activities | 379 | 13 | One project in the Open Data Library's list of funded activities | ref | yes |
| readiness | 938 | 16 | One row of the Readiness export | row | yes |
| readiness_countries | 1,186 | 6 | One Readiness row and one country named in it | row, country | yes |
| accredited_entities | 193 | 12 | One entity in the Entities export | entity_acronym | yes |
| countries | 155 | 10 | One country in the Countries export | iso3 | yes |

`metadata/data_dictionary.csv` describes every column. `completeness.csv`, next to this file, counts the filled and missing values of each one.

## 3. Do the published lists agree?

| Topic | Measure | Value | Note |
| --- | --- | --- | --- |
| Funded activities | Projects in the API file | 394 |  |
| Funded activities | Projects in the Open Data Library's list | 379 |  |
| Funded activities | Projects in both | 379 |  |
| Funded activities | Projects in the API file only | 15 | Lapsed: 10; Discontinued: 5 |
| Funded activities | Projects in the Open Data Library's list only | 0 |  |
| Funded activities | GCF funding of all projects in the API file | 22,999,707,782.69 | US dollar equivalents |
| Funded activities | GCF funding of the projects in both lists, from the API file | 22,004,175,946.69 | US dollar equivalents |
| Funded activities | GCF funding in the Open Data Library's list | 22,004,175,946.69 | US dollar equivalents |
| Funded activities | GCF funding in the country list | 22,004,175,946.80 | US dollar equivalents |
| Funded activities | GCF funding in the entity list | 21,813,480,888.69 | US dollar equivalents |
| Entity list | Entities | 193 |  |
| Entity list | Entities whose number of approved projects equals their projects in the API file | 192 | of 193 |
| Entity list | Entities whose number of approved projects equals their projects in the Open Data Library's list | 181 | of 193 |
| Entity list | Entities whose GCF funding equals that of their projects in the API file | 192 | of 193 |
| Entity list | Entities whose GCF funding equals that of their projects in the Open Data Library's list | 182 | of 193 |
| Entity list | Entities named in project records but not in the entity list | 17 | 19 projects |
| Country list | Countries | 155 |  |
| Country list | Countries whose number of funded activities equals the projects in both lists that name them | 155 | of 155 |
| Country list | Countries whose number of funded activities equals all projects in the API file that name them | 110 | of 155 |
| Country list | Countries whose GCF funding equals the country amounts of the projects in both lists | 138 | of 155 |
| Country list | Countries whose GCF funding equals the country amounts of all projects in the API file | 103 | of 155 |
| Funding lines | Funding-line identifiers listed more than once | 9 | 18 rows in 2 projects |
| Funding lines | Projects whose GCF funding lines do not add up to their GCF funding, all rows as listed | 2 |  |
| Funding lines | Projects whose GCF funding lines do not add up to their GCF funding, every identifier counted once | 0 |  |
| Readiness | Rows in the Readiness export | 938 |  |
| Readiness | Financing in the Readiness export | 872,879,708.92 | US dollars |
| Readiness | Readiness financing in the country list | 872,679,528.86 | US dollars |
| Readiness | Financing of the rows that name a country outside the country list | 200,000 | New Caledonia |
| Readiness | Readiness grants in the country list, added up over countries | 1,185 |  |
| Readiness | Row-and-country pairs in the Readiness export, for countries in the list | 1,185 |  |
| Readiness | Countries whose number of Readiness grants equals the Readiness rows that name them | 155 | of 155 |

## 4. Checks

53 checks were run; 31 of them flagged at least one item, 992 flags in all. A flag is a question for the people who own the data, not a statement that the data is wrong. `validation_flags.csv` lists every flag with its reason, and `metadata/validation_rules.csv` gives the question each check asks. Amounts are compared with a tolerance of one unit of the currency or half of one per cent, whichever is larger.

| Check | Kind | What should hold | Checked item | Checked | Flagged | Distinct keys |
| --- | --- | --- | --- | --- | --- | --- |
| P01 | structure | Every project reference appears once | project | 394 | 0 | 0 |
| P02 | structure | References are FP or SAP followed by three digits | project | 394 | 1 | 1 |
| P03 | completeness | Name, Board meeting, status, theme, sector, size and safeguards category are filled | project | 394 | 0 | 0 |
| P04 | completeness | Every project has an approval date that can be read | project | 394 | 0 | 0 |
| P05 | timing | Implementation does not start before approval | project | 394 | 0 | 0 |
| P06 | timing | Completion is not before the implementation start | project | 394 | 0 | 0 |
| P07 | consistency | A project under implementation or completed has an implementation start date | project | 394 | 0 | 0 |
| P08 | consistency | A project with status 'Approved' has no implementation start date and no payment | project | 394 | 0 | 0 |
| P09 | amounts | Total value equals GCF funding plus co-financing | project | 394 | 0 | 0 |
| P10 | amounts | The result-area shares can all be read and add up to 100 | project | 394 | 1 | 1 |
| P11 | consistency | The theme agrees with the result-area shares | project | 394 | 0 | 0 |
| P12 | structure | Status, theme, sector, size and safeguards category use known values | project | 394 | 0 | 0 |
| P13 | timing | Implementation does not start on the day of approval | project | 394 | 95 | 95 |
| C01 | completeness | Every project has at least one country | project | 394 | 0 | 0 |
| C02 | amounts | GCF financing by country adds up to the project's GCF funding | project | 394 | 9 | 9 |
| F01 | completeness | Every project has at least one funding line | project | 394 | 1 | 1 |
| F02 | amounts | The GCF funding lines add up to the project's GCF funding | project | 394 | 2 | 2 |
| F03 | completeness | Every funding line names its instrument | funding line | 1,814 | 13 | 9 |
| F04 | consistency | Every funding line carries the Board meeting at which the project was approved | funding line | 1,814 | 9 | 2 |
| F05 | structure | No funding line is listed more than once | funding-line identifier | 1,805 | 9 | 2 |
| D01 | completeness | Every disbursement row has a date | disbursement row | 1,172 | 36 | 25 |
| D02 | timing | No payment is dated before the project's approval | disbursement row | 1,172 | 0 | 0 |
| D03 | timing | No disbursement row is dated after the download | disbursement row | 1,172 | 0 | 0 |
| D04 | amounts | In each currency, payments do not exceed the GCF funding lines in that currency | project and currency | 327 | 1 | 1 |
| D05 | amounts | Every disbursement row has an amount above zero | disbursement row | 1,172 | 172 | 60 |
| D06 | consistency | Payments are made in a currency of the project's GCF funding lines | project and currency | 326 | 4 | 4 |
| D07 | amounts | The US dollar equivalent of a row is its amount at the recorded exchange rate | disbursement row | 1,172 | 5 | 2 |
| E01 | timing | The entity was accredited before the project was approved | project and entity | 394 | 0 | 0 |
| E02 | consistency | The access modality agrees with the entity type | project and entity | 394 | 0 | 0 |
| E03 | completeness | The project's entity has an accreditation date | project and entity | 394 | 10 | 10 |
| R01 | completeness | Every Readiness row has a reference | Readiness row | 938 | 2 | 2 |
| R02 | structure | Readiness references look like MLI-RS-001 or GHA-DAE-001 | Readiness row | 938 | 46 | 46 |
| R03 | structure | No Readiness reference is used by more than one row | Readiness reference | 895 | 3 | 3 |
| R04 | structure | Approved dates are all written the same way | Readiness row | 938 | 46 | 46 |
| R05 | completeness | Every Readiness row names its activity type | Readiness row | 938 | 344 | 344 |
| R06 | completeness | Every Readiness row names its delivery partner | Readiness row | 938 | 89 | 89 |
| R07 | structure | The region is one of the four region codes | Readiness row | 938 | 15 | 15 |
| R08 | structure | No two Readiness rows are the same in every column | Readiness row | 938 | 6 | 6 |
| R09 | consistency | Every country named in a Readiness row is in the country list | Readiness row and country | 1,186 | 1 | 1 |
| N01 | structure | Every entity has exactly one size | entity | 193 | 18 | 18 |
| K01 | structure | Every country belongs to one of the four regions | country | 155 | 1 | 1 |
| X01 | reconciliation | Every project in the API file is in the Open Data Library's list | project | 394 | 15 | 15 |
| X02 | reconciliation | Every project in the Open Data Library's list is in the API file | listed project | 379 | 0 | 0 |
| X03 | reconciliation | GCF funding is the same in both project lists | project in both lists | 379 | 0 | 0 |
| X04 | reconciliation | Theme, sector, size, Board meeting, safeguards category and entity are the same in both project lists | project in both lists | 379 | 0 | 0 |
| X05 | reconciliation | The number of countries is the same in both project lists | project in both lists | 379 | 0 | 0 |
| X06 | reconciliation | The entity list's number of approved projects equals the entity's projects in the API file | entity | 193 | 1 | 1 |
| X07 | reconciliation | The entity list's GCF funding equals the GCF funding of the entity's projects in the API file | entity | 193 | 1 | 1 |
| X08 | reconciliation | Every project's entity is in the entity list | project | 394 | 19 | 19 |
| X09 | reconciliation | The country list's number of funded activities equals the projects in both lists that name the country | country | 155 | 0 | 0 |
| X10 | reconciliation | The country list's GCF funding equals the country amounts of the projects in both lists | country | 155 | 17 | 17 |
| X11 | reconciliation | The country list's number of Readiness grants equals the Readiness rows that name the country | country | 155 | 0 | 0 |
| X12 | reconciliation | The country list's Readiness financing equals the financing of the country's Readiness rows | country named only in single-country Readiness rows | 55 | 0 | 0 |

## 5. To know before analysing this download

- Projects by status: Under Implementation 347, Approved 22, Lapsed 10, Completed 9, Discontinued 6.
- 98 of 394 projects have more than one country; the largest has 42.
- 362 of 394 projects have an implementation start date. For 95 of them it is the same day as the approval (73 of the 143 projects approved since 2024), so a time of zero days from approval to implementation is not always a measured value.
- 321 of 394 projects have at least one payment. The 1,172 disbursement rows include 170 with a zero amount and 2 with a negative amount. Only rows above zero are counted as payments; the net amount disbursed includes the negative rows.
- 36 disbursement rows have no date; 36 of them have a zero amount.
- 203 funding lines are in euros. Their US dollar equivalents are worked out at 0.92064 euros per US dollar, dated 2026-12-15, so US dollar equivalents of euro amounts move from one download to the next.
- 9 funding lines are listed a second time under a later Board meeting, in 2 projects. Adding up every row overstates the funding of those projects; with every line identifier counted once, the GCF lines match the project's GCF funding for 2 of 2.
- 344 of 938 Readiness rows have no activity type, none of them approved before 2020; among rows approved in 2026 it is 53 of 57. A breakdown by activity type therefore covers older grants better than recent ones.
- The Open Data Library's list has 379 of the API file's 394 projects; the other 15 have status Lapsed 10, Discontinued 5.

## 6. Values that could not be read

| Table | Key | Column | Value in the source |
| --- | --- | --- | --- |
| result_areas | FP324 | value_pct | % |

## 7. Limits

- One download on one day. The sources change, so the same commands run later give different figures.
- Public data only. A flag cannot be settled from public data alone; that takes the people who hold the records.
- The checks encode assumptions about how the data should behave. They are listed in `metadata/validation_rules.csv` so that each one can be challenged.
- The Open Data Library exports carry fewer columns than its pages display.
- Nothing in the source files is corrected. Values that could not be read are listed above and stored as missing.
