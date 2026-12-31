"""Part C in one command: reading facts from the 40 funding proposals and scoring them against the published values.

    python -m gcf_portfolio.part_c rules  --snapshot 2026-12-28      # no model: page texts, baseline, scores, report
    python -m gcf_portfolio.part_c model  --snapshot 2026-12-28 --endpoint <address> --deployment <name>
    python -m gcf_portfolio.part_c report --snapshot 2026-12-28      # scores and report again from the kept answers

``model`` needs the key of the deployment in the environment variable GCF_MODEL_KEY. It first sends one tiny
request to check the address, the deployment and the key. Then it asks the model about every development document
three times for each way of choosing pages, picks the way that agrees more often with the published values on the
development documents (a tie goes to the simpler way), and only then reads the held-back documents. Every answer
is kept under ``reports/<snapshot>/part_c_answers/``; a run that stops can be started again and continues.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import fields, llm, model_extract, proposal_text, retrieve, rules_extract, score, store
from .report import ATTRIBUTION, LABEL

RUNS = 3
DEV, HELD = "development", "held back"
NUMBER = re.compile(r"(\d{1,3}(?: \d{3})+|\d[\d,]*\.?\d*)\s*(billion|bn|million|mn|mio|m\b)?", re.IGNORECASE)
QUOTE_CHECKS = ["exact", "shortened", "not found", "no quote"]
FIGURE_FIELDS = ("gcf_funding", "direct_beneficiaries", "lifetime_co2_t")


class Inputs:
    """Everything Part C reads for one snapshot."""

    def __init__(self, snapshot: str, data_root: Path, raw_root: Path, metadata: Path):
        self.snapshot = snapshot
        data_dir = Path(data_root) / snapshot
        if not (data_dir / "project_summary.csv").is_file():
            raise FileNotFoundError(f"{data_dir} has no tidy tables. Run Part A for this snapshot first.")
        self.tables = store.read_tables(data_dir)
        documents = pd.read_csv(Path(metadata) / "part_c_documents.csv")
        self.sets = dict(zip(documents["ref"], documents["set"]))
        self.refs = sorted(self.sets)
        self.lookup = fields.country_lookup(self.tables)
        self.published = {ref: fields.published(self.tables, ref) for ref in self.refs}
        self.texts = {ref: proposal_text.load(ref, Path(raw_root) / snapshot / "proposals", data_dir / "proposal_text")
                      for ref in self.refs}

    def of_set(self, name: str) -> list:
        return [ref for ref in self.refs if self.sets[ref] == name]


# ------------------------------------------------------------------------------------------- page choice

def _figures(text: str) -> list:
    out = []
    for match in NUMBER.finditer(text):
        value = fields.number(f"{match.group(1).replace(' ', '')} {match.group(2) or ''}")
        if value:
            out.append(value)
    return out


def _targets(name: str, expected) -> list:
    if expected is None:
        return []
    if name == "gcf_funding":
        return list(expected["by_currency"].values()) or ([expected["usd_equivalent"]] if expected["usd_equivalent"] else [])
    return [expected]


def page_choice(inputs: Inputs) -> pd.DataFrame:
    """For the three figure fields: is a page that states the published figure among the pages each way reads?"""
    rows = []
    for ref in inputs.refs:
        pages = inputs.texts[ref]
        numbers = [_figures(text) for text in pages]
        chosen = {way: set(retrieve.select(pages, way)) for way in retrieve.WAYS}
        for name in FIGURE_FIELDS:
            targets = _targets(name, inputs.published[ref][name])
            if not targets:
                continue
            tolerance = fields.MONEY_TOLERANCE if name == "gcf_funding" else fields.COUNT_TOLERANCE
            stating = {i for i, found in enumerate(numbers)
                       if any(abs(value - target) <= tolerance * target for value in found for target in targets)}
            row = {"ref": ref, "set": inputs.sets[ref], "field": name, "pages_stating_the_figure": len(stating)}
            for way in retrieve.WAYS:
                row[f"read_by_{way}"] = bool(stating & chosen[way])
            rows.append(row)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------- the systems

def rules_system(inputs: Inputs) -> dict:
    return {ref: rules_extract.extract(inputs.texts[ref], inputs.lookup) for ref in inputs.refs}


def kept_answers(inputs: Inputs, folder: Path) -> dict:
    """(way, run) -> ref -> field -> answer, for every answer of the model that is kept on disk."""
    out = {}
    for way in retrieve.WAYS:
        for run in range(1, RUNS + 1):
            found = {}
            for ref in inputs.refs:
                path = model_extract.saved_path(folder, way, run, ref)
                if path.is_file():
                    found[ref] = model_extract.read_record(json.loads(path.read_text(encoding="utf-8")),
                                                           inputs.texts[ref])
            if found:
                out[(way, run)] = found
    return out


def all_pairs(inputs: Inputs, answers: dict) -> pd.DataFrame:
    frames = [score.compare("rules", rules_system(inputs), inputs.published, inputs.sets, inputs.lookup)]
    for (way, run), extracted in sorted(answers.items()):
        frames.append(score.compare(f"model, {way} pages", extracted, inputs.published, inputs.sets, inputs.lookup,
                                    run))
    rows = [row for frame in frames for row in frame.to_dict("records")]      # one table, built in one go
    return pd.DataFrame(rows, columns=frames[0].columns)


def choose_way(pairs: pd.DataFrame):
    """The way of choosing pages with the higher agreement on development documents; a tie goes to 'first'."""
    model = pairs[pairs["system"].str.startswith("model") & (pairs["set"] == DEV)]
    if model.empty:
        return None
    table = score.summarise(model, ["system"]).set_index("system")["agreement"]
    first, retrieved = (table.get(f"model, {way} pages", float("nan")) for way in retrieve.WAYS)
    return "retrieved" if retrieved > first else "first"


def consistency(pairs: pd.DataFrame) -> pd.DataFrame:
    """For each model system and set: the share of document-field pairs with the same value in every run."""
    model = pairs[pairs["system"].str.startswith("model")]
    rows = []
    for (system, name), part in model.groupby(["system", "set"], sort=True):
        per_pair = part.groupby(["ref", "field"])["extracted"].agg(["nunique", "size"])
        complete = per_pair[per_pair["size"] == RUNS]
        valued = part[part["extracted"] != ""]
        rows.append({"system": system, "set": name, "pairs_with_all_runs": len(complete),
                     "same_in_every_run": int((complete["nunique"] == 1).sum()),
                     "share_same": float((complete["nunique"] == 1).mean()) if len(complete) else float("nan"),
                     "values_given": len(valued), "values_grounded": int((valued["grounded"] == True).sum()),  # noqa: E712
                     "share_grounded": float((valued["grounded"] == True).mean()) if len(valued) else float("nan")})  # noqa: E712
    return pd.DataFrame(rows)


def by_run(pairs: pd.DataFrame) -> pd.DataFrame:
    """Pairs that agree in each run of each system and set."""
    table = score.summarise(pairs, ["system", "set", "run"])
    table["agree"] = table["agrees"] + table["both none"]
    return table[["system", "set", "run", "agree", "pairs", "agreement"]]


def differences(pairs: pd.DataFrame, primary: str, draws: int = 10000, seed: int = 20261230) -> pd.DataFrame:
    """The chosen model system minus every other system: agreement averaged over runs, with a 95% interval from
    resampling whole documents, because the 11 facts of one document are not independent of each other."""
    good = pairs.assign(good=pairs["outcome"].isin(["agrees", "both none"]))
    share = good.groupby(["set", "ref", "system"])["good"].mean().unstack("system")
    rows = []
    for name in (DEV, HELD):
        part = share.loc[name]
        for other in [c for c in share.columns if c != primary]:
            gap = (part[primary] - part[other]).to_numpy(dtype=float)
            picks = np.random.default_rng(seed).integers(0, len(gap), size=(draws, len(gap)))
            low, high = np.percentile(gap[picks].mean(axis=1), [2.5, 97.5])
            rows.append({"system": primary, "compared_with": other, "set": name, "documents": len(gap),
                         "difference": float(gap.mean()), "low": float(low), "high": float(high)})
    return pd.DataFrame(rows)


def quote_checks(inputs: Inputs, answers: dict) -> pd.DataFrame:
    """How many values of each model system came with a quote that is exact, shortened, not found or absent."""
    rows = [{"system": f"model, {way} pages", "set": inputs.sets[ref], "check": item["quote_check"]}
            for (way, _), found in answers.items() for ref, answer in found.items() for name, item in answer.items()
            if item["quote_check"] and fields.show(name, fields.normalise(name, item["value"], inputs.lookup)) != ""]
    if not rows:
        return pd.DataFrame(columns=["system", "set"] + QUOTE_CHECKS)
    table = pd.DataFrame(rows).groupby(["system", "set"])["check"].value_counts().unstack(fill_value=0)
    return table.reindex(columns=QUOTE_CHECKS, fill_value=0).reset_index()


def review_list(pairs: pd.DataFrame, system: str) -> pd.DataFrame:
    """The pairs of one system (first run) that do not agree with the published value, for a person to check."""
    rows = pairs[(pairs["system"] == system) & (pairs["run"] <= 1) & ~pairs["outcome"].isin(["agrees", "both none"])]
    out = rows[["ref", "set", "field", "outcome", "extracted", "published", "page"]].copy()
    out["what_the_document_says"] = ""
    out["checked_by"] = ""
    return out.reset_index(drop=True)


# ------------------------------------------------------------------------------------------- writing

def _share(value) -> str:
    return "n/a" if pd.isna(value) else f"{100 * float(value):.0f}%"


def _md(header: list, rows: list) -> list:
    return ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"] + \
           ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows] + [""]


def _score_rows(pairs: pd.DataFrame, system: str, name: str) -> dict:
    part = pairs[(pairs["system"] == system) & (pairs["set"] == name)]
    table = score.summarise(part, ["field"]).set_index("field")
    return {field: (int(table.loc[field, "agrees"] + table.loc[field, "both none"]), int(table.loc[field, "pairs"]))
            for field in fields.NAMES if field in table.index}


def render(inputs: Inputs, pairs: pd.DataFrame, choice: pd.DataFrame, texts: pd.DataFrame, steady: pd.DataFrame,
           chosen, facts: dict, runs=None, gaps=None, quotes=None, unreadable=()) -> str:
    n_dev, n_held = len(inputs.of_set(DEV)), len(inputs.of_set(HELD))
    systems = [s for s in ["rules"] + [f"model, {way} pages" for way in retrieve.WAYS] if s in set(pairs["system"])]
    has_model = len(systems) > 1
    lines = [f"# Part C: reading facts from {len(inputs.refs)} funding proposals, download of {inputs.snapshot}", "",
             f"> {LABEL} {ATTRIBUTION}", "",
             "This page is written by `python -m gcf_portfolio.part_c`. Every number comes from the tables next to "
             "it (`part_c_*.csv`).", "",
             "## What was done", "",
             f"- **Documents.** The approved funding proposals of {len(inputs.refs)} projects, chosen by rule in step "
             f"1: {n_dev} development documents, on which the method was worked out, and {n_held} held-back "
             f"documents, which were not opened while the method was written. Together they have "
             f"{int(texts['pages'].sum()):,} pages; {int(texts['pages_without_text'].sum())} pages have almost no "
             f"text.",
             f"- **Fields.** {len(fields.NAMES)} facts per document: " + ", ".join(fields.NAMES).replace("_", " ")
             + ".",
             "- **Reference.** The value GCF publishes for the project in the download. A value read from the "
             "document either agrees with it or does not. \"Does not agree\" is not \"wrong\": the published value "
             "may have changed since the proposal was approved, so those cases are listed for a person to check.",
             "- **Agreement.** Choices must be the same choice; lists of countries and result areas the same set; "
             "titles at least 90% alike, ignoring case, accents and punctuation; entities alike in the same way by "
             "full name, or the same by short name; GCF funding the same currency and within 0.5%; beneficiaries and "
             "emissions within 5%. Where GCF publishes no value, giving none counts as agreement.",
             "- **Systems.** A rule-based extraction with no model (the baseline)"
             + (", and a language model that must give a page and a quote for every value, once reading the first "
                "six pages and once reading pages found by search." if has_model else
                ". The language-model runs have not been made yet: this report holds the baseline only."), ""]

    lines += ["## Which pages hold the figures", "",
              "For the three figure fields, a page \"states the figure\" if it contains a number that agrees with "
              "the published one. The table counts the documents in which at least one such page is among the pages "
              "each way of choosing reads.", ""]
    rows = []
    for name in FIGURE_FIELDS:
        part = choice[(choice["field"] == name) & (choice["pages_stating_the_figure"] > 0)]
        missing = int(((choice["field"] == name) & (choice["pages_stating_the_figure"] == 0)).sum())
        rows.append([name.replace("_", " "), len(part), int(part["read_by_first"].sum()),
                     int(part["read_by_retrieved"].sum()), missing])
    lines += _md(["Field", "Documents with a page that states the figure", "Read by: first six pages",
                  "Read by: pages found by search", "Documents with no such page"], rows)

    for name, label, count in ((DEV, "Development documents", n_dev), (HELD, "Held-back documents", n_held)):
        lines += [f"## Agreement with the published values: {label.lower()} ({count})", ""]
        per_system = {system: _score_rows(pairs[pairs["run"] <= 1], system, name) for system in systems}
        rows = []
        for field in fields.NAMES:
            rows.append([field.replace("_", " ")] + [f"{per_system[s][field][0]} of {per_system[s][field][1]}"
                                                     if field in per_system[s] else "" for s in systems])
        totals = []
        for system in systems:
            agree = sum(v[0] for v in per_system[system].values())
            total = sum(v[1] for v in per_system[system].values())
            totals.append(f"**{agree} of {total} ({_share(agree / total if total else float('nan'))})**")
        rows.append(["**All fields**"] + totals)
        lines += _md(["Field"] + [s.capitalize() + (" (first run)" if s != "rules" else "") for s in systems], rows)

    if has_model:
        lines += ["## Choosing between the two ways of reading pages", "",
                  f"The way was chosen on the development documents only, by a rule fixed before any run: the higher "
                  f"agreement over all runs wins and a tie goes to the first six pages. Chosen: **{chosen} pages**. "
                  f"The held-back table above is the test of that choice.", "",
                  "## All three runs, not only the first", ""]
        lines += _md(["System", "Documents", "Agreeing pairs in each run", "Average"],
                     [[system.capitalize(), name, ", ".join(str(v) for v in part["agree"])
                       + f" of {int(part['pairs'].iloc[0])}", _share(part["agreement"].mean())]
                      for (system, name), part in runs.groupby(["system", "set"], sort=True)])
        lines += ["Difference in agreement, averaged over runs, in percentage points. The interval comes from "
                  "resampling whole documents (10,000 times). An interval that includes zero does not settle which "
                  "system is better on that set.", ""]
        lines += _md(["Chosen system compared with", "Documents", "Difference", "95% interval"],
                     [[r["compared_with"].capitalize(), f"{r['set']} ({r['documents']})",
                       f"{100 * r['difference']:+.1f}", f"{100 * r['low']:+.1f} to {100 * r['high']:+.1f}"]
                      for r in gaps.to_dict("records")])
        lines += [f"**Unreadable answers.** {len(unreadable)} of {facts.get('answers', 0)} answers could not be read "
                  "as JSON" + (" (" + "; ".join(unreadable) + "). All their facts count as not given." if unreadable
                               else "."), "",
                  "## Is the model steady, and does it show its evidence?", ""]
        lines += _md(["System", "Documents", "Pairs with three runs", "Same value in every run",
                      "Values given", "Quote found on the cited page"],
                     [[r["system"].capitalize(), r["set"], r["pairs_with_all_runs"],
                       f"{r['same_in_every_run']} ({_share(r['share_same'])})", r["values_given"],
                       f"{r['values_grounded']} ({_share(r['share_grounded'])})"] for r in steady.to_dict("records")])
        lines += ["The last column is the strict test: the quote must be on the page word for word. The next table "
                  "says what happened to the others. \"Shortened\" means that the model left words out with an "
                  "ellipsis and every remaining piece is on the cited page.", ""]
        lines += _md(["System", "Documents", "Exact", "Shortened, all pieces on the page", "Not found", "No quote"],
                     [[r["system"].capitalize(), r["set"]] + [r[c] for c in QUOTE_CHECKS]
                      for r in quotes.to_dict("records")])
        lines += [f"Model as named by the service: {facts.get('model', 'n/a')}. Prompt version "
                  f"{model_extract.PROMPT_VERSION}. Settings asked for: temperature 0, a fixed seed, JSON output"
                  + (f"; refused by the service and not used: {facts['refused']}." if facts.get("refused") else ".")
                  + f" {facts.get('answers', 0)} answers are kept in `part_c_answers/`.", ""]

    lines += ["## What needs a person", "",
              f"`part_c_review.csv` lists every pair of the {'chosen model system' if has_model else 'baseline'} "
              f"that does not agree with the published value, with empty columns for what the document says and who "
              f"checked. Until that check is done, no disagreement is settled either way.", "",
              "## Limits", "",
              "- One download and 40 documents, chosen by rule but few. The held-back set has ten.",
              "- The published value is the reference, not the truth about the document.",
              "- The tables by run, the intervals and the breakdown of quotes were added after the model run. The "
              "rules for what agrees, the prompt and the choice of pages were not changed after it.",
              "- The rule-based baseline was written from the development documents and knows three layouts of the "
              "proposal form.",
              "- It is not an evaluation of the Green Climate Fund or of any project or entity.", "",
              "## Reproduce", "", "```",
              f"python -m gcf_portfolio.fetch_proposals --snapshot {inputs.snapshot}",
              f"python -m gcf_portfolio.part_c rules --snapshot {inputs.snapshot}",
              f"python -m gcf_portfolio.part_c report --snapshot {inputs.snapshot}   # again from the kept answers",
              "```", ""]
    return "\n".join(lines)


def write(inputs: Inputs, reports_root: Path, facts: dict = None) -> dict:
    """Score everything that exists (the baseline, and the model answers that are kept) and write tables and report."""
    out = Path(reports_root) / inputs.snapshot
    out.mkdir(parents=True, exist_ok=True)
    answers = kept_answers(inputs, out / "part_c_answers")
    pairs = all_pairs(inputs, answers)
    chosen = choose_way(pairs)
    primary = f"model, {chosen} pages" if chosen else "rules"
    choice, texts, steady = page_choice(inputs), proposal_text.describe(inputs.texts), consistency(pairs)
    facts = dict(facts or {})
    records = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((out / "part_c_answers").rglob("*.json"))]
    if records:
        facts.setdefault("model", "; ".join(sorted({r.get("model", "") for r in records})))
        facts.setdefault("refused", ", ".join(sorted({s for r in records for s in r.get("settings_refused", [])})))
        facts["answers"] = len(records)
        facts["tokens_in"] = sum(int(r.get("usage", {}).get("prompt_tokens", 0) or 0) for r in records)
        facts["tokens_out"] = sum(int(r.get("usage", {}).get("completion_tokens", 0) or 0) for r in records)
    scores = score.summarise(pairs, ["system", "run", "set", "field"])
    runs = by_run(pairs)
    gaps = differences(pairs, primary) if chosen else None
    quotes = quote_checks(inputs, answers) if chosen else None
    unreadable = [f"{r['ref']}, {r['way']} pages, run {r['run']}" for r in records
                  if not model_extract.readable(r.get("text", ""))]
    tables = {"part_c_pairs.csv": pairs, "part_c_scores.csv": scores, "part_c_page_choice.csv": choice,
              "part_c_texts.csv": texts, "part_c_consistency.csv": steady,
              "part_c_review.csv": review_list(pairs, primary),
              "part_c_facts.csv": pd.DataFrame([{"fact": k, "value": v} for k, v in
                                                {"primary_system": primary, "chosen_way": chosen or "",
                                                 "prompt_version": model_extract.PROMPT_VERSION, **facts}.items()])}
    if chosen:
        tables.update({"part_c_runs.csv": runs, "part_c_differences.csv": gaps, "part_c_quotes.csv": quotes})
    for name, frame in tables.items():
        frame.to_csv(out / name, index=False, lineterminator="\n", float_format="%.6g")
    (out / "PART_C_REPORT.md").write_text(render(inputs, pairs, choice, texts, steady, chosen, facts, runs, gaps,
                                                 quotes, unreadable),
                                          encoding="utf-8")
    return {"pairs": pairs, "chosen": chosen, "primary": primary, "folder": out, "answers": len(records)}


# ------------------------------------------------------------------------------------------- the model run

def run_model(inputs: Inputs, client, reports_root: Path, say=print) -> dict:
    folder = Path(reports_root) / inputs.snapshot / "part_c_answers"
    say(f"  one-request check: model answered as {model_extract.smoke(client)}")

    def read(refs: list, label: str) -> None:
        for way in retrieve.WAYS:
            for run in range(1, RUNS + 1):
                for ref in refs:
                    model_extract.run_document(client, ref, inputs.texts[ref], way, run, folder)
                say(f"  {label}: {way} pages, run {run} of {RUNS} done ({client.calls} requests so far, "
                    f"{client.retries} repeated after a busy signal)")

    read(inputs.of_set(DEV), "development documents")
    chosen = choose_way(all_pairs(inputs, kept_answers(inputs, folder)))
    say(f"  way of choosing pages picked on the development documents: {chosen}")
    read(inputs.of_set(HELD), "held-back documents")
    return write(inputs, reports_root)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gcf_portfolio.part_c",
                                     description="Read facts from the funding proposals and score them.")
    parser.add_argument("step", choices=["rules", "model", "report"])
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--data", default="data")
    parser.add_argument("--raw", default="data_raw")
    parser.add_argument("--reports", default="reports")
    parser.add_argument("--metadata", default="metadata")
    parser.add_argument("--endpoint", default=None, help="address of the model endpoint (model step only)")
    parser.add_argument("--deployment", default=None, help="name of the model deployment (model step only)")
    args = parser.parse_args(argv)
    try:
        inputs = Inputs(args.snapshot, Path(args.data), Path(args.raw), Path(args.metadata))
        if args.step == "model":
            if not args.endpoint or not args.deployment:
                print("Part C stopped: the model step needs --endpoint and --deployment", file=sys.stderr)
                return 2
            client = llm.ChatClient(args.endpoint, args.deployment, os.environ.get(llm.KEY_VARIABLE, ""))
            result = run_model(inputs, client, Path(args.reports))
        else:
            result = write(inputs, Path(args.reports))
    except FileNotFoundError as problem:
        print(f"Part C stopped: {problem}", file=sys.stderr)
        return 2
    except llm.ModelError as problem:
        print(f"Part C stopped: {problem}\nAnswers already received are kept; run the same command again to "
              f"continue.", file=sys.stderr)
        return 1
    pairs = result["pairs"]
    first = pairs[pairs["run"] <= 1]
    print(f"Part C, snapshot {args.snapshot}: {len(inputs.refs)} documents, {len(fields.NAMES)} fields")
    for (system, name), part in first.groupby(["system", "set"], sort=True):
        agree = int(part["outcome"].isin(["agrees", "both none"]).sum())
        print(f"  {system}, {name}: {agree} of {len(part)} pairs agree with the published values "
              f"({100 * agree / len(part):.0f}%)")
    print(f"  report: {result['folder'] / 'PART_C_REPORT.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
