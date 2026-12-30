"""The four spreadsheet exports are read into typed tables, and a change in their shape stops the run."""
import pandas as pd
import pytest
from openpyxl import Workbook

from conftest import SNAPSHOT
from gcf_portfolio import odl


def write_sheet(path, rows):
    book = Workbook()
    for row in rows:
        book.active.append(row)
    book.save(path)


def test_text_cells_become_numbers_dates_and_yes_no(tables):
    grants = tables["readiness"]
    assert str(grants["financing"].dtype) == "float64"
    assert str(grants["approved_date"].dtype) == "datetime64[ns]"
    assert str(grants["sids"].dtype) == "boolean"
    first = grants.iloc[0]
    assert first["financing"] == 300_000 and first["approved_date"] == pd.Timestamp("2015-05-01")
    assert not bool(first["sids"]) and first["row"] == 2


def test_sept_is_read_as_september_and_the_spelling_is_kept(tables):
    grants = tables["readiness"].set_index("row")
    assert grants.loc[4, "approved_date"] == pd.Timestamp("2022-09-14")
    assert grants.loc[4, "approved_date_format"] == "# Sept #"
    assert grants.loc[2, "approved_date_format"] == "# May #"


def test_the_export_time_is_read_from_the_file_name():
    when = odl.export_time(odl.find_export(SNAPSHOT, "projects"))
    assert when == pd.Timestamp("2023-11-14 22:13:20.001", tz="UTC")
    assert odl.export_time(SNAPSHOT / "gcf_projects_api.json") is None


def test_the_newest_export_is_used(tmp_path):
    for stamp in ("1700000000001", "1700000009999", "1700000005000"):
        (tmp_path / f"ODL-Export-countries-{stamp}.xlsx").write_bytes(b"")
    assert odl.find_export(tmp_path, "countries").name == "ODL-Export-countries-1700000009999.xlsx"


def test_a_missing_export_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError, match="ODL-Export-readiness"):
        odl.find_export(tmp_path, "readiness")


@pytest.mark.parametrize("header", [
    ["ISO3", "Country Name", "Region", "SIDS", "LDCs", "# RP", "# FA", "RP Financing $"],                       # one fewer
    ["ISO3", "Country Name", "Region", "SIDS", "LDCs", "# RP", "# FA", "RP Financing $", "FA Financing $", "New"],  # one more
])
def test_changed_columns_stop_the_run(tmp_path, header):
    path = tmp_path / "ODL-Export-countries-1700000000004.xlsx"
    write_sheet(path, [header, ["KEN"] + ["1"] * (len(header) - 1)])
    with pytest.raises(ValueError, match="columns have changed"):
        odl.countries(path)


def test_a_number_that_cannot_be_read_is_listed(tmp_path):
    path = tmp_path / "ODL-Export-countries-1700000000004.xlsx"
    write_sheet(path, [list(odl.COUNTRY_COLUMNS), ["KEN", "Kenya", "Africa", "FALSE", "maybe", "2", "one", "800000", "10"]])
    frame, issues = odl.countries(path)
    assert pd.isna(frame.loc[0, "n_funded_activities"]) and pd.isna(frame.loc[0, "ldc"])
    assert sorted(zip(issues["ref"], issues["field"], issues["raw_value"])) == [
        ("row 2", "ldc", "maybe"), ("row 2", "n_funded_activities", "one")]


def test_country_names_are_split_even_when_a_name_contains_a_comma():
    known = {"Fiji": "FJI", "Korea, Republic of": "KOR", "Samoa": "WSM"}
    assert odl.split_countries("Fiji, Korea, Republic of, Samoa", known) == ["Fiji", "Korea, Republic of", "Samoa"]
    assert odl.split_countries("Samoa, Atlantis", known) == ["Samoa", "Atlantis"]     # an unknown name is kept
    assert odl.split_countries(None, known) == [] and odl.split_countries(pd.NA, known) == []


def test_a_multi_country_grant_gives_one_row_per_country(tables):
    named = tables["readiness_countries"]
    both = named[named["row"] == 9]
    assert list(both["country"]) == ["Samoa", "Tonga"] and list(both["iso3"]) == ["WSM", "TON"]
    assert list(both["n_countries_in_row"]) == [2, 2]
    assert list(both["row_financing"]) == [600_000, 600_000]          # the amount is not divided
    assert tables["readiness"].set_index("row").loc[9, "n_countries"] == 2


def test_a_country_outside_the_list_has_no_code(tables):
    named = tables["readiness_countries"]
    assert named[named["iso3"].isna()]["country"].tolist() == ["Atlantis"]
