"""A new time for the reminder card that waits (L-chat-1907): "make it Saturday", "actually 6pm".

The card is not edited: the old one is turned down and a new one is drawn, so what a
yes runs is still exactly what the person was shown (`ai/consent.py`). Only a
one-step reminder card takes a new time; every other reply is read as it was.
"""

from __future__ import annotations

import re
from datetime import datetime

from tessellate.ai import commands, commands_reminders, consent_store, recognise
from tessellate.core.lazyre import lazy_compile

_CUE = r"(?:no|nope|actually|ok|okay|oh|wait|sorry|please)\b,?\s*"
#: What is said around the new time. A cue or the time alone: "yes, but 6pm" is not read here.
_SAID = lazy_compile(
    rf"^\s*(?:{_CUE})*(?:(?:make|change|move|set) (?:it|that)\s+(?:to |for )?)?(?P<when>.+?)(?:\s+instead)?(?:,? please)?[.!\s]*$", re.I
)
#: The recogniser's kinds that hold a day; a clock time on its own does not.
_DAY_KINDS = frozenset(("date", "datetime", "range"))


def _names_day(phrase: str, now: datetime) -> bool:
    """Whether the phrase names a day; without one the card keeps its date. A bare "21st" is read as "the 21st"."""
    return any(span.kind in _DAY_KINDS for said in (phrase, f"the {phrase}") for span in recognise.recognise(said, now=now))


def _reminder_step(proposal: dict | None) -> dict | None:
    steps = (proposal or {}).get("steps") or []
    return steps[0]["arguments"] if len(steps) == 1 and steps[0].get("name") == "set_reminder" else None


def new_due(question: str, key: str, now: datetime) -> datetime | None:
    """The time `question` moves the waiting card `key` to, or None when it says anything else."""
    arguments = _reminder_step(consent_store.peek(key))
    said = _SAID.match(question) if arguments and len(question) <= 60 else None
    if said is None:
        return None
    phrase = said["when"].strip()
    names_day = _names_day(phrase, now)
    if not phrase.lower().startswith(("on ", "at ", "in ")):
        phrase = f"{'on' if names_day else 'at'} {phrase}"
    _rest, parsed = commands_reminders._read_when(f"it {phrase}", now, None)  # noqa: SLF001
    #: Words left over ("at the gym") are not a time.
    if parsed is None or parsed["text"].strip(" ,.").lower() != "it":
        return None
    old = datetime.fromisoformat(arguments["due_at"])
    due = parsed["due_at"]
    if not names_day:
        return datetime.combine(old.date(), due.time())
    return datetime.combine(due.date(), old.time()) if parsed.get("clock_unsaid") else due


def events(session, key: str, due: datetime) -> list[dict]:  # noqa: ANN001
    """The old card turned down and the same reminder drawn again at `due`."""
    held = consent_store.decline(key) or {}
    arguments = _reminder_step(held)
    if arguments is None:
        return [{"type": "answer", "delta": "That card is no longer waiting. Ask for it again."}]
    parsed = {"intent": "reminder", "text": arguments["text"], "said": arguments["text"], "due_at": due, "time_given": True, "recurring": arguments.get("recurring")}
    planned = commands._plan_reminder(session, parsed, None)  # noqa: SLF001
    card = planned.get("card")
    if card:
        #: What the card held besides its time (the note, the place, the people) stays.
        card["steps"] = [{"name": "set_reminder", "arguments": {**arguments, "due_at": due.isoformat()}}]
    said = f"{planned['line'].rstrip('.')}. Press Confirm to do it, or Cancel." if card else planned["line"]
    return [{"type": "answer", "delta": said}, {"type": "act", "cancel": True, "label": held.get("label") or "", "consent_id": key}, *([card] if card else [])]
