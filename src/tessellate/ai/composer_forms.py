"""A form, table or board asked for in words (L-chat-2239): the spec, which `ai/forms.py` checks and draws."""

from __future__ import annotations

import re

TABLE_ROWS = 3
MAX_FIELDS = 40  # `forms.check`'s ceiling

_ASKED = re.compile(
    r"^(?:(?:can|could|would) you |please )?(?:make|create|build|give|draft)(?: me)? (?:an? )?(?:(?:quick|small|simple|short) )?"
    r"(?P<kind>form|table|board)(?: (?:for|to) (?P<topic>[^:]+?))?"
    r"(?:(?: with| of|:)(?: the)?(?: (?:columns?|fields?|items?))?:? (?P<list>[^?]+?))?(?:,? please)?[.!]*$",
    re.I,
)
_KIND_OF = (
    ("date", r"\b(?:date|day|when|due)\b"),
    ("time", r"\btime\b"),
    ("long_text", r"\b(?:notes?|details?|description|comments?)\b"),
    ("number", r"\b(?:cost|price|amount|number|count|weight|reps|sets|distance|minutes|hours|quantity|qty)\b"),
    ("checkbox", r"\b(?:done|paid|confirmed)\b"),
)


def _type_of(label: str) -> str:
    return next((kind for kind, pattern in _KIND_OF if re.search(pattern, label, re.I)), "text")


def asked(question: str) -> dict | None:
    """The spec "make me a form for ..." names, or None. A form may name only its
    subject; the others need their items or columns, or they stay an ordinary ask."""
    found = _ASKED.match(" ".join((question or "").split()))
    if not found:
        return None
    what, topic, listed = found["kind"].lower(), re.sub(r"^(?:a|an|the|my) ", "", found["topic"] or "", flags=re.I), found["list"] or ""
    parts = re.split(r"[,;]| and " if re.search(r"[,;]", listed) else r" and ", listed)
    #: "a table of my reminders" is the reminders', so a table or board says its columns; a list is the checklist act's.
    if what != "form" and "column" not in question.lower():
        return None
    names = [p[0].upper() + p[1:] for p in (" ".join(x.split())[:120].removeprefix("and ") for x in parts) if p]
    if not names and what == "form" and topic:
        names = ["What", "Date", "Notes"]
    if not names:
        return None
    if what == "board":
        fields = [{"type": "long_text", "label": n, "help": "One card a line"} for n in names]
    elif what == "table":
        fields = [{"type": _type_of(n), "label": n, "group": f"Row {row + 1}"} for row in range(TABLE_ROWS) for n in names]
    else:
        fields = [{"type": _type_of(n), "label": n} for n in names]
    title = topic[0].upper() + topic[1:] if topic else what.title()
    fields = [{**f, "name": f"f{i}"} for i, f in enumerate(fields[:MAX_FIELDS])]
    return {"kind": "record" if what == "form" else what, "title": title, "submit": "Save as a note", "fields": fields}
