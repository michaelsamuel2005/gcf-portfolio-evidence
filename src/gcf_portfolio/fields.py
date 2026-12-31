"""Part C: the fields that are read from each funding proposal, and how a value is compared with the published one.

A field has a name, a kind, a description that is given to the model word for word, and search terms that are used
to find the pages most likely to state it. ``published`` takes the value GCF publishes for a project from the tidy
tables of Part A, and ``compare`` says whether an extracted value agrees with it.

"Agrees" is a rule per kind of field, written down here once:

* choices (sector, theme, size, safeguards category): the same choice after normalising the wording
* countries and result areas: exactly the same set
* title and entity: at least 90% alike after dropping case, accents and punctuation (entity: or the same short name)
* GCF funding: the same currency and an amount within 0.5%
* beneficiaries and emissions: a number within 5%, because documents often give them rounded
"""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

import pandas as pd

MONEY_TOLERANCE = 0.005
COUNT_TOLERANCE = 0.05
AREAS = ["Energy generation and access", "Transport", "Buildings, cities, industries, and appliances",
         "Forest and land use", "Livelihoods of people and communities", "Health, food, and water security",
         "Infrastructure and built environment", "Ecosystems and ecosystem services"]
AREA_WORDS = {"energy": AREAS[0], "transport": AREAS[1], "buildings": AREAS[2], "forest": AREAS[3],
              "vulnerable": AREAS[4], "livelihoods": AREAS[4], "health": AREAS[5], "infrastructure": AREAS[6],
              "ecosystem": AREAS[7]}
RISKS = ["A", "B", "C", "I-1", "I-2", "I-3"]
COUNTRY_ALIASES = {"kyrgyz republic": "KGZ", "vietnam": "VNM", "laos": "LAO", "lao pdr": "LAO", "ivory coast": "CIV",
                   "cote divoire": "CIV", "micronesia": "FSM", "federated states of micronesia": "FSM",
                   "gambia": "GMB", "bahamas": "BHS", "philippines": "PHL", "niger": "NER", "tanzania": "TZA",
                   "bolivia": "BOL", "moldova": "MDA", "syria": "SYR", "congo": "COG", "drc": "COD",
                   "democratic republic of congo": "COD", "democratic republic of the congo": "COD",
                   "cabo verde": "CPV", "cape verde": "CPV", "swaziland": "SWZ", "eswatini": "SWZ",
                   "turkey": "TUR", "turkiye": "TUR", "st lucia": "LCA", "saint lucia": "LCA",
                   "st kitts and nevis": "KNA", "st vincent and the grenadines": "VCT", "timor leste": "TLS",
                   "east timor": "TLS", "marshall islands": "MHL", "republic of the marshall islands": "MHL",
                   "sao tome and principe": "STP", "guinea bissau": "GNB", "north macedonia": "MKD"}


@dataclass(frozen=True)
class Field:
    name: str
    kind: str                 # text, choice, list, amount or number
    ask: str                  # what the model is asked for
    terms: tuple              # (search term, weight) pairs for finding the pages that state it
    choices: tuple = ()


FIELDS = [
    Field("title", "text", "The title of the project or programme.",
          (("project / programme title", 3), ("programme title", 2), ("project title", 2))),
    Field("entity", "text", "The accredited entity that submitted the proposal (name, with its short name if given).",
          (("accredited entity", 3),)),
    Field("countries", "list", "Every country in which the project or programme takes place, as a list of country "
          "names. If the cover says \"multiple countries\", take the list from inside the document.",
          (("country (ies)", 3), ("country/ies", 3), ("countries", 1), ("target countries", 2))),
    Field("sector", "choice", "Whether the proposal is marked public sector or private sector.",
          (("public or private", 3), ("private sector", 1), ("public sector", 1)), ("Public", "Private")),
    Field("theme", "choice", "The focus of the proposal: Mitigation, Adaptation or Cross-cutting (both). Where the "
          "form has no such box, use the result areas that are ticked: only mitigation areas means Mitigation, "
          "only adaptation areas means Adaptation, both means Cross-cutting.",
          (("mitigation / adaptation focus", 3), ("result area", 2), ("results areas", 2), ("cross-cutting", 1)),
          ("Adaptation", "Mitigation", "Cross-cutting")),
    Field("size", "choice", "The project size category that is ticked or stated: Micro, Small, Medium or Large.",
          (("project size", 3), ("size category", 3), ("micro", 1)), ("Micro", "Small", "Medium", "Large")),
    Field("risk_category", "choice", "The environmental and social safeguards (ESS) risk category of the proposal: "
          "A, B, C, I-1, I-2 or I-3.",
          (("ess category", 3), ("environmental and social risk category", 3), ("category c or i-3", 3),
           ("risk category", 2), ("category b", 1), ("category a", 1), ("i-2", 1), ("i-1", 1), ("i-3", 1)),
          tuple(RISKS)),
    Field("result_areas", "list", "The GCF result areas that are ticked or have a share above zero. Use these "
          "names: " + "; ".join(AREAS) + ".",
          (("result area", 3), ("results areas", 3), ("most vulnerable people", 2), ("energy generation", 1),
           ("ecosystem", 1))),
    Field("gcf_funding", "amount", "The total GCF funding requested: the amount as a plain number in full units "
          "(40 million is 40000000) and its currency code (USD or EUR).",
          (("total gcf funding", 3), ("gcf funding requested", 3), ("requested gcf amount", 3),
           ("gcf financing", 1), ("total requested", 1))),
    Field("direct_beneficiaries", "number", "The expected number of direct beneficiaries (people), as a plain "
          "number. Null if the proposal gives none.",
          (("direct beneficiaries", 3), ("direct and indirect beneficiaries", 3), ("direct:", 2),
           ("beneficiaries", 1))),
    Field("lifetime_co2_t", "number", "The expected lifetime emission reduction in tonnes of CO2 equivalent, as a "
          "plain number in tonnes (6.25 million tonnes is 6250000). Null for a proposal without mitigation.",
          (("tonnes of carbon dioxide equivalent", 3), ("expected mitigation", 3), ("tco2", 2), ("co2e", 2),
           ("lifetime", 1))),
]
BY_NAME = {field.name: field for field in FIELDS}
NAMES = [field.name for field in FIELDS]


