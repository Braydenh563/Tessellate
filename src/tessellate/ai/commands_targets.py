"""Who a bulk act touches and what a repeat duplicates (L-chat-342): "my gym notes" are the notes tagged or titled
gym, the card line names the notes, and a repeating reminder that an open one already says is pointed out."""

from __future__ import annotations

import re

from sqlalchemy import select


def named_first(picked: list, words: list[str], manager) -> list:  # noqa: ANN001
    """"my gym notes" are the notes tagged or titled gym when there are any: a budget that mentions the gym once is
    not one of them. With none tagged or titled, every note that says the words stays."""
    def named(entry) -> bool:  # noqa: ANN001
        head = ((entry.content or "").strip().splitlines() or [""])[0].lower() + " " + " ".join(manager.entry_tags(entry)).lower()
        return all(re.search(rf"\b{re.escape(w)}", head) for w in words)

    return [e for e in picked if named(e)] or picked


def names_said(ok: list, title) -> str:  # noqa: ANN001
    """The notes a bulk act would touch, by name, so a wrong one is seen before Confirm."""
    if len(ok) < 2:
        return ""
    names = [f"“{title(e.content, size=32)}”" for e in ok[:5]]
    return f" The notes: {', '.join(names)}{f' and {len(ok) - 5} more' if len(ok) > 5 else ''}."


def like_recurring(session, text: str, recurring: str) -> str:  # noqa: ANN001
    """The words of an open reminder that repeats the same way and holds every word of `text` ("feed mossy" in
    "Feed Mossy rainwater"), else "": the repeat said twice is pointed out."""
    from tessellate.ai import reminder_private, study
    from tessellate.core.database import Reminder

    wanted = set(study.content_stems(text))
    if not wanted or recurring in ("", "none"):
        return ""
    rows = session.scalars(select(Reminder).where(Reminder.done.is_(False), Reminder.deleted_at.is_(None), Reminder.recurring == recurring).limit(200)).all()
    return next((r.text for r in reminder_private.nameable(session, rows) if wanted <= set(study.content_stems(r.text or ""))), "")


def asked_which(parsed: dict, entries: list, resolve) -> tuple[list, str]:  # noqa: ANN001
    """The one note an act names by its words (not its number), or the question which, as pin and delete ask."""
    if not (parsed.get("single") and parsed.get("about")) or re.fullmatch(r"(?:note )?#?\d+", parsed["about"]):
        return entries, ""
    one, question = resolve(parsed["about"])
    return [one] if one else [], question
