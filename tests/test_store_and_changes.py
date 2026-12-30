"""Tables survive being saved and read back, and two snapshots can be compared."""
import copy

import pandas as pd
import pytest

from gcf_portfolio import changes, dictionary, store, tidy


def test_every_table_reads_back_identical(tables, tmp_path):
    written = store.write_tables(tables, tmp_path)
    assert sorted(p.name for p in written) == sorted(f"{name}.csv" for name in tables)
    back = store.read_tables(tmp_path)
    assert set(back) == set(tables)
    for name, frame in tables.items():
        pd.testing.assert_frame_equal(back[name], frame.reset_index(drop=True), obj=name)


def test_dates_are_written_as_plain_days(tables, tmp_path):
    store.write_tables({"projects": tables["projects"]}, tmp_path)
    text = (tmp_path / "projects.csv").read_text(encoding="utf-8")
    assert "2022-03-17" in text and "T00:00:00" not in text


def test_text_that_looks_like_missing_is_kept(tmp_path):
    frame = dictionary.conform({"parse_issues": pd.DataFrame({
        "table": ["projects", "projects", "projects"], "ref": ["NA", "FP901", "FP902"],
        "field": ["status", "status", "status"], "raw_value": ["n/a", "None", "NULL"]})})["parse_issues"]
    store.write_tables({"parse_issues": frame}, tmp_path)
    back = store.read_table(tmp_path, "parse_issues")
    assert back["ref"].tolist() == ["NA", "FP901", "FP902"]
    assert back["raw_value"].tolist() == ["n/a", "None", "NULL"]


def test_a_file_with_an_unknown_column_is_refused(tmp_path):
    (tmp_path / "countries.csv").write_text("iso3,surprise\nKEN,1\n", encoding="utf-8")
    with pytest.raises(KeyError, match="surprise"):
        store.read_table(tmp_path, "countries")


@pytest.fixture()
def before_and_after(records):
    later = copy.deepcopy(records)
    by_ref = {record["ApprovedRef"]: record for record in later}
    by_ref["FP901"]["Status"] = "Completed"
    by_ref["SAP903"]["DateImplementationStart"] = "2027-01-04T00:00:00.000Z"
    by_ref["SAP903"]["Disbursements"] = [{
        "AmountDisbursed": 1_000_000, "AmountDisbursedUSDeq": 1_000_000, "Currency": "USD", "Entity": "MRE",
        "CurrentExchangeRate": {"CurrencyCode": "USD", "EffectiveDate": "2026-12-15", "ExchangeRate": 1},
        "ProjectDisbursementID": 99, "DateEffective": "2027-01-05"}]
    later = [record for record in later if record["ApprovedRef"] != "FP907"]
    new_project = copy.deepcopy(by_ref["FP901"])
    new_project.update({"ApprovedRef": "FP910", "ProjectsID": 90010, "Status": "Approved"})
    later.append(new_project)
    return tidy.build_tables(records)["project_summary"], tidy.build_tables(later)["project_summary"]


def test_added_removed_and_changed_projects_are_listed(before_and_after):
    found = changes.compare(*before_and_after)
    assert found.to_dict("records") == [
        {"ref": "FP901", "change": "changed", "field": "status", "old": "Under Implementation", "new": "Completed"},
        {"ref": "FP907", "change": "removed", "field": "status", "old": "Lapsed", "new": ""},
        {"ref": "FP910", "change": "added", "field": "status", "old": "", "new": "Approved"},
        {"ref": "SAP903", "change": "changed", "field": "disbursed_usd_eq", "old": "", "new": "1000000"},
        {"ref": "SAP903", "change": "changed", "field": "first_disbursement", "old": "", "new": "2027-01-05"},
        {"ref": "SAP903", "change": "changed", "field": "implementation_start", "old": "", "new": "2027-01-04"},
        {"ref": "SAP903", "change": "changed", "field": "last_disbursement", "old": "", "new": "2027-01-05"},
        {"ref": "SAP903", "change": "changed", "field": "n_disbursements", "old": "0", "new": "1"},
    ]


def test_the_same_snapshot_has_no_changes(before_and_after):
    assert changes.compare(before_and_after[0], before_and_after[0]).empty


def test_a_change_below_half_a_dollar_is_not_a_change(before_and_after):
    before = before_and_after[0]
    after = before.copy()
    after["gcf_funding"] = after["gcf_funding"] + 0.25
    assert changes.compare(before, after).empty


def test_the_comparison_runs_from_the_command_line(before_and_after, tmp_path, capsys):
    store.write_tables({"project_summary": before_and_after[0]}, tmp_path / "old")
    store.write_tables({"project_summary": before_and_after[1]}, tmp_path / "new")
    out = tmp_path / "changes.csv"
    assert changes.main(["--old", str(tmp_path / "old"), "--new", str(tmp_path / "new"), "--out", str(out)]) == 0
    assert "1 projects added, 1 removed, 6 values changed in 2 projects" in capsys.readouterr().out
    assert len(pd.read_csv(out)) == 8


def test_a_missing_snapshot_is_reported(tmp_path, capsys):
    assert changes.main(["--old", str(tmp_path / "nowhere"), "--new", str(tmp_path / "nowhere")]) == 2
    assert "Comparison stopped" in capsys.readouterr().err
