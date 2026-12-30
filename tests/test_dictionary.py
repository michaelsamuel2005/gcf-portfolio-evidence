"""The data dictionary describes every column of every table, and the files in metadata/ are up to date."""
import io

import pandas as pd
import pytest

from conftest import ROOT
from gcf_portfolio import dictionary, rules


def test_every_table_is_described(tables):
    assert set(tables) == set(dictionary.TABLES)


def test_every_column_is_described_and_nothing_described_is_missing(tables):
    for name, frame in tables.items():
        assert set(frame.columns) == set(dictionary.TABLES[name].columns), name


def test_every_column_is_stored_as_its_declared_type(tables):
    for name, frame in tables.items():
        for column, spec in dictionary.TABLES[name].columns.items():
            assert str(frame[column].dtype) == dictionary.TYPES[spec.type], f"{name}.{column}"


def test_every_description_says_something():
    listed = dictionary.data_dictionary()
    assert len(listed) == sum(len(table.columns) for table in dictionary.TABLES.values())
    assert (listed["description"].str.len() > 10).all()
    assert not listed.duplicated(["table", "column"]).any()


def test_the_key_of_each_table_identifies_every_row(tables):
    for name, frame in tables.items():
        key = list(dictionary.TABLES[name].key)
        if key:
            assert not frame.duplicated(key).any(), name


def test_an_undescribed_column_is_refused(tables):
    frame = tables["countries"].copy()
    frame["surprise"] = 1
    with pytest.raises(KeyError, match="surprise"):
        dictionary.conform({"countries": frame})


def test_a_whole_number_column_refuses_a_fraction():
    with pytest.raises(TypeError):
        dictionary.conform({"countries": pd.DataFrame({"n_readiness": [1.5]})}, strict=False)


def test_an_empty_text_is_stored_as_missing():
    frame = dictionary.conform({"countries": pd.DataFrame({"region": ["Africa", "", None]})}, strict=False)["countries"]
    assert frame["region"].isna().tolist() == [False, True, True]


def as_csv(frame: pd.DataFrame) -> str:
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False, lineterminator="\n")
    return buffer.getvalue()


@pytest.mark.parametrize("file_name, current", [
    ("data_dictionary.csv", dictionary.data_dictionary),
    ("tables.csv", dictionary.table_catalogue),
    ("validation_rules.csv", rules.catalogue),
])
def test_the_metadata_files_match_the_code(file_name, current):
    """If this fails, run `make metadata` (or Part A) so that metadata/ is rewritten, and commit the result."""
    saved = (ROOT / "metadata" / file_name).read_text(encoding="utf-8")
    assert saved == as_csv(current())
