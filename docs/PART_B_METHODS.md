# Part B: how the waiting times are analysed, and why

> Independent practice project on the Green Climate Fund's public data. Not GCF's internal data and not an official
> assessment.

Part B asks whether projects in more than one country wait longer from Board approval to their first payment than
projects in one country. This note explains the choices behind
[`reports/<snapshot>/PART_B_REPORT.md`](../reports/2026-12-28/PART_B_REPORT.md) in plain words.

## The problem with a plain average

On the day of a download some projects have not been paid yet. Their wait is not over: all that is known is that
it is at least as long as the time since approval. Two shortcuts both give a wait that is too short:

- leaving those projects out keeps only the ones that were paid quickly enough to be paid already;
- treating the time so far as the final wait cuts every unfinished wait short.

Recently approved projects make this worse, because only the fast ones among them can have been paid. The methods
below use every project for exactly as long as it was observed. Statisticians call an unfinished wait "censored"
and these methods "survival analysis".

## What is measured

| | Rule | Why |
| --- | --- | --- |
| Projects | Status Approved, Under Implementation or Completed | Lapsed and discontinued projects will not be paid. A check brings them back in |
| Start | Day of Board approval | The same event for every project |
| End | First disbursement row with an amount above zero | Zero and negative rows are not payments (Part A counts them) |
| Cut-off | Latest effective date among all disbursement rows, never later than the download | The last day the file is known to cover |
| Groups | One country, more than one country | From the list of countries of each project |

## The statistics, one at a time

- **Kaplan-Meier estimate.** Day by day, the share of projects still waiting, where each project counts only while
  it is observed. From it come the median wait and the share paid within one, two and three years.
- **Log-rank test.** Asks whether two such curves could be the same curve. It is the one main test of Part B.
- **Gehan-Breslow test.** The Wilcoxon (Mann-Whitney) rank test extended to unfinished waits. It gives more weight
  to the early days, so it is more sensitive to an early gap.
- **Average wait within three years** (restricted mean). The area under the curve up to day 1,095. It needs no
  model, so it stays valid when the gap between the groups changes over time.
- **Cox regression.** Compares the daily rate of first payment between groups while holding other characteristics
  constant. The result is a hazard ratio: 0.50 means half the daily rate. Projects are compared within their
  approval period, so nothing is assumed about how the periods differ.
- **Check of the Cox model.** A Cox model with one ratio assumes the ratio is the same on every day. The check
  (scaled Schoenfeld residuals against time) tests that. For the number of countries it fails, so the model is run
  again with two ratios: one for days 1 to 365 and one from day 366.
- **Mann-Whitney test, Spearman correlation, least squares on log days.** Familiar statistics on finished waits
  only, used as checks. They are limited to projects approved at least three years before the cut-off, where
  nearly every wait is finished.

## Choices that could have been made differently

Section 5 of the report runs the adjusted model again with each of these changed: the cut-off day, lapsed and
discontinued projects included, public-sector projects only, without simplified-approval projects, with the kind
of financing held constant, with each approval year compared within itself, and with another rule for tied days.
It also moves the cut between "early" and "late" from day 365 to days 182, 547 and 730.

## How the results were checked

1. `tests/test_survival.py` checks every statistic against the published results of a textbook data set (the
   leukaemia remission times of Freireich and others): the Kaplan-Meier steps, the log-rank statistic of 16.79 and
   the Cox coefficient of 1.572.
2. `tests/test_timing.py` runs the whole analysis on a made-up portfolio with a planted pattern and checks that
   the planted pattern is found, and that nothing is found where nothing was planted.
3. `checks/recount_part_b.py` starts again from the raw file and recomputes the main figures with separate code
   that uses only the Python standard library: its own Kaplan-Meier, log-rank, Cox, Mann-Whitney, Spearman and
   least-squares code. Its result for a download is saved as `reports/<snapshot>/part_b_recount.txt`.
4. `checks/crosscheck_part_b_lifelines.py` fits the same curves and models with a second library, lifelines. Its
   result is saved as `reports/<snapshot>/part_b_crosscheck.txt`.
5. `python -m gcf_portfolio.part_b --snapshot <snapshot> --check` works everything out again on any machine and
   compares it with the saved tables.

## What the result is not

An association in public data from one download. It is not an estimate of what having more than one country does
to a project, and it is not an evaluation of the Green Climate Fund or of any project or entity.
