"""The recount in checks/ must agree with the published Part C tables, and must notice when they are changed."""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports" / "2026-12-28"


def recount(folder):
    return subprocess.run([sys.executable, str(ROOT / "checks" / "recount_part_c.py"), str(folder)],
                          capture_output=True, text=True)


def test_the_published_scores_can_be_recounted_from_the_kept_answers():
    result = recount(REPORTS)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "kept answers read: 240" in result.stdout


def test_a_changed_outcome_and_a_changed_answer_are_noticed(tmp_path):
    folder = tmp_path / "2026-12-28"
    shutil.copytree(REPORTS, folder)
    table = folder / "part_c_pairs.csv"
    table.write_text(table.read_text(encoding="utf-8").replace(",differs,", ",agrees,", 1), encoding="utf-8")
    (folder / "part_c_answers" / "first" / "run1" / "FP021.json").write_text(
        '{"ref": "FP021", "way": "first", "run": 1, "text": "{}"}', encoding="utf-8")
    result = recount(folder)
    assert result.returncode == 1
    assert "judged differs, table says agrees" in result.stdout and "none in the answer" in result.stdout
