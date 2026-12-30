"""Part C: fields and their comparison, page choice, the rule-based baseline, the model client, and the whole
run on made-up proposals with a stand-in for the model."""
from __future__ import annotations

import json
import math

import pandas as pd
import pytest

import made_up_proposals as made
from gcf_portfolio import fields, llm, model_extract, part_c, proposal_text, retrieve, rules_extract, score, store

SNAPSHOT = "2026-12-28"


# ------------------------------------------------------------------------------------------------ fields

@pytest.mark.parametrize("text, amount, code", [
    ("USD 40 million", 40_000_000, "USD"), ("24,994,797.30 USD", 24_994_797.30, "USD"),
    ("EUR 15 million", 15_000_000, "EUR"), ("6.254541 mn tonne CO2e", 6_254_541, None), ("1.3mn", 1_300_000, None),
    ("Direct: 5.71 million", 5_710_000, None), ("105,000", 105_000, None), ("US$ 2.5 billion", 2_500_000_000, "USD")])
def test_numbers_and_currencies_are_read_from_the_ways_documents_write_them(text, amount, code):
    assert fields.number(text) == pytest.approx(amount) and fields.currency(text) == code


def test_choices_are_recognised_whatever_the_wording():
    risks = tuple(fields.RISKS)
    assert [fields.choice(v, risks) for v in ("Category B", "ESS category I-2", "Intermediation 3", "c", "none")] \
        == ["B", "I-2", "I-3", "C", None]
    assert fields.choice("Medium (Upto USD 250 million)", ("Micro", "Small", "Medium", "Large")) == "Medium"
    assert fields.choice("Public sector", ("Public", "Private")) == "Public"
    assert fields.choice("Mitigation and adaptation", ("Adaptation", "Mitigation", "Cross-cutting")) == "Cross-cutting"
    assert fields.choice("small or large", ("Micro", "Small", "Medium", "Large")) is None      # two choices: no choice
    assert fields.area("Health and well-being, and food and water security") == "Health, food, and water security"
    assert fields.area("Low-emission transport") == "Transport" and fields.area("Gender") is None


def test_country_names_become_codes_and_unknown_names_stay_visible(tables):
    lookup = fields.country_lookup(tables)
    codes = fields.normalise("countries", ["Kenya", "the Philippines", "Niger (the)", "Kyrgyz Republic", "Atlantis"],
                             lookup)
    assert codes == frozenset({"KEN", "PHL", "NER", "KGZ", "?atlantis"})
    assert fields.normalise("countries", [], lookup) is None


def test_published_values_come_from_the_tidy_tables(tables):
    p = fields.published(tables, "FP902")
    assert p["entity"] == ("Made-up International Bank", "MIB") and p["countries"] == frozenset({"FJI", "GHA", "MWI"})
    assert (p["sector"], p["theme"], p["size"], p["risk_category"]) == ("Private", "Cross-cutting", "Large", "I-2")
    assert p["gcf_funding"]["by_currency"] == {"EUR": 40_000_000, "USD": 50_000_000}
    assert p["lifetime_co2_t"] == 250_000 and fields.published(tables, "FP901")["lifetime_co2_t"] is None


def test_agreement_rules(tables):
    p = fields.published(tables, "FP902")
    assert fields.outcome("gcf_funding", (40_100_000.0, "EUR"), p["gcf_funding"]) == "agrees"       # within 0.5%
    assert fields.outcome("gcf_funding", (40_300_000.0, "EUR"), p["gcf_funding"]) == "differs"
    assert fields.outcome("gcf_funding", (40_000_000.0, "GBP"), p["gcf_funding"]) == "differs"      # other currency
    assert fields.outcome("lifetime_co2_t", 240_000.0, p["lifetime_co2_t"]) == "agrees"             # within 5%
    assert fields.outcome("lifetime_co2_t", 200_000.0, p["lifetime_co2_t"]) == "differs"
    assert fields.outcome("lifetime_co2_t", None, p["lifetime_co2_t"]) == "missing"
    one = fields.published(tables, "FP901")
    assert fields.outcome("lifetime_co2_t", None, one["lifetime_co2_t"]) == "both none"
    assert fields.outcome("lifetime_co2_t", 5.0, one["lifetime_co2_t"]) == "extra"
    assert fields.outcome("entity", "MIB", p["entity"]) == "agrees"
    assert fields.outcome("entity", "Made-up International Bank (MIB)", p["entity"]) == "agrees"
    assert fields.outcome("entity", "Another Bank", p["entity"]) == "differs"
    assert fields.outcome("title", "MADE-UP TEST  PROJECT 2", p["title"]) == "agrees"
    assert fields.outcome("countries", frozenset({"FJI", "GHA"}), p["countries"]) == "differs"      # one is missing
    assert fields.outcome("gcf_funding", (10_000_000.0, None), one["gcf_funding"]) == "agrees"       # only USD lines


