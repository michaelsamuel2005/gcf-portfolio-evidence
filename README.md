# gcf-portfolio-evidence

> Independent practice project on the Green Climate Fund's public data. Not GCF's internal data and not an official
> assessment. The data was first published by the [Green Climate Fund](https://www.greenclimate.fund). This project
> is not endorsed by the Green Climate Fund.

The Green Climate Fund publishes its portfolio in two places: an API file of funded activities, and four lists in
its Open Data Library (funded activities, Readiness grants, accredited entities and countries). This project turns
one day's download of those five files into tables that can be analysed, and records how far the tables can be
trusted.

## What one command produces

```
python -m gcf_portfolio.part_a --snapshot 2026-12-28
```

| Output | Where | What it is |
| --- | --- | --- |
| Tidy tables | `data/<snapshot>/` | 13 CSV files: one row per project, per project and country, per funding line, per disbursement row, per Readiness row, and so on |
| Data dictionary | `metadata/` | Every table and column: its meaning, type and the source field it comes from |
| Checks | `reports/<snapshot>/validation_*.csv` | 53 checks on structure, completeness, timing, amounts and agreement between the lists. Each flag carries its reason |
| Comparison of the lists | `reports/<snapshot>/source_reconciliation.csv` | Which projects each published list counts, side by side |
| Report | `reports/<snapshot>/PART_A_REPORT.md` | The above in one page, written by the code |

A flag is a question for the people who own the data, not a statement that the data is wrong.
`metadata/validation_rules.csv` gives the question each check asks.

A second command lists what changed between two downloads:

```
python -m gcf_portfolio.changes --old data/2026-12-28 --new data/2027-01-02
```

## Status

| Part | What | State |
| --- | --- | --- |
| A | Tidy, validated tables with metadata | Built, and run on the download of 28 December 2026 |
| B | Statistics: time from Board approval to implementation and to first disbursement | Not started |
| C | Structured extraction from approved funding proposals, scored against the published values | Step 1 only: the 40 documents are chosen by rule and a download script is ready ([`docs/PART_C_DOCUMENTS.md`](docs/PART_C_DOCUMENTS.md)). Nothing extracted yet |

## What the download of 28 December 2026 showed

All figures are from [`reports/2026-12-28/PART_A_REPORT.md`](reports/2026-12-28/PART_A_REPORT.md) and describe that
download only.

- The API file has 394 projects and the Open Data Library's list has 379. The other 15 are lapsed (10) or
  discontinued (5).
- The published lists do not all count the same projects. The entity list's project counts agree with the API file
  for 192 of 193 entities, and with the Open Data Library's own project list for 181. The country list's project
  counts agree with the 379 listed projects for all 155 countries, and with all 394 for 110.
- Nine funding lines are listed a second time under a later Board meeting. Adding up every row overstates the GCF
  funding of two projects; counting each line identifier once matches the project totals for both.
- 170 of the 1,172 disbursement rows have a zero amount (36 of them have no date) and 2 are negative. Only rows
  above zero are counted as payments.
- For 95 of the 362 projects with an implementation start date, that date is the day of approval (73 of the 143
  projects approved since 2024). A time of zero days from approval to implementation is therefore not always a
  measured value, which matters for Part B.

## Run it

Python 3.10 or newer.

```
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pytest
```

The tests run on a small made-up download in `tests/fixtures/snapshot/`, so they need no GCF data. Each check is
shown to flag exactly the made-up record that carries the planted problem.

To run Part A on real data, download the five files as described in [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md)
into `data_raw/<day of the download>/` and run the command at the top.

## Layout

```
src/gcf_portfolio/
  raw.py         reads the raw files without changing them; size and SHA-256 of each
  tidy.py        nested project records -> one table per kind of thing, and one summary row per project
  odl.py         the four spreadsheet exports -> typed tables
  dictionary.py  the data dictionary; tables are cast to the types it declares
  rules.py       the checks
  reconcile.py   which projects each published list counts
  report.py      completeness and the Markdown report
  store.py       CSV out and back in, with the same types
  changes.py     what changed between two downloads
  part_a.py      everything above in one command
  sample.py      Part C: the 40 projects whose funding proposals are read, chosen by rule
  fetch_proposals.py  Part C: a gentle download of those 40 documents
tests/           the test suite and the made-up download
metadata/        data dictionary, table catalogue, list of checks (written by the code)
reports/         results per download
docs/            where the data comes from and how to download it
```

## Data and attribution

The raw downloads (`data_raw/`) and the tidy tables (`data/`) are not in this repository: they are GCF's data, and
`docs/DATA_SOURCES.md` says how to download them. `reports/` holds small summaries derived from them. The SHA-256
of every raw file is in `reports/<snapshot>/raw_files.csv`, so a result can be tied to the exact download behind it.

The data was first published by the Green Climate Fund, https://www.greenclimate.fund.

## Limits

- One download on one day. The sources change, so the same commands run later give different figures.
- Public data only. A flag cannot be settled from public data alone.
- US dollar equivalents of euro amounts are published at a current exchange rate, so they move between downloads.
- The Open Data Library exports carry fewer columns than its pages display.
