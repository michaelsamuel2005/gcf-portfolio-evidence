"""Every check flags exactly the records with the planted problem, and nothing else.

EXPECTED is written from the plan of the made-up download (tests/fixtures/make_fixtures.py), not copied from the
output of the checks. A check that is added without an entry here fails ``test_every_check_has_an_expectation``.
"""
import pandas as pd
import pytest

from conftest import DOWNLOADED
from gcf_portfolio import rules, tidy

EXPECTED = {
    "P01": set(),                       # no reference is repeated (see the test with a repeated record below)
    "P02": {"FP904B"},                  # reference with a letter at the end
    "P03": set(),
    "P04": set(),
    "P05": {"FP905"},                   # start 1 Jun 2018, approval 20 Oct 2018
    "P06": {"FP906"},                   # completion 31 Dec 2023, start 1 Feb 2024
    "P07": {"FP904B"},                  # under implementation, no start date
    "P08": {"FP906"},                   # status Approved with a start date and a payment
    "P09": {"FP905"},                   # 60 + 40 is not 90
    "P10": {"FP904B"},                  # one share is "n/a"
    "P11": {"FP906"},                   # adaptation theme, 30% mitigation
    "P12": {"FP906"},                   # size "Tiny"
    "P13": {"FP908"},                   # start on the approval day
    "C01": set(),
    "C02": {"FP906"},                   # countries 10 + 10, project 30
    "F01": {"FP904B"},                  # no funding lines
    "F02": {"FP906", "FP908"},          # GCF line 25 against 30; a line listed twice gives 16 against 8
    "F03": {"FP906"},                   # instrument "Undefined"
    "F04": {"FP908"},                   # two lines carry B.42, the project was approved at B.40
    "F05": {"FP908"},                   # line 12 is listed twice
    "D01": {"FP902"},                   # a row without a date
    "D02": {"FP905"},                   # payment 1 Sep 2018, approval 20 Oct 2018
    "D03": {"FP906"},                   # row dated 2031
    "D04": {"FP905"},                   # 65 paid against a line of 60
    "D05": {"FP902", "FP908"},          # a zero row; a negative row
    "D06": {"FP908"},                   # paid in euros, no euro line
    "D07": {"FP908"},                   # 1,000,000 EUR at 0.8 is 1,250,000, the file gives 1,400,000
    "E01": {"FP905"},                   # accredited 28 Feb 2019, approved 20 Oct 2018
    "E02": {"FP905"},                   # direct access, international entity
    "E03": {"FP908"},                   # no accreditation date
    "R01": {"row 5"},                   # no reference
    "R02": {"row 6", "row 7"},          # reference "RosterFirm"
    "R03": {"RosterFirm"},              # used by two rows
    "R04": {"row 4"},                   # "14 Sept 2022"
    "R05": {"row 3"},                   # no activity type
    "R06": {"row 4"},                   # no delivery partner
    "R07": {"row 8"},                   # region "APAC, AP"
    "R08": {"row 6", "row 7"},          # the same row twice
    "R09": {"row 10"},                  # "Atlantis" is not in the country list
    "N01": {"MA5", "MZZ"},              # two sizes; no size
    "K01": {"ZZZ"},                     # region "Non-Eligible"
    "X01": {"FP907"},                   # lapsed project, not in the Open Data Library's list
    "X02": {"FP909"},                   # only in the Open Data Library's list
    "X03": {"SAP903"},                  # 9,000,000 against 9,500,000
    "X04": {"FP902"},                   # theme differs
    "X05": {"FP906"},                   # two countries against one
    "X06": {"MRE"},                     # the list says 2 projects, the API file has 1
    "X07": {"MA6"},                     # the list says 31,000,000, the project has 30,000,000
    "X08": {"FP908"},                   # entity MXX is not in the entity list
    "X09": {"MWI"},                     # the list says 2 funded activities, one listed project names Malawi
    "X10": {"TON"},                     # the list says 20,000,000, the project record gives 10,000,000
    "X11": {"GHA"},                     # the list says 2 Readiness grants, one row names Ghana
    "X12": {"FJI"},                     # the list says 450,000, the row gives 400,000
}


def flagged(results, rule_id: str) -> set:
    flags = results[1]
    return set(flags.loc[flags["rule_id"] == rule_id, "key"])


def test_every_check_has_an_expectation():
    assert set(EXPECTED) == {rule.rule_id for rule in rules.ALL_RULES}
    assert len({rule.rule_id for rule in rules.ALL_RULES}) == len(rules.ALL_RULES) == 53


@pytest.mark.parametrize("rule_id", sorted(EXPECTED))
def test_each_check_flags_exactly_the_planted_records(results, rule_id):
    assert flagged(results, rule_id) == EXPECTED[rule_id]


def test_clean_records_are_never_flagged(results):
    keys = set(results[1]["key"])
    assert not keys & {"FP901", "KEN", "MNE", "row 2", "KEN-RS-001"}


