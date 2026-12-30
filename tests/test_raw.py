"""The raw files are read without being changed, and a change in their shape is noticed."""
import hashlib
import json

import pytest

from conftest import SNAPSHOT
from gcf_portfolio import raw


def test_manifest_lists_every_file_with_its_size_and_hash():
    listed = raw.manifest(SNAPSHOT)
    assert list(listed["file"]) == sorted(p.name for p in SNAPSHOT.iterdir())
    assert len(listed) == 5
    for name, size, digest in zip(listed["file"], listed["bytes"], listed["sha256"]):
        content = (SNAPSHOT / name).read_bytes()
        assert size == len(content)
        assert digest == hashlib.sha256(content).hexdigest()


def test_manifest_leaves_out_notes_and_hidden_files(tmp_path):
    (tmp_path / "gcf_projects_api.json").write_text("[]", encoding="utf-8")
    (tmp_path / "READ_ME_FIRST.txt").write_text("a note", encoding="utf-8")
    (tmp_path / ".DS_Store").write_text("x", encoding="utf-8")
    assert list(raw.manifest(tmp_path)["file"]) == ["gcf_projects_api.json"]


def test_the_made_up_records_have_exactly_the_expected_fields(records):
    assert raw.key_changes(records) == {"new_keys": [], "missing_keys": []}


def test_a_new_field_and_a_missing_field_are_reported(records):
    records[0]["SomethingNew"] = 1
    del records[1]["Theme"]
    assert raw.key_changes(records) == {"new_keys": ["SomethingNew"], "missing_keys": ["Theme"]}


@pytest.mark.parametrize("content", ['{"ApprovedRef": "FP901"}', "[]", '["FP901"]'])
def test_a_file_that_is_not_a_list_of_records_is_refused(tmp_path, content):
    path = tmp_path / "gcf_projects_api.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="not a list of project records"):
        raw.load_projects(path)


def test_a_record_without_a_reference_is_refused(tmp_path, records):
    del records[2]["ApprovedRef"]
    path = tmp_path / "gcf_projects_api.json"
    path.write_text(json.dumps(records), encoding="utf-8")
    with pytest.raises(ValueError, match="no ApprovedRef"):
        raw.load_projects(path)
