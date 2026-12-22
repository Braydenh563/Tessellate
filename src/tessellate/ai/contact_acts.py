"""Acts on the contacts (L-chat-1908): add a contact, log a call, a meeting or a message against one, and give or
take off a nickname ("call Genevieve Gen", w-nicknames-1222; `ai/nickname_words.py` reads it). One sentence is one
card that waits for Confirm, over the `edit_contacts` tool; its Undo is the tool's own, so the composer and a model
are one write. The reader finds the sentence, the planner resolves the contact's name (a private contact is never
touched). Nothing here writes. `commands.py` lends its card helpers (`_parity_helpers`)."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.core.request_words import ACT_LEAD
from tessellate.repo.contacts import DETAIL_KINDS
from tessellate.ai import nickname_words

INTENTS = frozenset({"contact_add", "contact_log", "contact_nickname", "contact_unnickname"})

_ADD = re.compile(rf"{ACT_LEAD}(?:add|make|create|save|new)\s+(?:me\s+)?(?:a\s+|the\s+)?(?:new\s+)?contact(?:\s+(?:called|named|for))?[\s:]+(?P<rest>.+)$", re.I)
_LOG = re.compile(rf"{ACT_LEAD}(?:log|record|note down|add)\s+(?:a\s+|an\s+|my\s+)?(?P<kind>call|meeting|message|chat|email|visit|text)\s+(?:with|to|from)\s+(?P<rest>.+)$", re.I)
_DETAIL = re.compile(r"[,;]\s*(?P<k>phone|email|address|link)(?:\s+(?:number|is))?\s*:?\s*(?P<v>[^,;]+)", re.I)


def _clean(text: str) -> str:
    return " ".join(text.split()).strip(" .!?\"'“”‘’")


def read(text: str) -> dict | None:
    """The contact act `text` is, or None."""
    if found := _LOG.match(text):
        who, _, said = found.group("rest").partition(":")
        if not said:
            who, _, said = found.group("rest").partition(",")
        who, said = _clean(who), _clean(said)
        if not who or not said:
            return None
        return {"intent": "contact_log", "contact": who, "text": f"{found.group('kind').capitalize()}: {said}", "about": who}
    if found := _ADD.match(text):
        rest = found.group("rest")
        details = {m.group("k").lower(): _clean(m.group("v")) for m in _DETAIL.finditer("," + rest if not rest.startswith(",") else rest)}
        name = _clean(re.split(r"[,;]", rest, maxsplit=1)[0])
        return {"intent": "contact_add", "name": name, "details": details, "about": name} if name else None
    return nickname_words.read(text)


def words() -> frozenset[str]:
    """The words of these acts' own phrases, for a real word one slip from one (as `chat_acts.words`)."""
    from tessellate.ai import act_registry

    return frozenset(w for a in act_registry.ACTS.values() if a.intent in INTENTS for w in re.findall(r"[a-z]{4,}", f"{a.verb} {a.label} {a.example}".lower()))


def _plan_nickname(session: Session, parsed: dict, c: dict) -> dict:
    """The card for a nickname set or taken off; a name somebody has already is asked about on it."""
    from tessellate.ai.tools._common import ToolError
    from tessellate.ai.tools.tool_contacts import nickname_of

    name, setting = parsed["name"], parsed["intent"] == "contact_nickname"
    try:
        who, asked = nickname_of(session, parsed["contact"], name, setting)
    except ToolError as exc:
        return {"line": f"{str(exc).rstrip('.')}."}
    label = f"Also call {who[:48]} “{name}”" if setting else f"Stop calling {who[:48]} “{name}”"
    arguments = {"action": "nickname" if setting else "unnickname", "contact": parsed["contact"], "name": name, **({"anyway": True} if asked else {})}
    return {"line": f"{asked} {c['confirm'](label)}".strip(), "card": c["card"](label, [{"name": "edit_contacts", "arguments": arguments}])}


def plan(session: Session, parsed: dict, c: dict) -> dict:
    """The line and card for one of `INTENTS`. `c` is `commands`' lending (`commands._parity_helpers`)."""
    from tessellate.ai.tools._common import ToolError
    from tessellate.ai.tools.tool_contacts import find

    if parsed["intent"] in ("contact_nickname", "contact_unnickname"):
        return _plan_nickname(session, parsed, c)
    if parsed["intent"] == "contact_add":
        name = parsed["name"][:60]
        extra = {k: v for k, v in parsed["details"].items() if k in DETAIL_KINDS and v}
        label = f"Add the contact “{name}”" + (f" ({', '.join(extra.values())})" if extra else "")
        step = [{"name": "edit_contacts", "arguments": {"action": "add", "name": parsed["name"], **extra}}]
        return {"line": c["confirm"](label), "card": c["card"](label, step)}
    try:
        who = find(session, parsed["contact"])
    except ToolError as exc:
        return {"line": f"{exc}."}
    label = f"Log with {who['name'][:48]}: {c['clip'](parsed['text'], 60) if callable(c.get('clip')) else parsed['text'][:60]}"
    step = [{"name": "edit_contacts", "arguments": {"action": "log", "contact": who["name"], "text": parsed["text"]}}]
    return {"line": c["confirm"](label), "card": c["card"](label, step)}
