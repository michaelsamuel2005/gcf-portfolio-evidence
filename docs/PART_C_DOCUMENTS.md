# Part C: which funding proposals are read, and how to download them

Part C reads the approved funding proposals of 40 projects and compares what is extracted from them with the
values the Green Climate Fund publishes for the same projects. This page covers the first step only: which 40
documents, and how they are downloaded. Nothing has been extracted yet.

The documents are the Green Climate Fund's, first published by the Green Climate Fund
(https://www.greenclimate.fund). They are not kept in this repository.

## How the 40 projects are chosen

By rule, not by hand (`src/gcf_portfolio/sample.py`):

1. Start from the projects that are in both published lists and are approved, under implementation or completed.
   On 28 December 2026 that is 378 of the 394 projects.
2. Group them by approval period (2015-2018, 2019-2021, 2022-2024, 2025 on) and by approval modality (FP or SAP).
   The proposal template is likely to differ between periods and between the two modalities, so every group
   should be represented.
3. Give each group its share of the 40 places (largest-remainder method, at least one place each).
4. Inside a group, take the projects in the order of a hash of a fixed seed and the project reference. The same
   tables and the same seed give the same projects on any machine.
5. Set 10 of the 40 aside in the same way. Nothing is tuned on those ten: the final scores are reported on them.

```
python -m gcf_portfolio.sample --snapshot 2026-12-28 --check metadata/part_c_documents.csv
```

writes the sample to `reports/2026-12-28/part_c_sample.csv` and confirms that the list of documents covers
exactly those projects.

| Period | FP | SAP |
| --- | --- | --- |
| 2015-2018 | 9 | 1 |
| 2019-2021 | 8 | 2 |
| 2022-2024 | 8 | 2 |
| 2025 on | 8 | 2 |

## Where the documents are

`metadata/part_c_documents.csv` gives, for each of the 40 projects, the page of its approved funding proposal
on the Green Climate Fund's website and the address of the PDF. The addresses were read from each project's
page on 28 December 2026. Every one of the 40 projects had exactly one document of the type "Approved funding
proposal" with one PDF; by the site's own figures the 40 files come to about 107 MB.

## Downloading them

```
python -m gcf_portfolio.fetch_proposals --snapshot 2026-12-28
```

saves each document as `data_raw/2026-12-28/proposals/<reference>.pdf` and writes what happened to
`reports/2026-12-28/part_c_documents_downloaded.csv`, with the size and SHA-256 of every file. The download takes
one document at a time and pauses after each; a document that is already there is not fetched again; only
addresses on www.greenclimate.fund are accepted; a response that is not a PDF is not saved.

## Use of the documents

The site's `robots.txt`, as read on 28 December 2026, allows these pages to be fetched and carries the line
`Content-Signal: ai-train=no, search=yes, ai-input=yes`. Part C will give the documents to a language
model as input and will train nothing on them. Read the current terms on the site before reusing the documents.
