# Part C: reading facts from funding proposals, and scoring the reading

> Independent practice project on the Green Climate Fund's public data. Not GCF's internal data and not an official
> assessment.

Part C asks how reliably facts can be read from approved funding proposals by code and by a language model, and
how one can tell. The answer for a download is in
[`reports/<snapshot>/PART_C_REPORT.md`](../reports/2026-12-28/PART_C_REPORT.md). This note explains the method.

## The task

For each of the 40 documents chosen in step 1 ([`PART_C_DOCUMENTS.md`](PART_C_DOCUMENTS.md)), read 11 facts:
title, accredited entity, countries, sector, theme, size, safeguards category, result areas, GCF funding, direct
beneficiaries and lifetime emission reduction. The proposals use three layouts of the form (2015, 2020 and the
simplified approval process), state some facts as ticked boxes and some as figures such as "USD 40 million" or
"6.25 mn tonne", and are 30 to 170 pages long.

## The reference, and what "agrees" means

The reference is the value GCF publishes for the project (Part A's tidy tables). `src/gcf_portfolio/fields.py`
holds one rule per kind of field: the same choice; the same set of countries or result areas; for a title, at
least 90% alike after dropping case, accents and punctuation, so that "Program" and "Programme" agree; for an entity,
alike in the same way by its full name, or a match by its full name or short name inside what was read; the same currency and an amount within 0.5% for GCF funding; within 5% for beneficiaries and
emissions, which documents often round. Where GCF publishes no value, giving none counts as agreement.

A value that does not agree is not called wrong. The published value can have changed after approval. Every such
pair goes to `part_c_review.csv` for a person to check against the document.

## Development and held-back documents

30 documents are for development: rules and prompts were written while looking at them. 10 are held back: they
were not opened while the method was written, and scores on them show how the method does on documents it has not
seen. The split was fixed by rule in step 1, before any document was read.

## Choosing pages

Reading every page is wasteful and the first pages do not hold everything. Two ways of choosing pages are compared:
the first six pages, and a search that takes the cover page plus, for each field, the two pages that score highest
for that field's search terms, up to twelve pages (`retrieve.py`). The report counts, for the three figure fields,
how often a page that states the published figure is among the pages each way reads.

## Three systems

1. **Rules** (`rules_extract.py`): no model. It knows the cover line, ticked boxes and a few labels. It is the
   baseline: a model that does not beat it adds nothing.
2. **Model, first pages** and 3. **Model, retrieved pages** (`model_extract.py`): the same prompt and settings,
   different pages. For every field the model must give a value, the page and a short quote, or null.

## What keeps the model run honest

- **One check first.** A single tiny request shows whether the address, the deployment and the key work.
- **Three runs** of every document and way, with temperature 0 and a fixed seed, to see how steady the answers
  are. The report gives the share of values that are the same in all three runs.
- **Evidence.** Code looks up every quote on the page the model cites. A value whose quote is not there counts as
  not grounded.
- **A choice fixed in advance.** The better way of choosing pages is picked on the development documents only
  (higher agreement over all runs; a tie goes to the first six pages). The held-back documents are read after
  that choice.
- **Kept answers.** Every answer is saved under `reports/<snapshot>/part_c_answers/`. Scores can be worked out
  again from them without the model (`python -m gcf_portfolio.part_c report`), and an interrupted run continues.
- **A recount by separate code.** `checks/recount_part_c.py` uses only files in this repository and the standard
  library. It traces the comparison table back to the kept answers, judges every pair again and counts every score
  again. The model behind the answers will be retired (the README gives the dates); this check does not need it.
- **No secrets in files.** The key is read from an environment variable set at a hidden prompt for one run. The
  key and the address of the endpoint are never printed, logged or saved.
- **A pinned reader.** The PDF library is pinned to one version, and the hash of every document's text is saved
  in `part_c_texts.csv`, so a later run can tell whether it read the same text.

## Seen after the run, and left as it is

The held-back scores are known, so the scoring rules, the prompt and the choice of pages stay as they were. These
points would be changed in a next version, and tested on new documents:

- Three answers repeated a control character until the length limit. A second request for an unreadable answer would
  recover them.
- The published tables call Nauru "Naoero", and the list of other country names does not have "Nauru". One correct list of
  countries (FP259) therefore counts as different.
- "Food and Agriculture Organization of the UN" (FP116) counts as different from the published name, which writes
  "United Nations" in full.
- Some forms give the number of direct and indirect beneficiaries together. The model sometimes reports that total as
  the direct number.
- The safeguards category often stands deep in the 2015 layout of the form, on a page that was not among those sent.

## What it is not

A score against published values on 40 documents from one download. It is not an evaluation of the Green Climate
Fund, of any project or entity, or of the documents.
