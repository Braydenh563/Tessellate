"""**The sentence a request that did not validate is answered with** (audit
1031 BK8).

FastAPI's validator names a field by its Python name and describes the fault
in pydantic's words ("String should have at most 200 characters"), so a bad
reminder time said "Check the due at and try again." and a too-long name
quoted the library. This turns one error into a sentence a person can act on:
the field by its label (`LABELS`, a name the screen uses where it differs
from the code's) and the limit in the message when the fault is a limit.

Every case not listed falls back to "Check the <label> and try again.", the
sentence the app used for all of them before, so a new validator is never
silent.
"""

from __future__ import annotations

import re


class Said(ValueError):
    """A validator's refusal written for the person, passed through as is.

    A plain ValueError may quote what was sent ("Unknown timezone 'x'"), so it
    keeps the generic sentence; one raised as `Said` names no input and is the
    answer itself (DC8: an unknown file type lists the valid ones)."""

#: Field name (the last part of the location) to the words the screen uses.
#: Only names that differ from the code's own spelling go here.
LABELS: dict[str, str] = {
    "start_ms": "start time",
    "end_ms": "end time",
    "new": "new tag name",
    "old": "tag name",
    "into": "tag name to merge into",
    #: `into` on a category merge is a category id, not a tag name (L-general-1121).
    "category_into": "category to merge into",
    "due_at": "due time",
    "remind_at": "reminder time",
    "starts_at": "start time",
    "ends_at": "end time",
    "entry_id": "note id",
    "content": "text",
    "category": "name",
    "q": "search",
    "up_to": "turn to stop at",
    #: The bench's body: "The models is missing." (L-general-150).
    "models": "model list",
    "session_idle_ttl_minutes": "idle sign-out time in minutes",
}


#: Preference keys named in the activity log: the words the Settings screen
#: uses ("Web search: on", not "web_search_enabled=True"; L-general-139).
PREFERENCE_LABELS: dict[str, str] = {
    "web_search_enabled": "Web search",
    "web_store_enabled": "Keeping web pages",
    "web_browser_reads": "Browser-like web reads",
    "power_animations_battery": "Low power switches",
    "quick_capture_hotkey": "Capture hotkey",
    "quick_capture_hotkey_on": "Capture hotkey on or off",
    "power_animations_mains": "Low power switches",
    "power_art_battery": "Low power switches",
    "power_art_mains": "Low power switches",
    "power_jobs_battery": "Low power switches",
    "power_jobs_mains": "Low power switches",
    "power_warmup_battery": "Low power switches",
    "power_warmup_mains": "Low power switches",
    "web_search_expand": "Wider web searches",
    "mcp_writes_enabled": "Writes from other apps",
    "update_check_enabled": "Update checks",
    "auto_update_enabled": "Automatic updates",
    "tools_enabled": "Atlas tools",
    "profile_enabled": "Profile",
    "autonomous_tasks_enabled": "Background librarian",
    "small_model_mode": "Small model mode",
    "auto_tag_enabled": "Automatic tags",
    "auto_link_enabled": "Automatic links",
    "auto_dedupe_enabled": "Duplicate finding",
    "auto_stale_review_enabled": "Stale note review",
    "learned_audit_enabled": "Learned facts review",
    "auto_capture_enabled": "Automatic capture",
    "smart_model_routing_enabled": "Smart model choice",
    "search_rerank_enabled": "Re-rank search results",
}


def preference_label(key: str) -> str:
    """A preference key as the words Settings uses (sentence case)."""
    text = PREFERENCE_LABELS.get(key) or key.removesuffix("_enabled").replace("_", " ")
    return text[:1].upper() + text[1:]


def preference_value(value: object) -> str:
    """A stored value as a person says it: on and off for a switch."""
    if isinstance(value, bool):
        return "on" if value else "off"
    return str(value)