# ------------------------------------------------------------------------------------------- page choice

def test_the_first_way_reads_six_pages_and_the_search_finds_a_fact_deep_in_the_document():
    pages = ["FP000: Title\nAtlantis | Entity | Decision B.00/00"] + ["Nothing of interest here."] * 30
    pages[25] = "Expected tonnes of carbon dioxide equivalent Lifetime 9,000 tCO2eq"
    assert retrieve.select(pages, "first") == [0, 1, 2, 3, 4, 5]
    found = retrieve.select(pages, "retrieved")
    assert found[0] == 0 and 25 in found and len(found) <= retrieve.MAX_PAGES and found == sorted(found)
    assert retrieve.select(pages, "retrieved") == found                      # the same pages every time
    assert retrieve.select(pages[:3], "first") == [0, 1, 2]
    with pytest.raises(ValueError):
        retrieve.select(pages, "all")


# ------------------------------------------------------------------------------------------- the baseline

def test_the_cover_line_gives_title_countries_and_entity(tables):
    lookup = fields.country_lookup(tables)
    top = rules_extract.cover("FP900: A title that runs\nover two lines\nKenya, Fiji,\nGhana | Some Entity (SE) | "
                              "Decision B.99/01\n1 January 2026", lookup)
    assert top["title"] == "A title that runs over two lines" and top["entity"] == "Some Entity (SE)"
    assert rules_extract.countries_in(top["countries"], lookup) and "ghana" in rules_extract.countries_in(top["countries"], lookup)
    assert rules_extract.cover("No cover line here") == {}


def test_ticked_boxes_and_labelled_figures_are_read():
    labels = rules_extract.ticked_labels("\u2610 Micro (<=10)\n\u2612 Small (10<x<=50)\nYes \u2612 No \u2610")
    assert labels[0][0].startswith("Small") and labels[1][1] == "Yes"
    assert rules_extract.money_after("Total GCF funding requested USD 40 million", "Total GCF") == (40_000_000, "USD")
    assert rules_extract.money_after("Requested GCF amount 30 138 772 Euros", "Requested GCF amount") == (30_138_772, "EUR")
    assert rules_extract.money_after("Requested GCF amount US$ 49.0", "Requested GCF amount") is None   # unit unknown
    assert rules_extract.count_after("Lifetime 14,355,888 tCO2eq", "Lifetime", r"t\s?CO2") == 14_355_888


def test_the_baseline_reads_a_made_up_proposal(tables):
    lookup = fields.country_lookup(tables)
    published = fields.published(tables, "FP902")
    pages = ["\n".join(lines) for lines in made.pages_for("FP902", published)]
    got = rules_extract.extract(pages, lookup)
    rows = score.compare("rules", {"FP902": got}, {"FP902": published}, {"FP902": "development"}, lookup)
    outcomes = dict(zip(rows["field"], rows["outcome"]))
    assert all(outcomes[name] == "agrees" for name in ("title", "entity", "countries", "sector", "size",
                                                       "risk_category", "result_areas", "theme", "gcf_funding",
                                                       "direct_beneficiaries", "lifetime_co2_t")), outcomes
    assert got["lifetime_co2_t"]["page"] == 3 and got["title"]["page"] == 1


# ------------------------------------------------------------------------------------------- the model side

def test_an_answer_is_parsed_and_anything_unreadable_becomes_empty():
    text = "```json\n{\"fields\": {\"size\": {\"value\": \"Medium\", \"page\": 3, \"quote\": \"Project size Medium\"}, " \
           "\"sector\": \"Private\"}}\n```"
    answer = model_extract.parse(text)
    assert answer["size"] == {"value": "Medium", "quote": "Project size Medium", "page": 3}
    assert answer["sector"]["value"] == "Private" and answer["title"]["value"] is None
    for broken in ("", "no json here", "{not json}", "[1, 2]"):
        assert all(item["value"] is None for item in model_extract.parse(broken).values())


