# Where the data comes from, and how to download it

Everything here is public and needs no account. The files are the Green Climate Fund's data, first published by the
Green Climate Fund (https://www.greenclimate.fund). They are not kept in this repository.

## The five files of one download

Save all five on the same day into one folder named after that day, for example `data_raw/2026-12-28/`.

| # | Source | How to save it | File name in the folder |
| --- | --- | --- | --- |
| 1 | `https://api.gcfund.org/v1/projects` | Open the address in a browser and save the page | `gcf_projects_api.json` |
| 2 | `https://data.greenclimate.fund/public/data/projects` | Click "Export as .xlsx" | `ODL-Export-projects-<number>.xlsx` |
| 3 | `https://data.greenclimate.fund/public/data/readiness` | Click "Export as .xlsx" | `ODL-Export-readiness-<number>.xlsx` |
| 4 | `https://data.greenclimate.fund/public/data/entities` | Click "Export as .xlsx" | `ODL-Export-entities-<number>.xlsx` |
| 5 | `https://data.greenclimate.fund/public/data/countries` | Click "Export as .xlsx" | `ODL-Export-countries-<number>.xlsx` |

The export names are the ones the site gives. The number at the end is the time of the export in milliseconds;
the code reads it and records it. Do not open and re-save the spreadsheets: the SHA-256 of each file is recorded
so that a result can be tied to the exact download behind it.

Then:

```
python -m gcf_portfolio.part_a --snapshot 2026-12-28
```

## What each file holds

**1. The API file** is one JSON list with one record per funded activity. A record carries the project's
reference, name, status, dates, totals and five lists: its countries (with the financing attributed to each), its
accredited entity, its funding lines (GCF and co-financing, by instrument), its disbursement rows and its eight
result areas. `metadata/data_dictionary.csv` maps every field to a column.

**2 to 5. The Open Data Library exports** are spreadsheets with one sheet. Every cell is text, including numbers,
`TRUE`/`FALSE` and dates such as `1 May 2015`. The readers in `src/gcf_portfolio/odl.py` give each column a type
and stop with an error if the columns of an export change.

## Things to know about the sources

- **The lists do not cover the same projects.** On 28 December 2026 the API file had 394 projects and the Open
  Data Library's list 379; the 15 projects missing from the list were lapsed (10) or discontinued (5). The report
  of each download shows the comparison.
- **The data changes.** The Open Data Library's FAQ says its data is updated at least daily. Each download
  therefore gets its own dated folder, and `python -m gcf_portfolio.changes` lists what changed between two of them.
- **US dollar equivalents use a current exchange rate.** Euro amounts are converted at one rate with one date, so
  the US dollar equivalents of euro projects move from one download to the next.
- **The exports carry fewer columns than the pages display.** For example, the Readiness page holds several dates
  for each grant, and the export gives one.

## Terms of use

The Green Climate Fund's website terms, as read on 28 December 2026, allow its materials to be copied for research
and other non-commercial use, ask that reproductions say "First published by the Green Climate Fund" with a link to
https://www.greenclimate.fund, and do not allow use of its logo or any suggestion of endorsement. Read the current
terms on the site before reusing the data. This repository keeps the raw files and the tidy tables out of version
control and publishes only code, made-up test data and small derived summaries.
