"""Part C: extraction with a language model, with evidence for every value.

For one document the model is given the chosen pages, each marked with its page number, and a list of fields. For
every field it must answer with a value, the page it read it on and a short quote copied from that page, or with
null if the pages do not state it. The quote is then looked up on the cited page by code: a value whose quote is
not on that page is counted as not grounded.

Every answer of the model is kept as a file, so the scores can be worked out again without the model, and a run
that was interrupted continues where it stopped.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import fields, llm
from .retrieve import select

PROMPT_VERSION = "2026-12-30.1"
SETTINGS = {"temperature": 0, "seed": 20261230, "max_tokens": 1800, "response_format": {"type": "json_object"}}
SYSTEM = (
    "You read pages of a funding proposal approved by the Green Climate Fund and report facts from it. "
    "Use only the pages you are given. Each page starts with a line such as [page 12]. "
    "For every field answer with three things: \"value\", \"page\" (the number of the page where you read it) and "
    "\"quote\" (at most 25 words copied exactly from that page, containing the value). "
    "If the pages do not state a field, give null for its value, page and quote. Do not calculate, convert or "
    "guess. A ticked box is shown as \u2612 and an empty box as \u2610. "
    "Answer with one JSON object of the form {\"fields\": {\"<name>\": {\"value\": ..., \"page\": ..., "
    "\"quote\": ...}, ...}} and nothing else.")


def field_list() -> str:
    lines = []
    for field in fields.FIELDS:
        kind = {"list": "a list of strings", "amount": "an object {\"amount\": number, \"currency\": \"USD\"}",
                "number": "a number", "choice": "one of: " + ", ".join(field.choices)}.get(field.kind, "a string")
        lines.append(f"- {field.name} ({kind}): {field.ask}")
    return "\n".join(lines)


def messages(pages: list, positions: list) -> list:
    """The request for one document: the instructions, the fields and the chosen pages with their numbers."""
    shown = "\n\n".join(f"[page {position + 1}]\n{pages[position].strip()}" for position in positions)
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Fields:\n{field_list()}\n\nPages:\n\n{shown}"}]


def parse(text: str) -> dict:
    """The model's answer as field -> {"value", "page", "quote"}. Anything unreadable becomes empty values."""
    empty = {name: {"value": None, "page": None, "quote": None} for name in fields.NAMES}
    match = re.search(r"\{.*\}", text or "", flags=re.DOTALL)
    if not match:
        return empty
    try:
        payload = json.loads(match.group(0))
    except ValueError:
        return empty
    answers = payload.get("fields") if isinstance(payload, dict) and isinstance(payload.get("fields"), dict) else payload
    if not isinstance(answers, dict):
        return empty
    for name in fields.NAMES:
        item = answers.get(name)
        if isinstance(item, dict):
            page = item.get("page")
            empty[name] = {"value": item.get("value"), "quote": item.get("quote") if isinstance(item.get("quote"), str) else None,
                           "page": int(page) if isinstance(page, (int, float)) and not isinstance(page, bool) else None}
        elif item is not None:
            empty[name]["value"] = item
    return empty


def grounded(item: dict, pages: list, positions: list):
    """True if the quote is on the cited page among the pages that were sent, False if it is not, None if no
    value was given."""
    if item.get("value") is None:
        return None
    quote, page = fields.squeeze(item.get("quote") or ""), item.get("page")
    if len(quote) < 4 or page is None or (page - 1) not in positions:
        return False
    return quote in fields.squeeze(pages[page - 1])


def readable(text: str) -> bool:
    """False if the answer is not a JSON object, for example because it ran on until the length limit."""
    try:
        return isinstance(json.loads(text or ""), dict)
    except ValueError:
        return False


def quote_check(item: dict, pages: list, positions: list):
    """What became of a quote: "exact" (on the cited page word for word), "shortened" (the model left words out with
    an ellipsis and every remaining piece is on the cited page), "not found", "no quote", or None without a value."""
    if item.get("value") is None:
        return None
    if grounded(item, pages, positions):
        return "exact"
    quote, page = item.get("quote") or "", item.get("page")
    if len(fields.squeeze(quote)) < 4:
        return "no quote"
    pieces = [fields.squeeze(piece) for piece in re.split(r"\.\.\.|\u2026", quote)]
    if len(pieces) > 1 and page is not None and (page - 1) in positions:
        text = fields.squeeze(pages[page - 1])
        if all(piece in text for piece in pieces):
            return "shortened"
    return "not found"


def saved_path(folder: Path, way: str, run: int, ref: str) -> Path:
    return Path(folder) / way / f"run{run}" / f"{ref}.json"


def run_document(client, ref: str, pages: list, way: str, run: int, folder: Path) -> dict:
    """Ask the model about one document, or read the kept answer of an earlier identical request."""
    path = saved_path(folder, way, run, ref)
    positions = select(pages, way)
    if path.is_file():
        kept = json.loads(path.read_text(encoding="utf-8"))
        if kept.get("prompt_version") == PROMPT_VERSION and kept.get("pages") == [p + 1 for p in positions]:
            return kept
    response = client.chat(messages(pages, positions), **SETTINGS)
    record = {"ref": ref, "way": way, "run": run, "prompt_version": PROMPT_VERSION,
              "pages": [p + 1 for p in positions], "model": str(response.get("model") or client.model),
              "fingerprint": response.get("system_fingerprint"), "usage": response.get("usage") or {},
              "settings_refused": list(client.dropped), "text": llm.answer_text(response)}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    return record


def read_record(record: dict, pages: list) -> dict:
    """A kept answer as field -> {"value", "page", "quote", "grounded"}."""
    positions = [page - 1 for page in record["pages"]]
    answers = parse(record.get("text", ""))
    for item in answers.values():
        item["grounded"] = grounded(item, pages, positions)
        item["quote_check"] = quote_check(item, pages, positions)
    return answers


def smoke(client) -> str:
    """One tiny request, to learn before a long run whether the address, the deployment and the key work."""
    response = client.chat([{"role": "system", "content": "Answer with a JSON object."},
                            {"role": "user", "content": "Return {\"ok\": true} and nothing else."}],
                           **{**SETTINGS, "max_tokens": 20})
    text = llm.answer_text(response)
    if "ok" not in text.lower():
        raise llm.ModelError("the model answered, but not with the JSON that was asked for")
    return str(response.get("model") or client.model)
