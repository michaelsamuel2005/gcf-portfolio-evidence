"""Part B runs in one command on tidy tables, writes every file it promises, and can check its own results."""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest

import made_up
from gcf_portfolio import figures, part_b, store

TABLES = {"part_b_population.csv", "part_b_groups.csv", "part_b_curves.csv", "part_b_tests.csv",
          "part_b_models.csv", "part_b_sensitivity.csv", "part_b_cut_days.csv", "part_b_start_dates.csv",
          "part_b_facts.csv"}
FIGURES = {"part_b_first_payment_curves.png", "part_b_hazard_ratios.png", "part_b_medians_by_period.png"}
SNAPSHOT = "2026-12-28"


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    """A folder with made-up tidy tables, and the result of running Part B on it once."""
    root = tmp_path_factory.mktemp("part_b")
    data = root / "data" / SNAPSHOT
    data.mkdir(parents=True)
    summary, disbursements = made_up.portfolio()
    for name, frame in (("project_summary", summary), ("disbursements", disbursements)):
        frame.to_csv(data / f"{name}.csv", index=False, date_format="%Y-%m-%d", lineterminator="\n")
    code = part_b.main(["--snapshot", SNAPSHOT, "--data", str(root / "data"), "--reports", str(root / "reports")])
    return root, code


def arguments(root, *extra) -> list:
    return ["--snapshot", SNAPSHOT, "--data", str(root / "data"), "--reports", str(root / "reports"), *extra]


def test_the_made_up_tables_come_back_with_the_types_of_the_data_dictionary(project):
    root, _ = project
    summary = store.read_table(root / "data" / SNAPSHOT, "project_summary")
    assert str(summary["approval_date"].dtype).startswith("datetime64") and str(summary["any_sids"].dtype) == "boolean"
    assert str(summary["n_countries"].dtype) == "Int64" and len(summary) == 600


def test_one_command_writes_the_report_the_tables_and_the_figures(project):
    root, code = project
    reports = root / "reports" / SNAPSHOT
    assert code == 0
    assert {p.name for p in reports.iterdir()} == TABLES | {"PART_B_REPORT.md", "figures"}
    assert {p.name for p in (reports / "figures").iterdir()} == FIGURES
    for name in FIGURES:
        content = (reports / "figures" / name).read_bytes()
        assert content[:8] == b"\x89PNG\r\n\x1a\n" and len(content) > 20_000
    text = (reports / "PART_B_REPORT.md").read_text(encoding="utf-8")
    for name in FIGURES:
        assert f"](figures/{name})" in text
    assert "Not GCF's internal data and not an official assessment" in text


def test_the_saved_tables_hold_what_the_report_says(project):
    root, _ = project
    reports = root / "reports" / SNAPSHOT
    facts = pd.read_csv(reports / "part_b_facts.csv").set_index("fact")
    assert facts.loc["cutoff_day", "text"] == "2026-12-17" and facts.loc["download_day", "text"] == SNAPSHOT
    groups = pd.read_csv(reports / "part_b_groups.csv")
    assert set(groups["analysis"]) == {"First payment", "Implementation start date as published",
                                       "Small island developing States, one-country projects"}
    main = groups[(groups["analysis"] == "First payment") & (groups["period"] == "All periods")].set_index("group")
    assert main.loc["All projects", "projects"] == facts.loc["analysed", "value"]
    assert main.loc["All projects", "paid"] == facts.loc["paid", "value"]
    text = (reports / "PART_B_REPORT.md").read_text(encoding="utf-8")
    assert f"uses the {main.loc['All projects', 'projects']} whose status is" in text
    models = pd.read_csv(reports / "part_b_models.csv")
    assert {"Unadjusted", "Adjusted", "Adjusted, cut at one year", "Log of days (least squares)"} <= set(models["model"])
    assert set(models["kind"]) == {"hazard ratio", "ratio of waiting times"}
    assert ((models["lower"] < models["ratio"]) & (models["ratio"] < models["upper"])).all()


