"""Part C: a rule-based extraction that uses no model. It is the baseline the model has to beat.

The rules read the same page texts as the model. They know the layout of the cover page, look for ticked boxes
and for a few labels followed by a value. They were written by looking at development documents only; the
held-back documents were not opened while the rules were written.
"""
from __future__ import annotations

import re
from collections import Counter

from . import fields
from .fields import plain

TICKED = "\u2612\u2611\u2713\u2714"                 # the box characters that mean "selected"
EMPTY = "\u2610\u25a1"
MONEY = re.compile(r"(?P<c1>USD|EUR|US\$|\u20ac)?\s*(?P<n>\d{1,3}(?: \d{3})+|\d[\d,]*\.?\d*)\s*"
                   r"(?P<s>billion|bn|million|mn|mio|m\b)?\s*(?P<c2>USD|EUR|Euros?)?", re.IGNORECASE)
SMALLEST_AMOUNT = 100_000                           # GCF funding below this is a misread unit, not an amount
FRONT = 12                                           # the summary of a proposal is within its first pages


def ticked_labels(text: str) -> list:
    """The label next to every ticked box: the words after it, or the word before it for 'Yes [x] No [ ]'."""
    labels = []
    for match in re.finditer(f"[{TICKED}]", text):
        after = re.split(f"[{TICKED}{EMPTY}\n]", text[match.end():match.end() + 90])[0].strip()
        before = re.split(f"[{TICKED}{EMPTY}\n]", text[max(0, match.start() - 60):match.start()])[-1].strip()
        if not after and match.end() < len(text):
            after = re.split(f"[{TICKED}{EMPTY}\n]", text[match.end():match.end() + 91].lstrip("\n"))[0].strip()
        labels.append((after, before))
    return labels


def cover(first_page: str, lookup: dict = None) -> dict:
    """Title, countries text and entity from the cover line 'FP000: Title / Countries | Entity | Decision B.00/00'.

    The list of countries can run over several lines before the first bar; it starts at the first line after the
    title's first line that begins with a known country name or with 'Multiple'.
    """
    lines = [line.strip() for line in first_page.split("\n") if line.strip()]
    start = next((i for i, line in enumerate(lines) if re.match(r"^(FP|SAP)\s?\d{3}[A-Z]?\s?:", line)), None)
    bar = next((i for i, line in enumerate(lines) if "|" in line), None)
    if start is None or bar is None or bar <= start:
        return {}
    for i in range(start + 1, bar):
        opening = plain(lines[i])
        if opening.startswith("multiple") or any(opening.startswith(name + " ") or opening == name
                                                 for name in (lookup or {}) if len(name) > 3):
            bar = i
            break
    title = " ".join([re.sub(r"^(FP|SAP)\s?\d{3}[A-Z]?\s?:\s*", "", lines[start])] + lines[start + 1:bar])
    rest = " ".join(lines[bar:bar + 6])
    rest = re.split(r"\|?\s*(?:Decision\s+)?B\.\d{2}/\d{2}", rest)[0]
    parts = [part.strip() for part in rest.split("|")]
    return {"title": title.strip(), "countries": parts[0] if parts else "",
            "entity": parts[1] if len(parts) > 1 else ""}


def countries_in(text: str, lookup: dict) -> list:
    """Known country names found in a text, longest names first so that 'Guinea-Bissau' is not read as 'Guinea'."""
    words = f" {plain(text)} "
    found = []
    for name in sorted(lookup, key=len, reverse=True):
        if len(name) > 3 and f" {name} " in words:
            found.append(name)
            words = words.replace(f" {name} ", " | ")
    return found


def money_after(text: str, label: str, window: int = 160):
    """The first amount with a currency or a scale word after a label, as (amount, currency)."""
    for match in re.finditer(label, text, flags=re.IGNORECASE):
        for found in MONEY.finditer(text[match.end():match.end() + window]):
            code = fields.currency((found.group("c1") or "") + " " + (found.group("c2") or ""))
            amount = fields.number(f"{found.group('n').replace(' ', '')} {found.group('s') or ''}")
            if (code or found.group("s")) and amount is not None:
                return (amount, code) if amount >= SMALLEST_AMOUNT else None
    return None