def test_a_quote_must_be_on_the_cited_page():
    pages = ["cover", "A.9. Project  size\nMedium", "other"]
    item = {"value": "Medium", "page": 2, "quote": "Project size Medium"}
    assert model_extract.grounded(item, pages, [0, 1]) is True                    # line breaks do not matter
    assert model_extract.grounded({**item, "page": 3}, pages, [0, 1, 2]) is False     # quote is not on that page
    assert model_extract.grounded({**item, "page": 2}, pages, [0, 2]) is False        # that page was not sent
    assert model_extract.grounded({**item, "quote": None}, pages, [0, 1]) is False
    assert model_extract.grounded({"value": None, "page": None, "quote": None}, pages, [0, 1]) is None


def test_the_request_marks_every_page_and_lists_every_field():
    request = model_extract.messages(["cover text", "second page"], [0, 1])
    assert request[0]["role"] == "system" and "[page 1]\ncover text" in request[1]["content"]
    assert "[page 2]\nsecond page" in request[1]["content"]
    assert all(f"- {name} (" in request[1]["content"] for name in fields.NAMES)


def client_with(responses: list, **kwargs) -> tuple:
    calls, waits = [], []

    def send(url, headers, body, timeout):
        calls.append({"url": url, "headers": dict(headers), "body": dict(body)})
        answer = responses.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    return llm.ChatClient(kwargs.pop("address", "https://name.openai.azure.com/"), "dep", "secret-key", send=send,
                          sleep=waits.append, **kwargs), calls, waits


def test_the_client_waits_when_busy_and_adapts_to_the_service():
    ok = {"choices": [{"message": {"content": "hello"}}]}
    client, calls, waits = client_with([llm._HttpError(429, "{}", retry_after=2.0), ok])
    assert llm.answer_text(client.chat([{"role": "user", "content": "hi"}])) == "hello"
    assert 2.0 <= waits[0] <= 2.25 and client.retries == 1
    client, calls, _ = client_with([llm._HttpError(401, "{}"), llm._HttpError(404, "{}"), ok])
    client.chat([])
    assert "Authorization" in calls[0]["headers"] and "api-key" in calls[1]["headers"]
    assert calls[2]["url"].endswith("/openai/deployments/dep/chat/completions?api-version=2024-10-21")
    refused = llm._HttpError(400, json.dumps({"error": {"message": "Unsupported parameter: 'seed'"}}))
    client, calls, _ = client_with([refused, ok, ok])
    client.chat([], seed=1, temperature=0)
    assert "seed" not in calls[1]["body"] and calls[1]["body"]["temperature"] == 0 and client.dropped == ["seed"]
    client.chat([], seed=1)
    assert "seed" not in calls[2]["body"]                                   # a refused setting is not sent again


def test_an_error_never_shows_the_key_or_the_address():
    client, _, _ = client_with([llm._HttpError(400, json.dumps({"error": {"message": "bad request"}}))])
    with pytest.raises(llm.ModelError) as caught:
        client.chat([])
    assert "secret-key" not in str(caught.value) and "name.openai" not in str(caught.value)
    assert "secret-key" not in repr(client) and "openai" not in repr(client)
    with pytest.raises(llm.ModelError, match="no key"):
        llm.ChatClient("https://x.example", "dep", "")
    client, _, waits = client_with([ConnectionError("TimeoutError")] * 3, max_retries=2)
    with pytest.raises(llm.ModelError, match="could not be reached"):
        client.chat([])
    assert len(waits) == 2


# ------------------------------------------------------------------------------------------- the whole run

@pytest.fixture(scope="module")
def project(tmp_path_factory, tables):
    """A folder with made-up tidy tables, four made-up proposals as PDF files, and a list of the documents."""
    root = tmp_path_factory.mktemp("part_c")
    store.write_tables(tables, root / "data" / SNAPSHOT)
    (root / "metadata").mkdir()
    pd.DataFrame({"ref": list(made.REFS), "set": list(made.REFS.values())}).to_csv(
        root / "metadata" / "part_c_documents.csv", index=False)
    folder = root / "data_raw" / SNAPSHOT / "proposals"
    folder.mkdir(parents=True)
    answers = {}
    for ref in made.REFS:
        published = fields.published(tables, ref)
        pages = made.pages_for(ref, published)
        made.write_pdf(folder / f"{ref}.pdf", pages)
        answers[ref] = made.perfect_answer(ref, published, pages)
    return root, answers


