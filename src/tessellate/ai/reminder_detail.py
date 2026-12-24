"""The detail a reminder can carry beyond its words (L-general-750, 751): a description, a place, the people, and how important it is.

One reader for the composer, so a sentence says the same fields a model passes to `set_reminder` (parity, both ways):
    "call the dentist tomorrow 9am with Sam and Priya; location: Main street clinic; description: bring the form"
    "pay rent friday, mark it critical"
Only the words that say a field outright are taken, plus a capitalised place after "at" or "in" (L-chat-872).
"""

from __future__ import annotations

import json
import re

IMPORTANCE = ("normal", "important", "critical")

#: The value is everything up to the next ";" and is stripped in code: a lazy value with a trailing `\s*`
#: (the old shape) backtracked over a run of tabs once per start (CodeQL polynomial regex). A leading
#: run is bounded at 20: the scanner reads a lookbehind as no anchor, so `\s*` there still looked unbounded.
_FIELD = re.compile(r"(?:^|(?<=[;,.]))\s{0,20}(location|place|description|notes?)\s*:([^;]*)", re.I)
_IMPORTANT = re.compile(
    r"(?:[,;]\s{0,20}|(?<!\s)\s{0,20})\b(?:(?:mark(?:ed)?|make|set)(?: it| this)?(?: as| to)? |importance:? ?)(important|critical)\b"
    r"|(?:[,;]\s{0,20}|(?<!\s)\s{0,20})\b(important|critical) importance\b",
    re.I,
)
_NAME = r"[A-Z][a-z]+(?:\s[A-Z][a-z]+)?"
#: "with Name" is a person only after a word that says people meet (L-chat-1560): "fix the bug with Docker" names a tool.
_MEETS = re.compile(
    r"\b(?:call|ring|phone|meet\w*|lunch|dinner|breakfast|brunch|coffee|drinks?|appointment|catch(?:ing)? up|chat|talk|sync|"
    r"interview|visit|see|date|walk|session|dentist|doctor|catch-up|stand-?up|1:1|one-to-one|party|dance|play|go|visit)\b",
    re.I,
)
_PEOPLE = re.compile(rf"\bwith ({_NAME}(?:(?:,\s*|\s+and\s+|,\s*and\s+){_NAME})*)")
#: Capitalised things that follow "with" and are not people ("fix the bug with Docker"): "with Name" reads a person only (L-chat-1109).
_NOT_PEOPLE = frozenset(
    """docker python git github gitlab excel word powerpoint outlook slack zoom teams jira linux windows mac android iphone ipad chrome
    firefox safari java javascript typescript react node ruby rust go kubernetes postgres mysql sqlite redis aws azure google
    microsoft apple amazon facebook instagram whatsapp notion figma photoshop""".split()
)


def _a_person(name: str) -> bool:
    return name.split()[0].lower() not in _NOT_PEOPLE


#: A place named without a cue (L-chat-872): "at Main Street Clinic", "in Leeds". Capitalised words only, so "at 9am",
#: "in March" and "at the pub" stay as they are; the words that are dates are refused in `_place`.
_PLACE = re.compile(r"\b(?:at|in) ([A-Z][\w'-]{0,30}(?: [A-Z][\w'-]{0,30}){0,3})(?![\w'-])")
_NOT_PLACE = frozenset(
    "january february march april may june july august september october november december monday tuesday wednesday thursday friday saturday sunday "
    "christmas easter halloween new today tomorrow tonight noon midnight the a an".split()
)


def _place(text: str) -> re.Match | None:
    """The first capitalised place after "at" or "in" whose first word is not a date word."""
    return next((m for m in _PLACE.finditer(text) if m.group(1).split()[0].lower() not in _NOT_PLACE), None)


def as_list(value) -> list[str]:  # noqa: ANN001
    """People as a clean list from a list or a "Sam, Priya" string, at most 20 names of 80 characters, a repeat (any case) dropped."""
    items = re.split(r",|\band\b", value) if isinstance(value, str) else (value or [])
    seen: dict[str, str] = {}
    for item in items:
        name = " ".join(str(item).split())[:80]
        if name:
            seen.setdefault(name.casefold(), name)
    return list(seen.values())[:20]