def test_every_check_but_four_is_shown_to_fire(results):
    never = {rule_id for rule_id, keys in EXPECTED.items() if not keys}
    assert never == {"P01", "P03", "P04", "C01"}       # these four are shown to fire in the tests below


def test_the_summary_counts_what_was_checked_and_what_was_flagged(results):
    summary = results[0].set_index("rule_id")
    assert list(summary.loc["P02", ["checked", "flagged", "keys_flagged"]]) == [8, 1, 1]
    assert list(summary.loc["F04", ["checked", "flagged", "keys_flagged"]]) == [15, 2, 1]    # two lines, one project
    assert list(summary.loc["F05", ["checked", "flagged", "keys_flagged"]]) == [14, 1, 1]    # 14 distinct identifiers
    assert list(summary.loc["D04", ["checked", "flagged", "keys_flagged"]]) == [6, 1, 1]     # six project-currency pairs
    assert list(summary.loc["D06", ["checked", "flagged", "keys_flagged"]]) == [7, 1, 1]
    assert list(summary.loc["R03", ["checked", "flagged", "keys_flagged"]]) == [7, 1, 1]     # 7 distinct references
    assert list(summary.loc["X12", ["checked", "flagged", "keys_flagged"]]) == [8, 1, 1]     # 10 countries, 2 shared
    assert int(summary["flagged"].sum()) == len(results[1])


def test_a_flag_gives_the_values_behind_it(results):
    flags = results[1].set_index("rule_id")
    assert flags.loc["D04", "detail"] == "payments add up to 65,000,000 USD, GCF funding lines in USD add up to 60,000,000"
    assert flags.loc["D07", "detail"] == ("row 11: 1,000,000 EUR at the recorded rate 0.8 is 1,250,000 US dollars, "
                                          "the file gives 1,400,000")
    assert flags.loc["P08", "detail"] == "status is 'Approved' but there is an implementation start date and 1 payment(s)"
    assert flags.loc["P10", "detail"] == "1 result-area share(s) cannot be read; the others add up to 100.00"
    assert flags.loc["F05", "detail"] == "funding line 12 is listed 2 times (Board meetings B.40, B.42)"
    assert "with every line identifier counted once the lines add up to 8,000,000" in "".join(flags.loc["F02", "detail"])


def test_the_catalogue_gives_every_check_a_question():
    listed = rules.catalogue()
    assert len(listed) == 53
    assert listed["what_a_flag_asks"].str.endswith("?").all()
    assert set(listed["kind"]) == {"structure", "completeness", "consistency", "timing", "amounts", "reconciliation"}


def api_flags(records) -> pd.DataFrame:
    return rules.run(tidy.build_tables(records), DOWNLOADED, rules=rules.API_RULES)[1]


def keys_of(flags: pd.DataFrame, rule_id: str) -> set:
    return set(flags.loc[flags["rule_id"] == rule_id, "key"])


def test_the_api_checks_run_without_the_exports(records):
    summary, flags = rules.run(tidy.build_tables(records), DOWNLOADED, rules=rules.API_RULES)
    assert len(summary) == len(rules.API_RULES) == 30
    assert keys_of(flags, "D04") == {"FP905"}


def test_a_repeated_reference_is_flagged_and_does_not_stop_the_run(records):
    flags = api_flags(records + [dict(records[0])])
    assert keys_of(flags, "P01") == {"FP901"}
    assert flags.loc[flags["rule_id"] == "P01", "detail"].item() == "reference appears 2 times"


def test_an_empty_name_is_flagged(records):
    records[0]["ProjectName"] = "   "
    records[1]["Theme"] = None
    flags = api_flags(records)
    assert keys_of(flags, "P03") == {"FP901", "FP902"}
    assert set(flags.loc[flags["rule_id"] == "P03", "detail"]) == {"project_name is empty", "theme is empty"}


def test_an_approval_date_that_cannot_be_read_is_flagged(records):
    records[0]["ApprovalDate"] = "soon"
    records[1]["ApprovalDate"] = None
    tables = tidy.build_tables(records)
    flags = rules.run(tables, DOWNLOADED, rules=rules.API_RULES)[1]
    assert keys_of(flags, "P04") == {"FP901", "FP902"}
    assert ("projects", "FP901", "approval_date", "soon") in set(map(tuple, tables["parse_issues"].values))


def test_a_project_without_countries_is_flagged(records):
    records[0]["Countries"] = []
    assert keys_of(api_flags(records), "C01") == {"FP901"}


@pytest.mark.parametrize("left, right, differs", [
    (100.0, 101.0, False),                 # one unit apart: within the absolute tolerance
    (100.0, 101.5, True),
    (1_004_000.0, 1_000_000.0, False),     # 0.4 per cent apart: within the relative tolerance
    (1_006_000.0, 1_000_000.0, True),      # 0.6 per cent apart
    (float("nan"), 5.0, False),            # a missing amount is not a difference
    (5.0, float("nan"), False),
])
def test_amounts_are_compared_with_a_tolerance(left, right, differs):
    assert bool(rules._differs(pd.Series([left]), pd.Series([right])).iloc[0]) is differs
