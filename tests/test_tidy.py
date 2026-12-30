"""The nested project records become one table per kind of thing, and the summary is worked out correctly."""
import pandas as pd
import pytest

from conftest import by_ref
from gcf_portfolio import tidy


def test_one_row_per_thing(tables):
    assert len(tables["projects"]) == 8
    assert len(tables["project_countries"]) == 11      # 1 + 3 + 1 + 1 + 1 + 2 + 1 + 1
    assert len(tables["project_entities"]) == 8
    assert len(tables["funding_lines"]) == 15          # 2 + 3 + 1 + 0 + 2 + 2 + 1 + 4
    assert len(tables["disbursements"]) == 11          # 2 + 3 + 0 + 0 + 2 + 1 + 0 + 3
    assert len(tables["result_areas"]) == 64           # 8 projects x 8 result areas
    assert len(tables["project_summary"]) == 8


def test_both_date_formats_of_the_source_are_read():
    read = tidy.parse_dates(pd.Series(["2015-11-05T00:00:00.000Z", "2017-05-31", None, "not a date"]))
    assert list(read.dt.strftime("%Y-%m-%d").fillna("")) == ["2015-11-05", "2017-05-31", "", ""]


@pytest.mark.parametrize("ref, to_start, to_payment", [
    ("FP901", 168, 202),     # 17 Mar 2022 to 1 Sep 2022, and to 5 Oct 2022
    ("FP902", 281, 384),     # 13 Nov 2019 to 20 Aug 2020, and to 1 Dec 2020
    ("FP905", -141, -49),    # start and first payment before approval
    ("FP908", 0, 79),        # start on the approval day; first payment 10 Jan 2025
])
def test_days_from_approval(tables, ref, to_start, to_payment):
    row = by_ref(tables["project_summary"]).loc[ref]
    assert row["days_approval_to_implementation"] == to_start
    assert row["days_approval_to_first_disbursement"] == to_payment


def test_a_project_that_has_not_started_has_no_days(tables):
    row = by_ref(tables["project_summary"]).loc["SAP903"]
    assert pd.isna(row["days_approval_to_implementation"])
    assert pd.isna(row["days_approval_to_first_disbursement"])


def test_a_multi_country_project_is_summarised_over_its_countries(tables):
    row = by_ref(tables["project_summary"]).loc["FP902"]
    assert row["n_countries"] == 3 and row["n_regions"] == 2
    assert row["region"] == "Multiple regions"
    assert bool(row["is_multi_country"]) and bool(row["any_sids"]) and bool(row["any_ldc"])
    assert row["country_gcf_financing"] == 100_000_000


def test_a_single_country_project_keeps_its_region(tables):
    row = by_ref(tables["project_summary"]).loc["FP901"]
    assert row["region"] == "Africa" and not bool(row["is_multi_country"])


def test_only_rows_above_zero_count_as_payments(tables):
    summary = by_ref(tables["project_summary"])
    zero_row = summary.loc["FP902"]              # 20,000,000 USD, 10,000,000 EUR and a zero row without a date
    assert zero_row["n_disbursement_rows"] == 3 and zero_row["n_disbursements"] == 2
    assert zero_row["n_undated_rows"] == 1 and zero_row["n_zero_or_negative_rows"] == 1
    assert zero_row["disbursed_usd_eq"] == 32_500_000            # 20,000,000 + 10,000,000 / 0.8
    negative_row = summary.loc["FP908"]          # 2,000,000, minus 500,000, and 1,000,000 EUR given as 1,400,000 USD
    assert negative_row["n_disbursements"] == 2
    assert negative_row["disbursed_usd_eq"] == 2_900_000
    assert negative_row["first_disbursement"] == pd.Timestamp("2025-01-10")


def test_no_rows_means_a_count_of_zero_and_a_missing_amount(tables):
    summary = by_ref(tables["project_summary"])
    assert summary.loc["SAP903", "n_disbursements"] == 0 and pd.isna(summary.loc["SAP903", "disbursed_usd_eq"])
    assert summary.loc["FP904B", "n_funding_lines"] == 0 and pd.isna(summary.loc["FP904B", "gcf_lines_usd_eq"])


def test_a_euro_line_is_added_in_us_dollar_equivalents(tables):
    assert by_ref(tables["project_summary"]).loc["FP902", "gcf_lines_usd_eq"] == 100_000_000   # 40,000,000 / 0.8 + 50,000,000


def test_a_line_listed_twice_is_marked_and_can_be_counted_once(tables):
    lines = tables["funding_lines"]
    repeats = lines[lines["repeats_earlier_line"]]
    assert list(repeats["ref"]) == ["FP908"] and list(repeats["board_meeting"]) == ["B.42"]
    row = by_ref(tables["project_summary"]).loc["FP908"]
    assert row["gcf_lines_usd_eq"] == 16_000_000 and row["gcf_lines_once_usd_eq"] == 8_000_000


def test_result_area_shares_are_numbers(tables):
    row = by_ref(tables["project_summary"]).loc["FP906"]
    assert row["adaptation_share_pct"] == 70 and row["mitigation_share_pct"] == 30


def test_a_value_that_cannot_be_read_is_listed_not_dropped(tables):
    issues = tables["parse_issues"]
    assert issues.to_dict("records") == [{"table": "result_areas", "ref": "FP904B", "field": "value_pct",
                                          "raw_value": "n/a"}]
    areas = tables["result_areas"]
    assert areas[areas["ref"] == "FP904B"]["value_pct"].isna().sum() == 1
    assert len(areas[areas["ref"] == "FP904B"]) == 8                      # the row is kept


def test_a_record_with_no_lists_at_all_still_builds(records):
    bare = {key: value for key, value in records[0].items()
            if key not in ("Countries", "Entities", "Funding", "Disbursements", "ResultAreas")}
    built = tidy.build_tables([bare])
    row = built["project_summary"].iloc[0]
    assert row["n_countries"] == 0 and row["n_entities"] == 0 and row["n_funding_lines"] == 0
    assert row["n_disbursements"] == 0 and pd.isna(row["first_disbursement"])
