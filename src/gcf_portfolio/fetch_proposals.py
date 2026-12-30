"""Downloading the approved funding proposals of the Part C sample.

    python -m gcf_portfolio.fetch_proposals --snapshot 2026-12-28

reads ``metadata/part_c_documents.csv`` (one row per sampled project, with the address of its approved funding
proposal on the Green Climate Fund's website) and saves each document as
``data_raw/<snapshot>/proposals/<reference>.pdf``. The documents are the Green Climate Fund's and stay out of
version control, like the other raw files.

The download is deliberately gentle: one document at a time, a pause after each, and a document that is already
there is not fetched again. Only addresses on www.greenclimate.fund are accepted, and a response that is not a PDF
is not saved.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import time
import urllib.request
from pathlib import Path

import pandas as pd

ALLOWED_PREFIX = "https://www.greenclimate.fund/"
USER_AGENT = "gcf-portfolio-evidence/0.1 (independent practice project; one-off download of public funding proposals)"
COLUMNS = ["ref", "file", "bytes", "sha256", "status"]


def _get(url: str, timeout: float = 60.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def fetch(documents: pd.DataFrame, folder: Path, get=_get, pause: float = 2.0, max_mb: float = 80.0) -> pd.DataFrame:
    """Download every document that is not there yet. Returns one row per document saying what happened."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for ref, url in zip(documents["ref"], documents["pdf_url"]):
        path = folder / f"{ref}.pdf"
        if path.exists() and path.stat().st_size > 0:
            status = "already there"
        elif not isinstance(url, str) or not url.strip():
            status = "no address"
        elif not url.startswith(ALLOWED_PREFIX):
            status = "refused: not an address on www.greenclimate.fund"
        else:
            try:
                content = get(url)
                if not content.startswith(b"%PDF"):
                    status = "refused: the response is not a PDF"
                elif len(content) > max_mb * 1_000_000:
                    status = f"refused: larger than {max_mb:g} MB"
                else:
                    part = path.with_suffix(".part")      # write under another name first, so that a broken
                    part.write_bytes(content)             # download never looks like a finished document
                    part.replace(path)
                    status = "downloaded"
            except (OSError, ValueError) as problem:
                status = f"failed: {problem}"
            time.sleep(pause)
        saved = path.exists() and path.stat().st_size > 0
        rows.append({"ref": ref, "file": path.name if saved else None,
                     "bytes": path.stat().st_size if saved else None,
                     "sha256": hashlib.sha256(path.read_bytes()).hexdigest() if saved else None, "status": status})
    return pd.DataFrame(rows, columns=COLUMNS)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gcf_portfolio.fetch_proposals",
                                     description="Download the approved funding proposals of the Part C sample.")
    parser.add_argument("--snapshot", required=True, help="download folder under --raw, for example 2026-12-28")
    parser.add_argument("--raw", default="data_raw", help="folder that holds the snapshot folders (default: data_raw)")
    parser.add_argument("--documents", default="metadata/part_c_documents.csv", help="the list of documents")
    parser.add_argument("--reports", default="reports", help="where the record of the download goes (default: reports)")
    parser.add_argument("--pause", type=float, default=2.0, help="seconds to wait after each download (default: 2)")
    args = parser.parse_args(argv)
    try:
        documents = pd.read_csv(args.documents)
    except FileNotFoundError as problem:
        print(f"Download stopped: {problem}", file=sys.stderr)
        return 2
    folder = Path(args.raw) / args.snapshot / "proposals"
    print(f"{len(documents)} documents, saved to {folder}. This takes a few minutes.")
    result = fetch(documents, folder, _get, args.pause)
    record = Path(args.reports) / args.snapshot / "part_c_documents_downloaded.csv"
    record.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(record, index=False, lineterminator="\n", encoding="utf-8")
    counts = result["status"].str.split(":").str[0].value_counts()
    there = int(result["file"].notna().sum())
    megabytes = result["bytes"].sum() / 1_000_000
    print(", ".join(f"{count} {status}" for status, count in counts.items()))
    print(f"{there} of {len(result)} documents are in the folder ({megabytes:.0f} MB). Record: {record}")
    for ref, status in zip(result["ref"], result["status"]):
        if status not in ("downloaded", "already there"):
            print(f"  {ref}: {status}")
    return 0 if there == len(result) else 1


if __name__ == "__main__":
    sys.exit(main())