def count_after(text: str, label: str, unit: str = "", window: int = 120):
    """The first number after a label, with 'million' and the like applied; ``unit`` must follow it if given."""
    pattern = re.compile(r"(\d[\d,]*\.?\d*)\s*(billion|bn|million|mn|mio|m\b)?\s*" + unit, re.IGNORECASE)
    for match in re.finditer(label, text, flags=re.IGNORECASE):
        found = pattern.search(text[match.end():match.end() + window])
        if found:
            return fields.number(f"{found.group(1)} {found.group(2) or ''}")
    return None


def extract(pages: list, lookup: dict) -> dict:
    """One document: field name -> {"value": as read, "page": page number from 1 or None}."""
    out = {name: {"value": None, "page": None} for name in fields.NAMES}

    def put(name, value, page):
        if value not in (None, "", [], ()) and out[name]["value"] is None:
            out[name] = {"value": value, "page": page}

    front = pages[:FRONT]
    top = cover(pages[0], lookup) if pages else {}
    put("title", top.get("title"), 1)
    put("entity", top.get("entity"), 1)
    named = countries_in(top.get("countries", ""), lookup)
    if named and "multiple" not in top.get("countries", "").lower():
        put("countries", named, 1)
    areas = []
    for number, text in enumerate(front, start=1):
        flat = re.sub(r"\s+", " ", text)
        labels = ticked_labels(text)
        if out["countries"]["value"] is None:
            match = re.search(r"Countr(?:y|ies)\s*(?:\(\s*ies\s*\)|/ies)?(?:\s*/\s*region)?", text)
            if match:
                put("countries", countries_in(text[match.end():match.end() + 500], lookup), number)
        match = re.search(r"Public or\s+private sector\s+(Public|Private)", flat, flags=re.IGNORECASE)
        put("sector", match.group(1) if match else next(
            (after for after, _ in labels if re.match(r"(public|private) sector", after, flags=re.IGNORECASE)), None),
            number)
        put("theme", next((after for after, _ in labels
                           if re.fullmatch(r"(mitigation|adaptation|cross-cutting)", after, flags=re.IGNORECASE)),
                          None), number)
        match = re.search(r"Project size\s+(Micro|Small|Medium|Large)", flat, flags=re.IGNORECASE)
        put("size", match.group(1) if match else next(
            (after for after, _ in labels if re.match(r"(micro|small|medium|large)\b", after, flags=re.IGNORECASE)),
            None), number)
        match = re.search(r"ESS category\s+(I\s?-?\s?[123]|[ABC])\b", flat)
        if match:
            put("risk_category", match.group(1), number)
        elif re.search(r"Category C or I-3\?\s*Yes\s*[" + TICKED + "]", flat):
            put("risk_category", "C", number)
        for after, _ in labels:
            if fields.area(after) and (number, fields.area(after)) not in areas:
                areas.append((number, fields.area(after)))
        put("gcf_funding", _money(money_after(flat, r"Total GCF\s+funding\s+requested|Requested GCF amount")), number)
        if "eneficiar" in flat:                              # "Direct: 0.4mn tonne" is an emission figure, not people
            put("direct_beneficiaries", count_after(flat, r"Direct\s*:(?!\s*[\d.,]+\s*(?:mn|million|m)?\s*t)"), number)
        put("lifetime_co2_t", count_after(flat, r"Expected\s+mitigation\s+(?:outcome|impact)", r"(?:mn\s+)?t", 200),
            number)
    if areas:
        put("result_areas", [name for _, name in areas], areas[0][0])
        if out["theme"]["value"] is None:
            kinds = {"Mitigation" if fields.AREAS.index(name) < 4 else "Adaptation" for _, name in areas}
            put("theme", "Cross-cutting" if len(kinds) == 2 else kinds.pop(), areas[0][0])
    for number, text in enumerate(pages, start=1):                       # facts that sit deeper in older proposals
        flat = re.sub(r"\s+", " ", text)
        put("lifetime_co2_t", count_after(flat, r"Lifetime", r"t\s?CO2", 40), number)
        put("gcf_funding", _money(money_after(flat, r"Requested GCF amount|GCF funding requested", 60)), number)
    if out["risk_category"]["value"] is None:
        votes = Counter()
        for text in pages:
            votes.update(m.group(1).upper() for m in re.finditer(r"\bCategory\s+([ABC])\b", text))
            votes.update(f"I-{m.group(1)}" for m in re.finditer(r"\bI-([123])\b", text))
        if votes:
            (best, n), *others = votes.most_common(2)
            if not others or others[0][1] < n:
                put("risk_category", best, None)
    return out


def _money(found):
    return None if not found or found[0] is None else {"amount": found[0], "currency": found[1]}
