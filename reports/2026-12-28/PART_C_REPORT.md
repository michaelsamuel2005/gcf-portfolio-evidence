# Part C: reading facts from 40 funding proposals, download of 2026-12-28

> Independent practice project on the Green Climate Fund's public data. Not GCF's internal data and not an official assessment. The data was first published by the Green Climate Fund (https://www.greenclimate.fund). This project is not endorsed by the Green Climate Fund.

This page is written by `python -m gcf_portfolio.part_c`. Every number comes from the tables next to it (`part_c_*.csv`).

## What was done

- **Documents.** The approved funding proposals of 40 projects, chosen by rule in step 1: 30 development documents, on which the method was worked out, and 10 held-back documents, which were not opened while the method was written. Together they have 3,291 pages; 3 pages have almost no text.
- **Fields.** 11 facts per document: title, entity, countries, sector, theme, size, risk category, result areas, gcf funding, direct beneficiaries, lifetime co2 t.
- **Reference.** The value GCF publishes for the project in the download. A value read from the document either agrees with it or does not. "Does not agree" is not "wrong": the published value may have changed since the proposal was approved, so those cases are listed for a person to check.
- **Agreement.** Choices must be the same choice; lists of countries and result areas the same set; titles at least 90% alike, ignoring case, accents and punctuation; entities alike in the same way by full name, or the same by short name; GCF funding the same currency and within 0.5%; beneficiaries and emissions within 5%. Where GCF publishes no value, giving none counts as agreement.
- **Systems.** A rule-based extraction with no model (the baseline), and a language model that must give a page and a quote for every value, once reading the first six pages and once reading pages found by search.

## Which pages hold the figures

For the three figure fields, a page "states the figure" if it contains a number that agrees with the published one. The table counts the documents in which at least one such page is among the pages each way of choosing reads.

| Field | Documents with a page that states the figure | Read by: first six pages | Read by: pages found by search | Documents with no such page |
| --- | --- | --- | --- | --- |
| gcf funding | 37 | 29 | 35 | 3 |
| direct beneficiaries | 29 | 23 | 28 | 0 |
| lifetime co2 t | 20 | 15 | 19 | 0 |

## Agreement with the published values: development documents (30)

| Field | Rules | Model, first pages (first run) | Model, retrieved pages (first run) |
| --- | --- | --- | --- |
| title | 29 of 30 | 30 of 30 | 29 of 30 |
| entity | 30 of 30 | 29 of 30 | 28 of 30 |
| countries | 27 of 30 | 27 of 30 | 26 of 30 |
| sector | 20 of 30 | 28 of 30 | 28 of 30 |
| theme | 27 of 30 | 29 of 30 | 29 of 30 |
| size | 18 of 30 | 21 of 30 | 20 of 30 |
| risk category | 21 of 30 | 17 of 30 | 23 of 30 |
| result areas | 25 of 30 | 27 of 30 | 27 of 30 |
| gcf funding | 20 of 30 | 20 of 30 | 27 of 30 |
| direct beneficiaries | 14 of 30 | 18 of 30 | 20 of 30 |
| lifetime co2 t | 25 of 30 | 28 of 30 | 27 of 30 |
| **All fields** | **256 of 330 (78%)** | **274 of 330 (83%)** | **284 of 330 (86%)** |

## Agreement with the published values: held-back documents (10)

| Field | Rules | Model, first pages (first run) | Model, retrieved pages (first run) |
| --- | --- | --- | --- |
| title | 10 of 10 | 10 of 10 | 10 of 10 |
| entity | 10 of 10 | 8 of 10 | 8 of 10 |
| countries | 9 of 10 | 9 of 10 | 9 of 10 |
| sector | 6 of 10 | 9 of 10 | 9 of 10 |
| theme | 9 of 10 | 9 of 10 | 10 of 10 |
| size | 6 of 10 | 7 of 10 | 7 of 10 |
| risk category | 3 of 10 | 4 of 10 | 7 of 10 |
| result areas | 6 of 10 | 7 of 10 | 7 of 10 |
| gcf funding | 7 of 10 | 6 of 10 | 9 of 10 |
| direct beneficiaries | 2 of 10 | 7 of 10 | 8 of 10 |
| lifetime co2 t | 5 of 10 | 5 of 10 | 8 of 10 |
| **All fields** | **73 of 110 (66%)** | **81 of 110 (74%)** | **92 of 110 (84%)** |

## Choosing between the two ways of reading pages

The way was chosen on the development documents only, by a rule fixed before any run: the higher agreement over all runs wins and a tie goes to the first six pages. Chosen: **retrieved pages**. The held-back table above is the test of that choice.

## All three runs, not only the first

| System | Documents | Agreeing pairs in each run | Average |
| --- | --- | --- | --- |
| Model, first pages | development | 274, 276, 275 of 330 | 83% |
| Model, first pages | held back | 81, 82, 81 of 110 | 74% |
| Model, retrieved pages | development | 284, 276, 280 of 330 | 85% |
| Model, retrieved pages | held back | 92, 91, 91 of 110 | 83% |
| Rules | development | 256 of 330 | 78% |
| Rules | held back | 73 of 110 | 66% |

Difference in agreement, averaged over runs, in percentage points. The interval comes from resampling whole documents (10,000 times). An interval that includes zero does not settle which system is better on that set.

| Chosen system compared with | Documents | Difference | 95% interval |
| --- | --- | --- | --- |
| Model, first pages | development (30) | +1.5 | -3.3 to +5.8 |
| Rules | development (30) | +7.3 | +1.2 to +13.3 |
| Model, first pages | held back (10) | +9.1 | +2.1 to +16.7 |
| Rules | held back (10) | +16.7 | +8.8 to +25.2 |

**Unreadable answers.** 3 of 240 answers could not be read as JSON (FP007, retrieved pages, run 1; FP191, retrieved pages, run 2; FP007, retrieved pages, run 3). All their facts count as not given.

## Is the model steady, and does it show its evidence?

| System | Documents | Pairs with three runs | Same value in every run | Values given | Quote found on the cited page |
| --- | --- | --- | --- | --- | --- |
| Model, first pages | development | 330 | 318 (96%) | 837 | 664 (79%) |
| Model, first pages | held back | 110 | 105 (95%) | 290 | 218 (75%) |
| Model, retrieved pages | development | 330 | 300 (91%) | 864 | 669 (77%) |
| Model, retrieved pages | held back | 110 | 109 (99%) | 307 | 213 (69%) |

The last column is the strict test: the quote must be on the page word for word. The next table says what happened to the others. "Shortened" means that the model left words out with an ellipsis and every remaining piece is on the cited page.

| System | Documents | Exact | Shortened, all pieces on the page | Not found | No quote |
| --- | --- | --- | --- | --- | --- |
| Model, first pages | development | 664 | 56 | 88 | 29 |
| Model, first pages | held back | 218 | 27 | 36 | 9 |
| Model, retrieved pages | development | 669 | 72 | 110 | 13 |
| Model, retrieved pages | held back | 213 | 51 | 38 | 5 |

Model as named by the service: gpt-4.1-mini-2025-04-14. Prompt version 2026-12-30.1. Settings asked for: temperature 0, a fixed seed, JSON output. 240 answers are kept in `part_c_answers/`.

## What needs a person

`part_c_review.csv` lists every pair of the chosen model system that does not agree with the published value, with empty columns for what the document says and who checked. Until that check is done, no disagreement is settled either way.

## Limits

- One download and 40 documents, chosen by rule but few. The held-back set has ten.
- The published value is the reference, not the truth about the document.
- The tables by run, the intervals and the breakdown of quotes were added after the model run. The rules for what agrees, the prompt and the choice of pages were not changed after it.
- The rule-based baseline was written from the development documents and knows three layouts of the proposal form.
- It is not an evaluation of the Green Climate Fund or of any project or entity.

## Reproduce

```
python -m gcf_portfolio.fetch_proposals --snapshot 2026-12-28
python -m gcf_portfolio.part_c rules --snapshot 2026-12-28
python -m gcf_portfolio.part_c report --snapshot 2026-12-28   # again from the kept answers
```
