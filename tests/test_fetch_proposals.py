"""The download of the funding proposals is gentle and careful. No test touches the network."""
import hashlib

import pandas as pd
import pytest

from gcf_portfolio import fetch_proposals

PDF = b"%PDF-1.7 made-up document"
SITE = "https://www.greenclimate.fund/sites/default/files/document/"


def documents(**addresses) -> pd.DataFrame:
    return pd.DataFrame({"ref": list(addresses), "pdf_url": list(addresses.values())})


def serving(pages: dict, asked: list):
    def get(url):
        asked.append(url)
        if url not in pages:
            raise OSError("HTTP Error 404: Not Found")
        return pages[url]
    return get


def test_documents_are_saved_under_their_reference_with_size_and_hash(tmp_path):
    asked = []
    result = fetch_proposals.fetch(documents(FP901=SITE + "a.pdf", SAP903=SITE + "b.pdf"), tmp_path / "proposals",
                                   serving({SITE + "a.pdf": PDF, SITE + "b.pdf": PDF + b" two"}, asked), pause=0)
    assert asked == [SITE + "a.pdf", SITE + "b.pdf"]
    assert (tmp_path / "proposals" / "FP901.pdf").read_bytes() == PDF
    assert result.to_dict("records")[0] == {"ref": "FP901", "file": "FP901.pdf", "bytes": len(PDF),
                                            "sha256": hashlib.sha256(PDF).hexdigest(), "status": "downloaded"}
    assert list(result["status"]) == ["downloaded", "downloaded"]


def test_a_document_that_is_already_there_is_not_fetched_again(tmp_path):
    (tmp_path / "FP901.pdf").write_bytes(PDF)
    asked = []
    result = fetch_proposals.fetch(documents(FP901=SITE + "a.pdf"), tmp_path, serving({}, asked), pause=0)
    assert asked == [] and list(result["status"]) == ["already there"]
    assert result.loc[0, "bytes"] == len(PDF)


@pytest.mark.parametrize("url, content, status", [
    ("https://example.org/a.pdf", PDF, "refused: not an address on www.greenclimate.fund"),
    (SITE + "a.pdf", b"<html>Sorry</html>", "refused: the response is not a PDF"),
    (SITE + "a.pdf", PDF + b"x" * 2_000_000, "refused: larger than 1 MB"),
    (None, PDF, "no address"),
    (SITE + "missing.pdf", None, "failed: HTTP Error 404: Not Found"),
])
def test_what_should_not_be_saved_is_not_saved(tmp_path, url, content, status):
    pages = {} if content is None else {url: content}
    result = fetch_proposals.fetch(documents(FP901=url), tmp_path, serving(pages, []), pause=0, max_mb=1)
    assert list(result["status"]) == [status]
    assert result.loc[0, "file"] is None and list(tmp_path.iterdir()) == []      # nothing left behind, no .part file


def test_one_failure_does_not_stop_the_others(tmp_path):
    result = fetch_proposals.fetch(documents(FP901=SITE + "gone.pdf", FP902=SITE + "b.pdf"), tmp_path,
                                   serving({SITE + "b.pdf": PDF}, []), pause=0)
    assert list(result["status"]) == ["failed: HTTP Error 404: Not Found", "downloaded"]


def test_the_command_writes_a_record_and_says_when_something_is_missing(tmp_path, monkeypatch, capsys):
    listed = tmp_path / "documents.csv"
    documents(FP901=SITE + "a.pdf", FP902=SITE + "gone.pdf").to_csv(listed, index=False)
    monkeypatch.setattr(fetch_proposals, "_get", serving({SITE + "a.pdf": PDF}, []))
    args = ["--snapshot", "2026-12-28", "--raw", str(tmp_path / "data_raw"), "--documents", str(listed),
            "--reports", str(tmp_path / "reports"), "--pause", "0"]
    assert fetch_proposals.main(args) == 1
    printed = capsys.readouterr().out
    assert "1 of 2 documents are in the folder" in printed and "FP902: failed: HTTP Error 404: Not Found" in printed
    record = pd.read_csv(tmp_path / "reports" / "2026-12-28" / "part_c_documents_downloaded.csv")
    assert list(record["status"]) == ["downloaded", "failed: HTTP Error 404: Not Found"]
    assert (tmp_path / "data_raw" / "2026-12-28" / "proposals" / "FP901.pdf").exists()

    monkeypatch.setattr(fetch_proposals, "_get", serving({SITE + "gone.pdf": PDF}, []))      # the document appears
    assert fetch_proposals.main(args) == 0
    assert "1 already there" in capsys.readouterr().out


def test_a_missing_list_is_reported(tmp_path, capsys):
    assert fetch_proposals.main(["--snapshot", "x", "--documents", str(tmp_path / "none.csv")]) == 2
    assert "Download stopped" in capsys.readouterr().err