# ------------------------------------------------------------------------------------------- normalising

def plain(text) -> str:
    """Lower case, no accents, letters and digits only, single spaces."""
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(c for c in text if not unicodedata.combining(c)).lower().replace("&", " and ")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", text)).strip()


def squeeze(text) -> str:
    """Letters and digits only: for finding a quote on a page whatever the spacing and line breaks."""
    return re.sub(r"[^a-z0-9]+", "", plain(text))


def choice(value, choices):
    """The choice a text means, or None."""
    if value is None:
        return None
    text = plain(value)
    if not text:
        return None
    for option in choices:
        if plain(option) == text:
            return option
    words = set(text.split())
    if set(choices) == set(RISKS):
        match = re.search(r"\b(?:category\s+)?(i\s?[123]|intermediation\s+[123]|[abc])\b", text)
        if not match:
            return None
        token = match.group(1).replace(" ", "")
        return f"I-{token[-1]}" if token[0] == "i" else token.upper()
    if "cross" in words or ("mitigation" in words and "adaptation" in words):
        return "Cross-cutting" if "Cross-cutting" in choices else None
    found = [option for option in choices if plain(option) in words]
    return found[0] if len(found) == 1 else None


def number(value):
    """A number from text such as '1.3mn', '5.71 million', '105,000' or 'USD 40 million'. None if there is none."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return None if isinstance(value, float) and math.isnan(value) else float(value)
    match = re.search(r"(\d[\d,]*\.?\d*)\s*(billion|bn|million|mn|mio|m\b|thousand|k\b)?", str(value).lower())
    if not match:
        return None
    digits = match.group(1).replace(",", "")
    try:
        amount = float(digits)
    except ValueError:
        return None
    scale = {"billion": 1e9, "bn": 1e9, "million": 1e6, "mn": 1e6, "mio": 1e6, "m": 1e6, "thousand": 1e3,
             "k": 1e3}.get(match.group(2) or "", 1.0)
    return amount * scale


def currency(value):
    text = str(value or "").upper()
    if "EUR" in text or "\u20ac" in text:          # also "Euros"
        return "EUR"
    if "USD" in text or "US$" in text or "$" in text:
        return "USD"
    return None


def area(value):
    """The GCF result area a label means, or None."""
    text = plain(value)
    for word, name in AREA_WORDS.items():
        if word in text:
            return name
    return None


def country_codes(names, lookup: dict) -> frozenset:
    """Three-letter codes for a list of country names; a name that is not recognised is kept as written."""
    out = set()
    for name in names or []:
        key = plain(re.sub(r"\([^)]*\)", " ", str(name)))
        key = re.sub(r"^(the|republic of|kingdom of|federal democratic republic of|united republic of) ", "", key)
        key = re.sub(r" the$", "", key).strip()
        if key:
            out.add(lookup.get(key) or COUNTRY_ALIASES.get(key) or f"?{key}")
    return frozenset(out)


def country_lookup(tables: dict) -> dict:
    """Country name -> three-letter code, from the country list and the project records of the download."""
    lookup = dict(COUNTRY_ALIASES)
    for name in ("countries", "project_countries"):
        frame = tables.get(name)
        if frame is None:
            continue
        for country, iso3 in zip(frame["country"], frame["iso3"]):
            if pd.notna(country) and pd.notna(iso3):
                key = plain(re.sub(r"\([^)]*\)", " ", str(country)))
                lookup.setdefault(key, str(iso3))
                lookup.setdefault(re.sub(r"^the | the$", "", key).strip(), str(iso3))
    return lookup


def normalise(name: str, value, lookup: dict = None):
    """An extracted value in the form in which it is compared and counted."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    field = BY_NAME[name]
    if field.kind == "choice":
        return choice(value, field.choices)
    if name == "countries":
        names = value if isinstance(value, (list, tuple, set, frozenset)) else re.split(r"[;,]| and ", str(value))
        codes = country_codes([n for n in names if str(n).strip()], lookup or {})
        return codes or None
    if name == "result_areas":
        labels = value if isinstance(value, (list, tuple, set, frozenset)) else re.split(r";", str(value))
        areas = frozenset(a for a in (area(label) for label in labels) if a)
        return areas or None
    if field.kind == "amount":
        if isinstance(value, dict):
            amount, code = number(value.get("amount")), currency(value.get("currency"))
        else:
            amount, code = number(value), currency(value)
        return None if amount is None or amount <= 0 else (round(amount, 2), code)
    if field.kind == "number":
        amount = number(value)
        return None if amount is None or amount <= 0 else round(amount, 2)
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