def arguments(root, step, *extra) -> list:
    return [step, "--snapshot", SNAPSHOT, "--data", str(root / "data"), "--raw", str(root / "data_raw"),
            "--reports", str(root / "reports"), "--metadata", str(root / "metadata"), *extra]


def test_the_pdf_files_are_read_page_by_page(project):
    root, _ = project
    pages = proposal_text.read_pages(root / "data_raw" / SNAPSHOT / "proposals" / "FP902.pdf")
    assert len(pages) == 3 and pages[0].startswith("FP902: Made-up test project 2")
    assert "\u2612 Energy generation and access" in pages[1] and "\u2610 Transport" in pages[1]
    assert len(proposal_text.text_hash(pages)) == 64 and proposal_text.clean("co\ufffefinance\r\nx") == "co-finance\nx"


def test_the_baseline_step_writes_scores_and_a_report_without_a_model(project, capsys):
    root, _ = project
    assert part_c.main(arguments(root, "rules")) == 0
    printed = capsys.readouterr().out
    assert "rules, development: 22 of 22 pairs agree" in printed and "rules, held back: 22 of 22" in printed
    reports = root / "reports" / SNAPSHOT
    assert {"PART_C_REPORT.md", "part_c_pairs.csv", "part_c_scores.csv", "part_c_page_choice.csv",
            "part_c_texts.csv", "part_c_consistency.csv", "part_c_review.csv", "part_c_facts.csv"} \
        <= {p.name for p in reports.iterdir()}
    text = (reports / "PART_C_REPORT.md").read_text(encoding="utf-8")
    assert "The language-model runs have not been made yet" in text and "| **All fields** | **22 of 22 (100%)** |" in text
    assert pd.read_csv(reports / "part_c_texts.csv")["pages"].tolist() == [3, 3, 3, 3]
    choice = pd.read_csv(reports / "part_c_page_choice.csv")
    assert choice["read_by_retrieved"].all() and len(pd.read_csv(reports / "part_c_review.csv")) == 0


def test_the_model_step_checks_the_endpoint_reads_every_document_and_keeps_the_answers(project, monkeypatch, capsys):
    root, answers = project
    monkeypatch.setenv(llm.KEY_VARIABLE, "test-key")
    with made.StandInModel(answers, busy_first=1) as model:
        code = part_c.main(arguments(root, "model", "--endpoint", model.address, "--deployment", "stand-in"))
        printed = capsys.readouterr().out
        assert code == 0, printed
        asked = model.requests
        assert asked == 1 + 1 + 4 * 2 * part_c.RUNS            # one busy signal, one check, then every document
        body = model.bodies[-1]["body"]
        assert body["model"] == "stand-in" and body["temperature"] == 0 and body["response_format"] == {"type": "json_object"}
        assert model.bodies[-1]["path"] == "/v1/chat/completions"
        assert part_c.main(arguments(root, "model", "--endpoint", model.address, "--deployment", "stand-in")) == 0
        assert model.requests == asked + 1                      # only the check: every answer was already kept
    assert "model, first pages, development: 22 of 22" in printed and "model, retrieved pages, held back: 22 of 22" in printed
    reports = root / "reports" / SNAPSHOT
    kept = sorted((reports / "part_c_answers").rglob("*.json"))
    assert len(kept) == 4 * 2 * part_c.RUNS
    record = json.loads(kept[0].read_text(encoding="utf-8"))
    assert record["model"] == "stand-in-1" and record["prompt_version"] == model_extract.PROMPT_VERSION
    assert "test-key" not in kept[0].read_text(encoding="utf-8") and "127.0.0.1" not in kept[0].read_text(encoding="utf-8")
    text = (reports / "PART_C_REPORT.md").read_text(encoding="utf-8")
    assert "Chosen: **first pages**" in text                    # a tie goes to the simpler way
    steady = pd.read_csv(reports / "part_c_consistency.csv")
    assert (steady["share_same"] == 1).all() and (steady["share_grounded"] == 1).all()
    assert "127.0.0.1" not in text and "test-key" not in printed


