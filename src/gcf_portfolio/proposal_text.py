"""Part C: the text of the funding proposals, page by page.

Every later step (finding the right pages, the rule-based extraction, the model) works on the same page texts, so
the text is read once per document and kept in ``data/<snapshot>/proposal_text/<REF>.json``. The SHA-256 of each
document's text goes into the results, so a later run can tell whether the same text was read.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

BREAK_HYPHEN = "\ufffe"          # what the PDF reader returns for a hyphen at the end of a line


def read_pages(pdf: Path) -> list:
    """The text of every page of a PDF file, in page order. A page without text gives an empty string."""
    import pypdfium2
    document = pypdfium2.PdfDocument(str(pdf))
    try:
        pages = []
        for index in range(len(document)):
            page = document[index]
            text_page = page.get_textpage()
            pages.append(clean(text_page.get_text_range()))
            text_page.close()
            page.close()
        return pages
    finally:
        document.close()


def clean(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").replace(BREAK_HYPHEN, "-")


def text_hash(pages: list) -> str:
    return hashlib.sha256("\f".join(pages).encode("utf-8")).hexdigest()


def load(ref: str, pdf_folder: Path, text_folder: Path) -> list:
    """Page texts of one document: from the kept copy if there is one, otherwise from the PDF (and then kept)."""
    kept = Path(text_folder) / f"{ref}.json"
    if kept.is_file():
        return json.loads(kept.read_text(encoding="utf-8"))
    pdf = Path(pdf_folder) / f"{ref}.pdf"
    if not pdf.is_file():
        raise FileNotFoundError(f"{pdf} does not exist. Run python -m gcf_portfolio.fetch_proposals first.")
    pages = read_pages(pdf)
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    return pages


def describe(texts: dict) -> pd.DataFrame:
    """One row per document: pages, pages with almost no text, characters and the hash of the text."""
    rows = [{"ref": ref, "pages": len(pages), "pages_without_text": sum(len(p.strip()) < 50 for p in pages),
             "characters": sum(len(p) for p in pages), "text_sha256": text_hash(pages)}
            for ref, pages in sorted(texts.items())]
    return pd.DataFrame(rows, columns=["ref", "pages", "pages_without_text", "characters", "text_sha256"])
