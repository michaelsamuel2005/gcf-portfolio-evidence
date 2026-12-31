# gcf-portfolio-evidence

> Independent practice project on the Green Climate Fund's public data. Not GCF's internal data and not an official
> assessment. The data was first published by the [Green Climate Fund](https://www.greenclimate.fund). This project
> is not endorsed by the Green Climate Fund.

The Green Climate Fund publishes its portfolio in two places: an API file of funded activities, and four lists in
its Open Data Library (funded activities, Readiness grants, accredited entities and countries). This project turns
one day's download of those five files into tables that can be analysed, records how far the tables can be
trusted, and then uses them to study how long projects wait from Board approval to their first payment.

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

A third command analyses the time from Board approval to first payment and writes a report, the tables behind it
and three figures into `reports/<snapshot>/`:

```
python -m gcf_portfolio.part_b --snapshot 2026-12-28
```

Part C reads 11 facts from each of 40 approved funding proposals and scores them against the published values:

```
python -m gcf_portfolio.part_c rules --snapshot 2026-12-28
```

## Status

| Part | What | State |
| --- | --- | --- |
| A | Tidy, validated tables with metadata | Built, and run on the download of 28 December 2026 |
| B | Statistics: time from Board approval to first payment, for projects in one country and in more than one | Built, and run on the download of 28 December 2026 ([report](reports/2026-12-28/PART_B_REPORT.md), [method](docs/PART_B_METHODS.md)) |
| C | Structured extraction from approved funding proposals, scored against the published values | Built, and run on 40 documents: a rule-based baseline and a language model, scored against the published values, three runs each ([report](reports/2026-12-28/PART_C_REPORT.md), [method](docs/PART_C_METHOD.md), [documents](docs/PART_C_DOCUMENTS.md)). The check of the disagreements by a person is still to be done |

## What the download of 28 December 2026 showed

All figures are from [`reports/2026-12-28/PART_A_REPORT.md`](reports/2026-12-28/PART_A_REPORT.md) and describe that
download only.

- The API file has 394 projects and the Open Data Library's list has 379. The other 15 are lapsed (10) or
  discontinued (5). 379 is also the total in GCF's own
  [report to the 2026 UN climate conference](https://unfccc.int/sites/default/files/resource/cp2026_09a01_adv.pdf),
  after Board meeting B.46.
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

## What Part B found in the same download

All figures are from [`reports/2026-12-28/PART_B_REPORT.md`](reports/2026-12-28/PART_B_REPORT.md). They are
associations in public data from one download, not effects of having more than one country.

- Of the 378 projects that are approved, under implementation or completed, 320 had a first payment by
  17 December 2026 and 58 were still waiting. The projects still waiting are counted for as long as they had
  waited (Kaplan-Meier), not left out.
- Projects in more than one country waited longer: an estimated median of 588 days (95% interval 504 to 662)
  against 386 days (343 to 419) for projects in one country; log-rank test p = 0.014.
- The gap is a first-year gap. Within 365 days of approval 23% against 47% had a first payment; within 1,095 days
  it was 89% of both groups.
- Between projects alike in sector, size, access, safeguards risk, theme and approval period, projects in more
  than one country were paid at 0.47 times the daily rate in days 1 to 365 (0.28 to 0.79) and at 1.21 times the
  rate from day 366 (0.84 to 1.74). One ratio for the whole wait, 0.85 (0.63 to 1.16), hides this, and the check
  of that model says so (p = 0.026).
- More countries did not mean a longer wait: among the 73 paid projects with more than one country the rank
  correlation between number of countries and days is -0.22 (p = 0.065).
- The main figures were recounted from the raw file by separate code that uses only the Python standard library
  (`checks/recount_part_b.py`): 204 of 204 values agree. A second library (lifelines) agrees on 14 of 14
  comparisons.

![Share of projects with a first payment by days since approval](reports/2026-12-28/figures/part_b_first_payment_curves.png)

## What Part C found on 40 funding proposals

All figures are from [`reports/2026-12-28/PART_C_REPORT.md`](reports/2026-12-28/PART_C_REPORT.md). Agreement is with
the value GCF publishes, which can have changed since a proposal was approved.

- On the ten held-back documents the chosen system (gpt-4.1-mini reading pages found by search) agrees with the
  published value for 83% of 110 facts on average over three runs. The rule-based baseline agrees for 66% and the
  same model reading the first six pages for 74%.
- On the 30 development documents the figures are 85%, 78% and 83%. There the two ways of choosing pages are too
  close to tell apart (difference 1.5 points, 95% interval -3.3 to 5.8).
- The model gave the same value in all three runs for 99% of held-back facts and 91% of development facts. Most of
  the development gap comes from 3 of the 240 answers, which ran on to the length limit and could not be read.
- Evidence is the weak point: 69% of the values given for held-back documents came with a quote that is on the
  cited page word for word. Most of the others left words out with an ellipsis or could not be found.

### Checking these scores without the model

The scores do not depend on the model still being available. The repository keeps all 240 answers as the model gave
them (`reports/2026-12-28/part_c_answers/`) and, for every fact, what was read, what GCF published on that day and
whether the two agree (`reports/2026-12-28/part_c_pairs.csv`). One command traces that table back to the answers,
judges every pair again with separate code and counts every score again. It needs only Python, no key and no download:

```
python checks/recount_part_c.py reports/2026-12-28
```

The run of 30 December 2026 used gpt-4.1-mini, version 2025-04-14, deployed in Microsoft Foundry. Microsoft lists that
version for [retirement on 14 April 2027](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirement-schedule);
OpenAI's own API [ends it on 14 January 2027](https://developers.openai.com/api/docs/deprecations) (both pages checked
on 31 December 2026). A new run after that needs another model and will give other answers. The prompt, the settings
and the choice of pages are in `model_extract.py` and `retrieve.py`, so another model can be scored in the same way.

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
into `data_raw/<day of the download>/` and run the command at the top. Part B then runs on the tables Part A wrote.
`python -m gcf_portfolio.part_b --snapshot <day> --check` writes nothing: it works the statistics out again and
compares them with the saved tables.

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
  proposal_text.py, fields.py   Part C: page texts of the proposals; the fields and when a value agrees
  retrieve.py, rules_extract.py, score.py   Part C: page choice, rule-based baseline, scoring
  llm.py, model_extract.py, part_c.py   Part C: model client, extraction with evidence, the one-command run
  survival.py    Part B: Kaplan-Meier, restricted mean, log-rank and Cox regression for unfinished waits
  timing.py      Part B: waiting times per project and the whole analysis
  timing_report.py, figures.py, part_b.py   Part B: report, figures and the one-command run
checks/          independent recounts of Part B (from the raw file) and Part C (from the kept answers), and a
                 cross-check of Part B with a second library
tests/           the test suite, the made-up download and a made-up portfolio with a planted pattern
metadata/        data dictionary, table catalogue, list of checks (written by the code)
reports/         results per download
docs/            where the data comes from and how to download it
```

## Data and attribution

The raw downloads (`data_raw/`) and the tidy tables (`data/`) are not in this repository: they are GCF's data, and
`docs/DATA_SOURCES.md` says how to download them. `reports/` holds small summaries derived from them. The funding proposals and their page texts stay out of the
repository as well; the model answers that are kept contain short quotes from them. The SHA-256
of every raw file is in `reports/<snapshot>/raw_files.csv`, so a result can be tied to the exact download behind it.

The data was first published by the Green Climate Fund, https://www.greenclimate.fund.

## Limits

- One download on one day. The sources change, so the same commands run later give different figures.
- Public data only. A flag cannot be settled from public data alone.
- US dollar equivalents of euro amounts are published at a current exchange rate, so they move between downloads.
- The Open Data Library exports carry fewer columns than its pages display.
- Part B describes associations. The two groups of projects differ in ways the public data does not record, and a
  first payment is only one milestone.
