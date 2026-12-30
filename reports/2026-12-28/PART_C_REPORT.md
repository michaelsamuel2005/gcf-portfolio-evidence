# Part C: reading facts from 40 funding proposals, download of 2026-12-28

> Independent practice project on the Green Climate Fund's public data. Not GCF's internal data and not an official assessment. The data was first published by the Green Climate Fund (https://www.greenclimate.fund). This project is not endorsed by the Green Climate Fund.

This page is written by `python -m gcf_portfolio.part_c`. Every number comes from the tables next to it (`part_c_*.csv`).

## What was done

- **Documents.** The approved funding proposals of 40 projects, chosen by rule in step 1: 30 development documents, on which the method was worked out, and 10 held-back documents, which were not opened while the method was written. Together they have 3,291 pages; 3 pages have almost no text.
- **Fields.** 11 facts per document: title, entity, countries, sector, theme, size, risk category, result areas, gcf funding, direct beneficiaries, lifetime co2 t.
- **Reference.** The value GCF publishes for the project in the download. A value read from the document either agrees with it or does not. "Does not agree" is not "wrong": the published value may have changed since the proposal was approved, so those cases are listed for a person to check.
- **Agreement.** Choices must be the same choice; lists of countries and result areas the same set; title and entity the same words; GCF funding the same currency and within 0.5%; beneficiaries and emissions within 5%. Where GCF publishes no value, giving none counts as agreement.
- **Systems.** A rule-based extraction with no model (the baseline). The language-model runs have not been made yet: this report holds the baseline only.

## Which pages hold the figures

For the three figure fields, a page "states the figure" if it contains a number that agrees with the published one. The table counts the documents in which at least one such page is among the pages each way of choosing reads.

| Field | Documents with a page that states the figure | Read by: first six pages | Read by: pages found by search | Documents with no such page |
| --- | --- | --- | --- | --- |
| gcf funding | 37 | 29 | 35 | 3 |
| direct beneficiaries | 29 | 23 | 28 | 0 |
| lifetime co2 t | 20 | 15 | 19 | 0 |

## Agreement with the published values: development documents (30)

| Field | Rules |
| --- | --- |
| title | 29 of 30 |
| entity | 30 of 30 |
| countries | 27 of 30 |
| sector | 20 of 30 |
| theme | 27 of 30 |
| size | 18 of 30 |
| risk category | 21 of 30 |
| result areas | 25 of 30 |
| gcf funding | 20 of 30 |
| direct beneficiaries | 14 of 30 |
| lifetime co2 t | 25 of 30 |
| **All fields** | **256 of 330 (78%)** |

## Agreement with the published values: held-back documents (10)

| Field | Rules |
| --- | --- |
| title | 10 of 10 |
| entity | 10 of 10 |
| countries | 9 of 10 |
| sector | 6 of 10 |
| theme | 9 of 10 |
| size | 6 of 10 |
| risk category | 3 of 10 |
| result areas | 6 of 10 |
| gcf funding | 7 of 10 |
| direct beneficiaries | 2 of 10 |
| lifetime co2 t | 5 of 10 |
| **All fields** | **73 of 110 (66%)** |

## What needs a person

`part_c_review.csv` lists every pair of the baseline that does not agree with the published value, with empty columns for what the document says and who checked. Until that check is done, no disagreement is settled either way.

## Limits

- One download and 40 documents, chosen by rule but few. The held-back set has ten.
- The published value is the reference, not the truth about the document.
- The rule-based baseline was written from the development documents and knows three layouts of the proposal form.
- It is not an evaluation of the Green Climate Fund or of any project or entity.

## Reproduce

```
python -m gcf_portfolio.fetch_proposals --snapshot 2026-12-28
python -m gcf_portfolio.part_c rules --snapshot 2026-12-28
python -m gcf_portfolio.part_c report --snapshot 2026-12-28   # again from the kept answers
```
