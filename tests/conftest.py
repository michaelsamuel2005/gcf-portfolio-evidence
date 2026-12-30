"""Shared test set-up. All tests run on the made-up download in tests/fixtures/snapshot (see make_fixtures.py)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from gcf_portfolio import build

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tests" / "fixtures" / "snapshot"
DOWNLOADED = pd.Timestamp("2026-12-28")


@pytest.fixture(scope="session")
def tables() -> dict:
    """Every tidy table built from the made-up download. Tests must not change them."""
    return build.build(SNAPSHOT)


@pytest.fixture(scope="session")
def results(tables):
    """(summary, flags) of all checks on the made-up download."""
    from gcf_portfolio import rules
    return rules.run(tables, DOWNLOADED)


@pytest.fixture()
def records() -> list:
    """A fresh copy of the made-up project records, free to be changed by a test."""
    with open(SNAPSHOT / "gcf_projects_api.json", encoding="utf-8") as handle:
        return json.load(handle)


def by_ref(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.set_index("ref")
