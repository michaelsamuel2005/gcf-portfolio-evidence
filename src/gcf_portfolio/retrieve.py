"""Part C: choosing which pages of a funding proposal are read for the extraction.

A proposal has 30 to 170 pages and the wanted facts sit on a few of them, not always near the front. Two ways of
choosing pages are compared:

* ``first``      the first six pages, with no search at all
* ``retrieved``  the cover page plus, for every field, the two pages that score highest for that field's search
                 terms, up to twelve pages

A page's score for a field is the sum over the field's terms of weight x log(1 + number of times the term occurs).
Nothing is learned from the documents, so the choice is the same on every machine.
"""
from __future__ import annotations

import math

from .fields import FIELDS, plain

FIRST_PAGES = 6
PER_FIELD = 2
MAX_PAGES = 12
WAYS = ("first", "retrieved")


def _words(pages: list) -> list:
    """Every page in the plain form in which terms are counted (worked out once per document)."""
    return [f" {plain(text)} " for text in pages]


def scores(pages: list, field, words: list = None) -> list:
    """One score per page for one field."""
    words = _words(pages) if words is None else words
    return [sum(weight * math.log1p(page.count(f" {plain(term)} ")) for term, weight in field.terms)
            for page in words]


def ranked(pages: list, field, words: list = None) -> list:
    """Page positions for one field, best first; pages that mention none of its terms are left out."""
    values = scores(pages, field, words)
    order = sorted(range(len(pages)), key=lambda i: (-values[i], i))
    return [i for i in order if values[i] > 0]


def select(pages: list, way: str) -> list:
    """Positions (from 0) of the pages to read, in page order."""
    if way == "first":
        return list(range(min(FIRST_PAGES, len(pages))))
    if way != "retrieved":
        raise ValueError(f"unknown way of choosing pages: {way!r}")
    chosen = [0] if pages else []
    words = _words(pages)
    best = [ranked(pages, field, words)[:PER_FIELD] for field in FIELDS]
    for rank in range(PER_FIELD):                       # every field's best page first, then the second best
        for candidates in best:
            if rank < len(candidates) and candidates[rank] not in chosen and len(chosen) < MAX_PAGES:
                chosen.append(candidates[rank])
    return sorted(chosen)
