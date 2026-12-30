"""The Part C sample is fixed by rule: same tables and same seed, same projects."""
import pandas as pd
import pytest

from gcf_portfolio import sample, store


def test_periods_follow_the_approval_year():
    assert [sample.period_of(year) for year in (2015, 2018, 2019, 2021, 2022, 2024, 2025, 2027)] == [
        "2015-2018", "2015-2018", "2019-2021", "2019-2021", "2022-2024", "2022-2024", "2025 on", "2025 on"]


def test_only_listed_projects_that_are_not_lapsed_or_discontinued_are_eligible(tables):
    pool = sample.eligible(tables["project_summary"])
    # FP905 is discontinued and FP907 is lapsed and not in the Open Data Library's list
    assert sorted(pool["ref"]) == ["FP901", "FP902", "FP904B", "FP906", "FP908", "SAP903"]
    assert pool.set_index("ref").loc["SAP903", ["period", "modality"]].tolist() == ["2025 on", "SAP"]


@pytest.mark.parametrize("sizes, n, expected", [
    ({"a": 50, "b": 30, "c": 20}, 10, {"a": 5, "b": 3, "c": 2}),          # exact shares
    ({"a": 85, "b": 4, "c": 11}, 10, {"a": 8, "b": 1, "c": 1}),           # a small group still gets one place
    ({"a": 3, "b": 97}, 50, {"a": 1, "b": 49}),                           # 1.5 and 48.5: the tie goes to the later name
    ({"a": 1, "b": 99}, 40, {"a": 1, "b": 39}),                           # never more places than members
    ({"a": 5, "b": 5, "c": 5}, 2, {"a": 0, "b": 1, "c": 1}),              # fewer places than groups
])
def test_places_are_shared_in_proportion(sizes, n, expected):
    places = sample.allocate(sizes, n)
    assert places == expected
    assert sum(places.values()) == n and all(places[g] <= sizes[g] for g in sizes)


def test_asking_for_more_than_there_is_fails():
    with pytest.raises(ValueError, match="cannot choose 5 from 3"):
        sample.allocate({"a": 1, "b": 2}, 5)


def test_the_sample_is_the_same_every_time_and_changes_with_the_seed(tables):
    summary = tables["project_summary"]
    first = sample.choose(summary, n=4, held_back=1)
    again = sample.choose(summary.sample(frac=1, random_state=3), n=4, held_back=1)     # row order must not matter
    pd.testing.assert_frame_equal(first, again)
    assert len(first) == 4 and first["ref"].is_unique
    assert first["set"].value_counts().to_dict() == {"development": 3, "held back": 1}
    seeds = {tuple(sample.choose(summary, n=3, held_back=1, seed=str(seed))["ref"]) for seed in range(12)}
    assert len(seeds) > 1


def test_every_group_is_represented_when_there_is_room(tables):
    chosen = sample.choose(tables["project_summary"], n=5, held_back=2)
    groups = set(zip(chosen["period"], chosen["modality"]))
    pool = sample.eligible(tables["project_summary"])
    assert groups == set(zip(pool["period"], pool["modality"]))
    assert list(chosen.columns) == sample.COLUMNS


def test_the_command_writes_the_sample_and_checks_a_document_list(tables, tmp_path, capsys):
    store.write_tables({"project_summary": tables["project_summary"]}, tmp_path / "data" / "2026-12-28")
    args = ["--snapshot", "2026-12-28", "--data", str(tmp_path / "data"), "--reports", str(tmp_path / "reports"),
            "--n", "4", "--held-back", "1"]
    assert sample.main(args) == 0
    written = pd.read_csv(tmp_path / "reports" / "2026-12-28" / "part_c_sample.csv")
    assert len(written) == 4 and "4 projects chosen, 1 of them held back" in capsys.readouterr().out

    listed = tmp_path / "documents.csv"
    written[["ref", "set"]].to_csv(listed, index=False)
    assert sample.main(args + ["--check", str(listed)]) == 0
    written.assign(set="development")[["ref", "set"]].to_csv(listed, index=False)      # the held-back mark is lost
    assert sample.main(args + ["--check", str(listed)]) == 1
    assert "DOES NOT list exactly these projects" in capsys.readouterr().out


def test_too_large_a_sample_is_refused(tables, tmp_path, capsys):
    store.write_tables({"project_summary": tables["project_summary"]}, tmp_path / "data" / "x")
    assert sample.main(["--snapshot", "x", "--data", str(tmp_path / "data"), "--reports", str(tmp_path / "r")]) == 2
    assert "cannot choose 40 from 6" in capsys.readouterr().err