def test_a_second_run_writes_the_same_tables_and_report(project, tmp_path):
    root, _ = project
    again = tmp_path / "reports"
    assert part_b.main(["--snapshot", SNAPSHOT, "--data", str(root / "data"), "--reports", str(again)]) == 0
    for name in sorted(TABLES | {"PART_B_REPORT.md"}):
        assert (again / SNAPSHOT / name).read_bytes() == (root / "reports" / SNAPSHOT / name).read_bytes(), name


def test_check_passes_on_untouched_results_and_names_a_changed_value(project, capsys):
    root, _ = project
    assert part_b.main(arguments(root, "--check")) == 0
    assert "check passed" in capsys.readouterr().out
    path = root / "reports" / SNAPSHOT / "part_b_models.csv"
    original = path.read_text(encoding="utf-8")
    models = pd.read_csv(path)
    models.loc[0, "ratio"] = models.loc[0, "ratio"] * 1.01
    models.to_csv(path, index=False, lineterminator="\n")
    try:
        assert part_b.main(arguments(root, "--check")) == 1
        assert "part_b_models.csv, row 2, ratio" in capsys.readouterr().out
        path.unlink()
        assert part_b.main(arguments(root, "--check")) == 1
        assert "part_b_models.csv: the saved table is missing" in capsys.readouterr().out
    finally:
        path.write_text(original, encoding="utf-8")
    assert part_b.main(arguments(root, "--check")) == 0


def test_check_does_not_write_anything(project):
    root, _ = project
    reports = root / "reports" / SNAPSHOT
    before = {p: p.stat().st_mtime_ns for p in reports.rglob("*") if p.is_file()}
    assert part_b.main(arguments(root, "--check")) == 0
    assert {p: p.stat().st_mtime_ns for p in reports.rglob("*") if p.is_file()} == before


def test_part_b_stops_with_a_clear_message_when_part_a_has_not_run(tmp_path, capsys):
    code = part_b.main(["--snapshot", SNAPSHOT, "--data", str(tmp_path / "data"), "--reports", str(tmp_path / "r")])
    assert code == 2 and "Run Part A for this snapshot first" in capsys.readouterr().err
    assert not (tmp_path / "r").exists()


def test_the_small_made_up_download_runs_without_the_model_figure(tmp_path, tables):
    data = tmp_path / "data" / SNAPSHOT
    store.write_tables({name: tables[name] for name in ("project_summary", "disbursements")}, data)
    assert part_b.main(["--snapshot", SNAPSHOT, "--data", str(tmp_path / "data"),
                        "--reports", str(tmp_path / "reports")]) == 0
    reports = tmp_path / "reports" / SNAPSHOT
    assert {p.name for p in (reports / "figures").iterdir()} == FIGURES - {"part_b_hazard_ratios.png"}
    assert "The adjusted model was not fitted" in (reports / "PART_B_REPORT.md").read_text(encoding="utf-8")


def test_every_part_b_figure_quoted_in_the_readme_is_in_the_report():
    root = Path(__file__).resolve().parents[1]
    readme = (root / "README.md").read_text(encoding="utf-8")
    section = readme.split("## What Part B found in the same download")[1].split("\n## ")[0]
    report = (root / "reports" / "2026-12-28" / "PART_B_REPORT.md").read_text(encoding="utf-8")
    recount = (root / "reports" / "2026-12-28" / "part_b_recount.txt").read_text(encoding="utf-8")
    crosscheck = (root / "reports" / "2026-12-28" / "part_b_crosscheck.txt").read_text(encoding="utf-8")
    bullets = [line for line in section.split("\n- ")[1:]]
    assert len(bullets) == 6
    for bullet in bullets[:5]:
        for number in re.findall(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?%?", bullet):
            assert number in report, f"{number} is in the README but not in the report"
    assert "204 of 204 recounted values agree" in recount and "204 of 204" in bullets[5]
    assert "14 of 14 comparisons agree" in crosscheck and "14 of 14" in bullets[5]


def test_long_titles_are_wrapped_and_colours_follow_the_groups():
    assert figures._wrap("word " * 30, 66).count("\n") >= 2
    assert figures.COLOURS == {"One country": "#257de0", "More than one country": "#f47230"}
