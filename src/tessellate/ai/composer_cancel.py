"""Dropping the act that waits for Confirm (CHAT_PLAN X17): "cancel", "never
mind", "forget it" after a card the page still shows open.

The server keeps no conversation, so the page says which card is open: the
turn before carries `pending_act`, the card's label, only while it waits
(`Dialogue.pending_act`). With nothing waiting these words are not read here
and fall through as they always did ("cancel the dentist task" is the task act,
`task_acts`). The reply is one line and an `act` event with `cancel` set,
which the page answers by closing the open card (`renderActCard`). Nothing is
written. Questions are read lower case with blanks collapsed.
"""

from __future__ import annotations

import re

from tessellate.ai.composer_dialogue import Dialogue

#: The whole message, so "cancel my gym membership note" is never taken for it.
_CANCEL = re.compile(
    r"^(?:(?:ok|okay|actually|no|nah|oh|hmm|um|please|just|wait) )*"
    r"(?:cancel(?: (?:that|it|this|the (?:change|card|act)))?|undo(?: (?:that|it|this))?|never ?mind(?: (?:that|it))?|forget (?:it|that|about it)|scrap (?:that|it)|leave it|don'?t (?:do|bother)(?: (?:it|that))?)"
    r"(?: (?:please|thanks|thank you))?$"
)


def says_cancel(question: str) -> bool:
    """Whether the message is only a way of saying "drop that"."""
    #: Marks inside the message ("no, cancel that") are blanks: only the words are read.
    low = " ".join(re.sub(r"[,.;:!?]+", " ", str(question or "").lower().replace("’", "'")).split())
    return len(low) <= 40 and _CANCEL.match(low) is not None


#: "undo", "undo that", "take that back" (C13): the control that replays the last confirmed card's inverse.
_UNDO = re.compile(r"^(?:(?:ok|okay|actually|please|oh|wait) )*(?:undo(?: (?:that|it|this|the last (?:one|change|thing)))?|take (?:that|it) back|revert (?:that|it))(?: please)?$")


def undo_reply(session, question: str, history: list[dict]) -> list[dict] | None:  # noqa: ANN001
    """"undo that" after a confirmed card runs its stored inverse steps, once; None for anything else
    (a card still waiting is cancelled by `reply`, and with nothing to take back the help line answers)."""
    from tessellate.ai import acts, consent_store

    low = " ".join(re.sub(r"[,.;:!?]+", " ", str(question or "").lower().replace("’", "'")).split())
    if Dialogue.from_history(history).pending_act or not _UNDO.match(low):
        return None
    label, steps = consent_store.take_latest()
    ran = acts.run(session, steps, []) if steps else None
    if ran is None or not ran["ok"]:
        return None
    name = re.search(r"“([^”]+)”", label)
    said = acts.undone_line(label)
    #: Asked a turn or more later, the change may be one the person no longer has in mind, so it is said to be the last one.
    last = " ".join(str(history[-1].get(k) or "") for k in ("question", "answer")).casefold() if history else ""
    if name and last and name[1].casefold() not in last:
        said = f"Your last change was to {label[:1].lower()}{label[1:].rstrip('.')}. {acts.undone_line(label, named=True)}"
    return [{"type": "answer", "delta": said},
            {"type": "act", "label": f"Undo {label[:1].lower()}{label[1:]}", "steps": steps, "skipped": [], "notice": "", "done": True, "settle": False, "consent_id": "", "summary": said, "undo": ran["undo"], "open": None}]


def reply(question: str, history: list[dict]) -> list[dict] | None:
    """The events that drop the open card, or None when no card waits or the
    message says something else."""
    pending = Dialogue.from_history(history).pending_act
    if not pending or not says_cancel(question):
        return None
    what = pending[:1].lower() + pending[1:]
    return [
        {"type": "answer", "delta": f"Cancelled: {what.rstrip('.')}. Nothing was changed."},
        {"type": "act", "cancel": True, "label": pending},
    ]


def nothing_reply(question: str, history: list[dict]) -> list[dict] | None:
    """"cancel that" or "undo that" with no card waiting and nothing to take back says so (L-chat-342): it
    was answered from the notes ("Lecture was cancelled on Friday ..."). Other drop-words are left alone."""
    from tessellate.ai import consent_store

    low = " ".join(re.sub(r"[,.;:!?]+", " ", str(question or "").lower().replace("’", "'")).split())
    #: The bare word asks for the control itself: the keys answer it (composer_help._undo_lead, round 2 E7).
    if low == "undo" or Dialogue.from_history(history).pending_act or consent_store.latest_undo() or consent_store.undo_log():
        return None
    if not (says_cancel(question) and re.search(r"\b(?:cancel|undo)\b", low)) and not _UNDO.match(low):
        return None
    return [{"type": "answer", "delta": "Nothing is waiting to cancel, and there is nothing to undo."}]