def label(field: str) -> str:
    """The words for the last part of a field location."""
    parts = field.split(".")
    last = parts[-1]
    if last.isdigit() and len(parts) > 1:
        # A list item's place is its number, not the noun ("Check the 1": deep audit N-10).
        return f"{label(parts[-2])} (number {int(last) + 1})"
    return LABELS.get(last) or last.replace("_", " ")


def _count(n: object) -> str:
    return f"{n:,}" if isinstance(n, int) else str(n)


def _bound(kind: str, ctx: dict) -> str | None:
    """A numeric bound as "must be 0 or more"; `kind` is pydantic's type."""
    edge = {
        "greater_than_equal": ("ge", "{} or more"),
        "less_than_equal": ("le", "{} or less"),
        "greater_than": ("gt", "more than {}"),
        "less_than": ("lt", "less than {}"),
    }.get(kind)
    if edge is None or edge[0] not in ctx:
        return None
    return "must be " + edge[1].format(_count(ctx[edge[0]]))


def _length(kind: str, name: str, ctx: dict) -> str | None:
    """The four length errors, for a string or a list; None for any other kind."""
    if kind == "string_too_short" and ctx.get("min_length", 2) <= 1 and "min_length" in ctx:
        return f"The {name} can't be empty."
    rules = {
        "string_too_long": ("max_length", "The {name} can be at most {n} characters."),
        "string_too_short": ("min_length", "The {name} needs at least {n} characters."),
        "too_long": ("max_length", "The {name} can hold at most {n} items."),
        "too_short": ("min_length", "The {name} needs at least {n} items."),
    }
    rule = rules.get(kind)
    if rule is None or rule[0] not in ctx:
        return None
    return rule[1].format(name=name, n=_count(ctx[rule[0]]))


#: Error types with a fixed sentence, `{name}` filled in.
_PLAIN = {
    "missing": "The {name} is missing.",
    "int_parsing": "The {name} must be a whole number.",
    "int_from_float": "The {name} must be a whole number.",
    "int_type": "The {name} must be a whole number.",
}


def sentence(kind: str, field: str, ctx: dict | None = None) -> str:
    """One validation error as a sentence; `kind` is pydantic's error type."""
    ctx = ctx or {}
    if kind == "value_error" and isinstance(ctx.get("error"), Said):
        return str(ctx["error"])
    name = label(field)
    text = _length(kind, name, ctx)
    if text:
        return text
    if kind == "missing" and re.search(r"[^s]s$", name):
        #: A plural field takes "are" (L-general-150): "The tags are missing."
        return f"The {name} are missing."
    if kind in _PLAIN:
        return _PLAIN[kind].format(name=name)
    if kind.startswith(("datetime_", "date_", "time_")) and "parsing" in kind:
        return f"The {name} isn't a date or time that can be read."
    bound = _bound(kind, ctx)
    if bound:
        return f"{name[:1].upper() + name[1:]} {bound}."
    return f"Check the {name} and try again."


def describe(errors: list[dict], path: str = "") -> tuple[str, list[dict]]:
    """The one `detail` sentence and the `fields` list for a list of pydantic
    errors. The input a caller sent is never read, so it is never echoed."""
    fields = []
    for error in errors:
        loc = [str(part) for part in error.get("loc", ()) if part not in ("body", "query", "path")]
        field = ".".join(loc)
        ctx = error.get("ctx") or {}
        if field or (error.get("type") == "value_error" and isinstance(ctx.get("error"), Said)):
            said = "category_into" if field == "into" and "/categories/" in path else field
            text = sentence(str(error.get("type", "")), said, ctx)
        else:
            text = "That was not accepted. Check what you entered and try again."
        #: A fault inside a list item names the list and the item (L-chat-786: "The question is missing."
        #: for `history[0]` read as though the top-level question were gone).
        if len(loc) >= 3 and loc[-2].isdigit():
            text = f"In {label('.'.join(loc[:-2]))}, item {int(loc[-2]) + 1}: {text[:1].lower() + text[1:]}"
        fields.append({"field": field, "message": text})
    if not fields:
        return "That was not accepted. Check what you entered and try again.", fields
    return fields[0]["message"], fields