# ------------------------------------------------------------------------------------------- published values

def published(tables: dict, ref: str) -> dict:
    """What GCF publishes for one project, field by field, in the normalised form. None where it publishes none."""
    summary = tables["project_summary"]
    row = summary[summary["ref"] == ref].iloc[0]
    entities = tables["project_entities"]
    entity = entities[entities["ref"] == ref].iloc[0]
    countries = tables["project_countries"]
    lines = tables["funding_lines"]
    lines = lines[(lines["ref"] == ref) & (lines["source"] == "GCF")
                  & ~lines["repeats_earlier_line"].fillna(False).astype(bool)]
    areas = tables["result_areas"]
    areas = areas[(areas["ref"] == ref) & (areas["value_pct"].fillna(0) > 0)]

    def positive(value):
        return None if pd.isna(value) or float(value) <= 0 else float(value)

    by_currency = {str(code): float(total) for code, total in lines.groupby("currency")["budget"].sum().items()}
    return {"title": str(row["project_name"]),
            "entity": (str(entity["entity_name"]), str(entity["entity_acronym"])),
            "countries": frozenset(countries.loc[countries["ref"] == ref, "iso3"].dropna().astype(str)),
            "sector": str(row["sector"]), "theme": str(row["theme"]), "size": str(row["size"]),
            "risk_category": choice(row["risk_category"], tuple(RISKS)),
            "result_areas": frozenset(areas["area"].astype(str)) or None,
            "gcf_funding": {"by_currency": by_currency, "usd_equivalent": positive(row["gcf_funding"])},
            "direct_beneficiaries": positive(row["direct_beneficiaries"]),
            "lifetime_co2_t": positive(row["lifetime_co2_t"])}


# ------------------------------------------------------------------------------------------------ comparing

def _close(a: float, b: float, tolerance: float) -> bool:
    return abs(a - b) <= tolerance * max(abs(a), abs(b))


def _same_words(a: str, b: str, threshold: float = 0.9) -> bool:
    a, b = plain(a), plain(b)
    return bool(a) and bool(b) and (a == b or SequenceMatcher(None, a, b).ratio() >= threshold)


def agrees(name: str, value, expected) -> bool:
    """Does a normalised extracted value agree with the published one? Both must be present."""
    if name == "title":
        return _same_words(value, expected)
    if name == "entity":
        full, short = expected
        words = plain(value).split()
        return _same_words(re.sub(r"\([^)]*\)", " ", value), full) or plain(short) in words \
            or plain(full) in plain(value)
    if name == "gcf_funding":
        amount, code = value
        if code in expected["by_currency"]:
            return _close(amount, expected["by_currency"][code], MONEY_TOLERANCE)
        if code in (None, "USD") and expected["usd_equivalent"] and set(expected["by_currency"]) <= {"USD"}:
            return _close(amount, expected["usd_equivalent"], MONEY_TOLERANCE)
        return False
    if BY_NAME[name].kind == "number":
        return _close(value, expected, COUNT_TOLERANCE)
    return value == expected


def outcome(name: str, value, expected) -> str:
    """One of: agrees, differs, missing (published but not extracted), extra (extracted but not published),
    both none."""
    nothing_published = expected is None or (name == "gcf_funding" and not expected["by_currency"]
                                             and not expected["usd_equivalent"])
    if value is None:
        return "both none" if nothing_published else "missing"
    if nothing_published:
        return "extra"
    return "agrees" if agrees(name, value, expected) else "differs"


def show(name: str, value) -> str:
    """A normalised value as text for a table."""
    if value is None:
        return ""
    if name == "gcf_funding":
        if isinstance(value, dict):
            parts = [f"{code} {amount:,.0f}" for code, amount in sorted(value["by_currency"].items())]
            return "; ".join(parts) or (f"USD {value['usd_equivalent']:,.0f}" if value["usd_equivalent"] else "")
        return f"{value[1] or '?'} {value[0]:,.0f}"
    if name == "entity" and isinstance(value, tuple):
        return f"{value[0]} ({value[1]})"
    if isinstance(value, frozenset):
        return "; ".join(sorted(value))
    if isinstance(value, float):
        return f"{value:,.0f}"
    return str(value)