def people_out(raw) -> list[str]:  # noqa: ANN001
    """The stored JSON list of people as a list ("[]" while sealed or never set)."""
    try:
        return as_list(json.loads(raw or "[]"))
    except (TypeError, ValueError):
        return []


def stored(found: dict) -> dict:
    """The columns for what a reader or a tool call said: only what was said, in the shape the model stores."""
    out: dict = {}
    if found.get("description"):
        out["description"] = str(found["description"]).strip()[:2000]
    if found.get("location"):
        out["location"] = str(found["location"]).strip()[:200]
    if found.get("people"):
        out["people"] = json.dumps(as_list(found["people"]))
    if found.get("importance"):
        out["importance"] = importance_of(found["importance"])
    return out


def importance_of(value) -> str:  # noqa: ANN001
    said = str(value or "normal").strip().lower()
    return said if said in IMPORTANCE else "normal"


def split(text: str) -> tuple[str, dict]:
    """`text` with the detail it says cut out, and that detail as {"description", "location", "people", "importance"} (only what was said)."""
    found: dict = {}
    for match in list(_FIELD.finditer(text)):
        key = "location" if match.group(1).lower() in ("location", "place") else "description"
        if not match.group(2).strip():
            continue
        found[key] = match.group(2).strip()[:2000 if key == "description" else 200]
    text = _FIELD.sub("", text)
    if said := _IMPORTANT.search(text):
        found["importance"] = (said.group(1) or said.group(2)).lower()
        text = _IMPORTANT.sub("", text, count=1)
    who = _PEOPLE.search(text)
    if who and _MEETS.search(text[: who.start()]):
        names = as_list(who.group(1))
        if all(_a_person(n) for n in names):
            found["people"] = names
        text = _PEOPLE.sub("", text, count=1)
    if "location" not in found and (where := _place(text)):
        found["location"] = where.group(1)[:200]
        text = text[: where.start()] + text[where.end():]
    return re.sub(r"\s+", " ", text).strip(" ,;"), found


def clause(args: dict) -> str:
    """What a Confirm card says of the fields a reminder picked up: " with Sam, at Main street, marked critical" ("" when none)."""
    bits = [f"with {', '.join(as_list(args['people']))}" if as_list(args.get("people")) else "",
            f"at {str(args['location']).strip()}" if str(args.get("location") or "").strip() else "",
            f"marked {importance_of(args['importance'])}" if importance_of(args.get("importance")) != "normal" else ""]
    return f" ({', '.join(b for b in bits if b)})" if any(bits) else ""


def stored_edit(said: dict) -> dict:
    """An edit's columns: a field sent empty clears it, one not sent stays."""
    out = stored({k: v for k, v in said.items() if v})
    for key, empty in (("description", ""), ("location", ""), ("people", "[]")):
        if key in said and not said[key]:
            out[key] = empty
    return out


def said(parsed: dict) -> dict:
    """The detail a reading carries, as `set_reminder` arguments (the composer's side of the parity)."""
    return {key: parsed[key] for key in ("description", "location", "people", "importance") if parsed.get(key)}


def says(found: dict) -> str:
    """The detail a reminder picked up, said back for the Confirm card ("with Sam, at Main street clinic, marked important"); "" when none."""
    bits = []
    if found.get("people"):
        bits.append("with " + " and ".join(as_list(found["people"])))
    if found.get("location"):
        bits.append("at " + str(found["location"]).strip())
    if found.get("importance") and importance_of(found["importance"]) != "normal":
        bits.append("marked " + importance_of(found["importance"]))
    if found.get("description"):
        bits.append("note: " + str(found["description"]).strip()[:80])
    return ", ".join(bits)


def says_in_brackets(found: dict) -> str:
    """`says` as a bracketed tail for a card label, "" when nothing was picked up."""
    return f" ({said})" if (said := says(found)) else ""
