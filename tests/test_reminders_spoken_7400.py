"""One rule for reminders, wherever the chat speaks (`reminder_private.spoken`, L-chat-7400): one on a private note or
document or in a private space is neither counted nor said, but inside its own open private space."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tessellate.ai import activity, briefing, day_digest, notebook_tasks, review_digest, slash_more, stats_book, tools
from tessellate.core import vault
from tessellate.core.database import Entry, Reminder, Space
from tessellate.core.database_models_more import Document

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
SECRET = "quokka"


@pytest.fixture
def held(session, unlocked_vault):
    """One ordinary reminder, and one on each private thing, each due today, late or done this week."""
    made = datetime(2026, 12, 14, 9)
    note = Entry(content="The locker code", is_private=True, created_at=made)
    paper = Document(title="Scan", content="x", is_private=True, created_at=made)
    session.add_all([note, paper, Space(id="hidden", name="Clinic", icon="ph-lock", is_private=True)])
    session.commit()

    def remind(text: str, **kw) -> None:
        for due, done in ((datetime(2026, 12, 16, 15), False), (datetime(2026, 12, 10, 9), False), (datetime(2026, 12, 15, 9), True)):
            session.add(Reminder(text=text, due_at=due, done=done, done_at=due if done else None, created_at=made, kind="event", **kw))

    remind("Buy milk")
    remind(f"{SECRET} on the note", entry_id=note.id)
    remind(f"{SECRET} on the paper", document_id=paper.id)
    remind(f"{SECRET} in the space", workspace_id="hidden")
    session.commit()
    return session


def _said(session) -> dict[str, str]:
    lo, hi = datetime(2026, 12, 14).date(), datetime(2026, 12, 16).date()
    return {
        "briefing": str(briefing._lines(session, NOW.replace(tzinfo=None), datetime(2026, 12, 15))),  # noqa: SLF001
        "day": str(day_digest._due(session, NOW)),  # noqa: SLF001
        "slash": slash_more._due(session, "week", NOW.replace(tzinfo=None)),  # noqa: SLF001
        "week": str(review_digest.week(session, NOW)),
        "activity": str(activity._events(session, lo, hi, timezone.utc)),  # noqa: SLF001
        "count": str(notebook_tasks._reminders_answer(session, NOW, None, "how many reminders do I have")),  # noqa: SLF001
        "tool": str(tools.execute_tool(session, "list_reminders", {"include_done": True})),
        "events": str(tools.execute_tool(session, "list_events", {"include_past": True})),
        "all": str(tools.execute_tool(session, "list_everything", {"kinds": ["reminder"]})),
        "month": str(tools.execute_tool(session, "count_month_figures", {"month": "2026-12"})),
    }


def test_from_outside_none_is_said_or_counted(held):
    said = _said(held)
    for surface, text in said.items():
        assert SECRET not in text and "private" not in text.lower(), (surface, text)
    assert "'total': 3" in said["tool"] and "'total': 3" in said["events"], (said["tool"], said["events"])
    assert "2 open reminders, 1 of them overdue" in said["count"], said["count"]
    #: The same figures on the Statistics page as with the private ones gone.
    book = stats_book.book(held, NOW)
    assert SECRET not in str(book)


def test_inside_its_own_open_space_its_words_are_read(held, monkeypatch):
    monkeypatch.setattr(vault, "key", lambda: b"k")
    held.info["workspace_id"] = "hidden"
    said = _said(held)
    for surface in ("tool", "events", "slash", "day"):
        assert f"{SECRET} in the space" in said[surface], (surface, said[surface])
        assert f"{SECRET} on the note" not in said[surface], (surface, said[surface])


def test_the_desk_says_none_of_them_aloud(held, monkeypatch):
    from types import SimpleNamespace

    from tessellate.core import desk_remark

    config = SimpleNamespace(get_preference=lambda _key, default=None: default)
    for words in (f"{SECRET} on the paper", f"{SECRET} in the space"):
        monkeypatch.setitem(desk_remark._hooks, "remarks", lambda _s, _n, words=words: [{"kind": "due", "text": f"Overdue: {words}."}])  # noqa: SLF001
        assert desk_remark.pick(held, config, NOW) is None, words