def test_the_report_step_scores_again_from_the_kept_answers(project, capsys):
    root, _ = project
    reports = root / "reports" / SNAPSHOT
    before = (reports / "part_c_scores.csv").read_text(encoding="utf-8")
    kept = [reports / "part_c_answers" / way / "run1" / "FP901.json" for way in retrieve.WAYS]
    originals = [path.read_text(encoding="utf-8") for path in kept]
    for path in kept:                                # the same changed answer under both ways of choosing pages
        record = json.loads(path.read_text(encoding="utf-8"))
        changed = json.loads(record["text"])
        changed["fields"]["size"] = {"value": "Large", "page": 2, "quote": "words that are not on the page"}
        record["text"] = json.dumps(changed)
        path.write_text(json.dumps(record), encoding="utf-8")
    try:
        assert part_c.main(arguments(root, "report")) == 0
        pairs = pd.read_csv(reports / "part_c_pairs.csv", keep_default_na=False)
        row = pairs[(pairs["system"] == "model, first pages") & (pairs["run"] == 1) & (pairs["ref"] == "FP901")
                    & (pairs["field"] == "size")].iloc[0]
        assert row["outcome"] == "differs" and row["grounded"] == "False"
        review = pd.read_csv(reports / "part_c_review.csv")
        assert review[["ref", "field", "outcome"]].values.tolist() == [["FP901", "size", "differs"]]
        steady = pd.read_csv(reports / "part_c_consistency.csv").set_index(["system", "set"])
        assert steady.loc[("model, first pages", "development"), "share_same"] < 1
        assert steady.loc[("model, first pages", "development"), "share_grounded"] < 1
    finally:
        for path, text in zip(kept, originals):
            path.write_text(text, encoding="utf-8")
    assert part_c.main(arguments(root, "report")) == 0
    assert (reports / "part_c_scores.csv").read_text(encoding="utf-8") == before
    capsys.readouterr()


def test_a_model_that_answers_nothing_is_scored_as_missing_without_warnings(project):
    root, _ = project
    inputs = part_c.Inputs(SNAPSHOT, root / "data", root / "data_raw", root / "metadata")
    nothing = {("first", 1): {ref: model_extract.parse("{\"fields\": {}}") for ref in inputs.refs}}
    pairs = part_c.all_pairs(inputs, nothing)
    silent = pairs[pairs["system"] == "model, first pages"]
    assert len(silent) == 4 * len(fields.NAMES) and set(silent["outcome"]) == {"missing", "both none"}
    assert part_c.choose_way(pairs) == "first" and len(part_c.consistency(pairs)) == 2


def test_part_c_stops_clearly_without_tables_or_without_an_address(tmp_path, project, capsys):
    assert part_c.main(arguments(tmp_path, "rules")) == 2
    assert "Run Part A for this snapshot first" in capsys.readouterr().err
    root, _ = project
    assert part_c.main(arguments(root, "model")) == 2
    assert "needs --endpoint and --deployment" in capsys.readouterr().err


def test_summaries_count_every_outcome():
    rows = pd.DataFrame({"system": ["s"] * 4, "outcome": ["agrees", "both none", "differs", "missing"]})
    table = score.summarise(rows, ["system"]).iloc[0]
    assert table["pairs"] == 4 and table["agreement"] == 0.5 and table["extra"] == 0
    assert score.summarise(rows.iloc[:0], ["system"]).empty and math.isclose(table["agrees"], 1)


def test_a_quote_is_exact_shortened_not_found_or_absent():
    pages = ["A.8. Total GCF funding requested 40 million USD. A.9. Project size Medium"]
    def check(quote, page=1, value="x"):
        return model_extract.quote_check({"value": value, "page": page, "quote": quote}, pages, [0])
    assert check("Total GCF funding requested 40 million USD") == "exact"
    assert check("Total GCF funding ... Project size Medium") == "shortened"
    assert check("Total GCF funding ... Project size Large") == "not found"
    assert check("Total GCF funding ... Project size Medium", page=2) == "not found"
    assert check(None) == "no quote" and check("anything", value=None) is None


def test_an_answer_that_ran_on_is_not_readable():
    assert model_extract.readable('{"fields": {}}')
    assert not model_extract.readable('{"fields": {"title": {"value": "A\\u0000') and not model_extract.readable("")


def test_the_difference_between_systems_is_paired_by_document():
    rows = [{"system": system, "set": name, "run": 1, "ref": f"{name}{i}", "field": "title",
             "outcome": "agrees" if system == "model, first pages" or i < 5 else "differs"}
            for system in ("model, first pages", "rules") for name in (part_c.DEV, part_c.HELD) for i in range(10)]
    table = part_c.differences(pd.DataFrame(rows), "model, first pages", draws=500)
    assert list(table["difference"]) == [0.5, 0.5] and (table["low"] > 0).all() and (table["high"] < 1).all()
