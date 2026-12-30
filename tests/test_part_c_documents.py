"""The list of funding proposals kept in metadata/ is complete, well-formed and exactly the recorded sample."""
import pandas as pd

from conftest import ROOT
from gcf_portfolio import fetch_proposals

LISTED = pd.read_csv(ROOT / "metadata" / "part_c_documents.csv")
SAMPLE = pd.read_csv(ROOT / "reports" / "2026-12-28" / "part_c_sample.csv")


def test_forty_projects_of_which_ten_are_held_back():
    assert len(LISTED) == 40 and LISTED["ref"].is_unique
    assert LISTED["set"].value_counts().to_dict() == {"development": 30, "held back": 10}


def test_every_document_has_an_address_the_download_will_accept():
    assert LISTED["pdf_url"].str.startswith(fetch_proposals.ALLOWED_PREFIX + "sites/default/files/").all()
    assert LISTED["pdf_url"].str.endswith(".pdf").all() and LISTED["pdf_url"].is_unique
    assert LISTED["document_page"].str.startswith(fetch_proposals.ALLOWED_PREFIX + "document/").all()
    assert pd.to_datetime(LISTED["cover_date"], format="%Y-%m-%d").notna().all()


def test_the_list_is_exactly_the_recorded_sample():
    assert sorted(zip(LISTED["ref"], LISTED["set"])) == sorted(zip(SAMPLE["ref"], SAMPLE["set"]))
    assert sorted(zip(LISTED["ref"], LISTED["period"], LISTED["modality"])) == sorted(
        zip(SAMPLE["ref"], SAMPLE["period"], SAMPLE["modality"]))


def test_every_period_and_both_modalities_are_in_the_sample():
    assert set(SAMPLE["period"]) == {"2015-2018", "2019-2021", "2022-2024", "2025 on"}
    assert set(SAMPLE["modality"]) == {"FP", "SAP"}
    assert SAMPLE["status"].isin(["Approved", "Under Implementation", "Completed"]).all()
