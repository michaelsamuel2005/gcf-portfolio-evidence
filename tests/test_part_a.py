"""Part A runs in one command, writes every file it promises, and gives the same files when it is run again."""
import shutil

import pandas as pd
import pytest

from conftest import SNAPSHOT
from gcf_portfolio import build, dictionary, part_a, report

REPORT_FILES = {"PART_A_REPORT.md", "raw_files.csv", "validation_summary.csv", "validation_flags.csv",
                "completeness.csv", "source_reconciliation.csv"}


def run(tmp_path, name="one", snapshot="2026-12-28", extra=()):
    raw_root = tmp_path / name / "data_raw"
    shutil.copytree(SNAPSHOT, raw_root / snapshot)
    args = ["--snapshot", snapshot, "--raw", str(raw_root), "--data", str(tmp_path / name / "data"),
            "--reports", str(tmp_path / name / "reports"), "--metadata", str(tmp_path / name / "metadata"), *extra]
    return part_a.main(args), tmp_path / name


def test_one_command_writes_everything(tmp_path, capsys):
    code, out = run(tmp_path)
    assert code == 0
    assert sorted(p.name for p in (out / "data" / "2026-12-28").iterdir()) == sorted(f"{t}.csv" for t in dictionary.TABLES)
    assert {p.name for p in (out / "reports" / "2026-12-28").iterdir()} == REPORT_FILES
    assert {p.name for p in (out / "metadata").iterdir()} == {"data_dictionary.csv", "tables.csv", "validation_rules.csv"}
    printed = capsys.readouterr().out
    assert "13 tables written" in printed and "53 checks: 49 flagged at least one item (55 flags in all)" in printed


def test_the_report_says_what_it_is_and_carries_the_figures(tmp_path):
    _, out = run(tmp_path)
    text = (out / "reports" / "2026-12-28" / "PART_A_REPORT.md").read_text(encoding="utf-8")
    assert text.startswith("# Part A report: download of 2026-12-28")
    assert "Not GCF's internal data and not an official assessment" in text
    assert "first published by the Green Climate Fund" in text and "not endorsed by the Green Climate Fund" in text
    assert "| Funded activities | Projects in the API file only | 1 | Lapsed: 1 |" in text
    assert "| D04 | amounts |" in text and "| result_areas | FP904B | value_pct | n/a |" in text
    assert "5 of 8 projects have at least one payment" in text


def test_the_flags_file_matches_the_summary(tmp_path):
    _, out = run(tmp_path)
    folder = out / "reports" / "2026-12-28"
    summary, flags = pd.read_csv(folder / "validation_summary.csv"), pd.read_csv(folder / "validation_flags.csv")
    assert len(summary) == 53 and summary["flagged"].sum() == len(flags) == 55
    assert flags.groupby("rule_id").size().to_dict() == summary[summary["flagged"] > 0].set_index("rule_id")["flagged"].to_dict()


def test_running_twice_gives_identical_files(tmp_path):
    _, first = run(tmp_path, "one")
    _, second = run(tmp_path, "two")
    for folder in ("data/2026-12-28", "reports/2026-12-28", "metadata"):
        for path in sorted((first / folder).iterdir()):
            assert path.read_bytes() == (second / folder / path.name).read_bytes(), path.name


def test_the_raw_files_are_left_untouched(tmp_path):
    before = {p.name: p.read_bytes() for p in SNAPSHOT.iterdir()}
    _, out = run(tmp_path)
    assert {p.name: p.read_bytes() for p in (out / "data_raw" / "2026-12-28").iterdir()} == before


def test_a_folder_not_named_after_a_day_needs_the_download_day(tmp_path, capsys):
    code, _ = run(tmp_path, "one", snapshot="latest")
    assert code == 2 and "not a date written as YYYY-MM-DD" in capsys.readouterr().err
    code, out = run(tmp_path, "two", snapshot="latest", extra=("--retrieved", "2026-12-28"))
    assert code == 0 and (out / "reports" / "latest" / "PART_A_REPORT.md").exists()


def test_a_missing_download_is_explained(tmp_path, capsys):
    code = part_a.main(["--snapshot", "2026-12-28", "--raw", str(tmp_path / "data_raw"), "--data", str(tmp_path / "d"),
                        "--reports", str(tmp_path / "r"), "--metadata", str(tmp_path / "m")])
    assert code == 2
    assert "docs/DATA_SOURCES.md says how to download the five files" in capsys.readouterr().err


def test_a_missing_file_stops_the_run(tmp_path, capsys):
    raw_root = tmp_path / "data_raw"
    shutil.copytree(SNAPSHOT, raw_root / "2026-12-28")
    next((raw_root / "2026-12-28").glob("ODL-Export-readiness-*.xlsx")).unlink()
    code = part_a.main(["--snapshot", "2026-12-28", "--raw", str(raw_root), "--data", str(tmp_path / "d"),
                        "--reports", str(tmp_path / "r"), "--metadata", str(tmp_path / "m")])
    assert code == 2 and "ODL-Export-readiness" in capsys.readouterr().err


def test_the_download_day_is_read_from_the_folder_name_or_given():
    assert build.snapshot_date("2026-12-28") == pd.Timestamp("2026-12-28")
    assert build.snapshot_date("latest", "2027-01-02") == pd.Timestamp("2027-01-02")
    with pytest.raises(ValueError):
        build.snapshot_date("28 December")


def test_completeness_counts_filled_and_missing_values(tables):
    counted = report.completeness(tables).set_index(["table", "column"])
    start = counted.loc[("projects", "implementation_start")]          # SAP903, FP904B and FP907 have none
    assert (start["rows"], start["filled"], start["missing"], start["missing_pct"]) == (8, 5, 3, 37.5)
    assert counted.loc[("projects", "ref"), "distinct"] == 8
    assert len(counted) == sum(len(frame.columns) for frame in tables.values())


def test_the_key_check_notices_a_repeated_key(tables):
    assert all(report.key_is_unique(tables).values())
    doubled = dict(tables, countries=pd.concat([tables["countries"], tables["countries"].head(1)]))
    assert report.key_is_unique(doubled)["countries"] is False
