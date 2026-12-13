"""L-chat-299: "What did I write this week?" listed seven notes the owner wrote
"ages ago" as "your seven this week notes ... of twelve in all".

The window matched `updated_at`, which moves on any UPDATE (an open bumps
`access_count`, filing stamps `filing_state`, a re-index): an old note opened
or re-filed this week read as written this week. A note is written on its
`created_at` and edited by a person on its `edited_at`; the answer says which.
Also here: "seven this week notes", a row's ": " before an invisible first line
("Note 64:· Hobbies"), and the engine's own "nothing written" line flagged by
the model-prose check."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import tool_say, tools
from tessellate.ai.tool_say_links import _note_row
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

#: Saturday 5 December 2026; the week (Monday start) began on 30 November.
NOW = datetime(2026, 12, 5, 15, 0)


@pytest.fixture()
def clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _old(session, title: str, written: datetime, category: str = ""):
    """A note written on `written`, then touched this week the way the app
    touches notes: opened (the open bumps `access_count`) and re-filed."""
    entry = manager.create_entry(session, f"# {title}\n\nBody of {title}.")
    entry.created_at = written
    session.commit()
    entry.access_count = (entry.access_count or 0) + 1
    entry.filing_state = "filed"
    session.commit()
    return entry


@pytest.fixture()
def touched(session, clock):
    """Three old notes, all opened or re-filed this week, none written in it."""
    notes = [
        _old(session, "Guitar practice", datetime(2026, 10, 3, 9)),
        _old(session, "Old budget", datetime(2026, 9, 1, 9)),
        _old(session, "Reading list", datetime(2025, 8, 1, 9)),
    ]
    return notes


def _say(session, args: dict) -> tuple[dict, str]:
    result = tools.execute_tool(session, "list_notes", args)
    return result, tool_say.say("list_notes", result, args)["text"]


def test_an_open_or_a_refile_moves_updated_at_into_the_week(session, touched):
    """The mechanism, measured: every touched note's `updated_at` is this
    week while its `created_at` is months back."""
    for entry in touched:
        assert entry.updated_at.replace(tzinfo=None) >= datetime(2026, 11, 30)
        assert entry.created_at.replace(tzinfo=None) < datetime(2026, 11, 1)


@pytest.mark.parametrize("args", [{"category": "this week"}, {"since": "this week"}])
def test_a_touched_note_is_not_written_this_week(session, touched, args):
    result, text = _say(session, args)
    assert result["total_matching"] == 0, result
    assert "You have written no notes this week." in text, text
    for title in ("Guitar practice", "Old budget", "Reading list"):
        assert f"[{title}]" in text  # offered as the most recent, with its real date
    assert "written 3 October" in text and "written 1 August 2025" in text, text
    assert "this week notes" not in text


def test_count_notes_agrees(session, touched):
    assert tools.execute_tool(session, "count_notes", {"since": "this week"})["count"] == 0


def test_notes_written_this_week_are_said_in_plain_english(session, touched):
    for day, title in ((1, "Gym session"), (3, "Pasta night")):
        entry = manager.create_entry(session, f"# {title}\n\nBody.")
        entry.created_at = datetime(2026, 12, day, 18)
    session.commit()
    result, text = _say(session, {"category": "this week"})
    assert result["total_matching"] == 2
    assert text.startswith("You wrote two notes this week, newest first."), text
    assert text.index("Pasta night") < text.index("Gym session")
    assert "written 3 December" in text and "Guitar practice" not in text
    assert "this week notes" not in text and "of " not in text.split("\n")[0]
    assert result["label"].endswith("Listed notes (this week)"), result["label"]


def test_a_real_category_reads_before_the_span(session, touched):
    entry = manager.create_entry(session, "# Standup\n\nBody.", category_name="Work")
    entry.created_at = datetime(2026, 12, 2, 9)
    session.commit()
    _, text = _say(session, {"category": "Work", "since": "this week"})
    assert text.startswith("You wrote one Work note this week."), text


def test_a_persons_edit_counts_but_is_not_called_written(session, touched):
    """1778's rule stands (an edit inside the window counts); the answer says
    the note was written earlier, with its date."""
    entry = touched[0]
    entry.edited_at = datetime(2026, 12, 2, 9)
    session.commit()
    result, text = _say(session, {"since": "this week"})
    assert result["total_matching"] == 1
    assert "You have written no notes this week." in text, text
    assert "Guitar practice" in text and "written 3 October" in text
    assert "Old budget" not in text


def test_the_composer_says_nothing_was_written_and_flags_nothing(client, touched):
    text = _ask(client, "What did I write this week?", use_tools=False)["text"]
    assert "nothing written this week" in text.lower() or "no notes" in text.lower(), text
    assert "Guitar practice" not in text
    assert "Heads up" not in text, text


def test_an_empty_window_is_not_handed_to_the_tool_fallback(client, touched, monkeypatch):
    """The owner's log: "0 note(s) via window search", then "Answering with
    needle (tools only)", then list_notes with category "this week". The
    engine says the window is empty; needle is never asked."""
    from tessellate.ai import tool_fallback
    from tests.test_composer_route_688 import _NeedleStandIn

    monkeypatch.setattr(tool_fallback, "for_tools", lambda _primary: _NeedleStandIn())
    out = _ask(client, "What did I write this week?", use_tools=True)
    assert out["meta"][0]["answered_by"] is None, out["meta"][0]
    assert "nothing written this week" in out["text"].lower() or "no notes" in out["text"].lower(), out["text"]
    assert "tool" not in out and "Guitar practice" not in out["text"]


@pytest.mark.parametrize("line", ["&nbsp;", "<br>", "​", "<!-- draft -->", "[](https://example.com)", "---", ">"])
def test_a_row_has_no_separator_before_an_invisible_line(line):
    row = _note_row({"id": 64, "content": f"# Note 64\n\n{line}", "category": "Hobbies"})
    assert row == "- [Note 64](#/notes/64) · Hobbies", row


def test_a_row_skips_an_invisible_line_for_the_next_one():
    row = _note_row({"id": 64, "content": "# Note 64\n\n&nbsp;\nStrings to buy", "category": "Hobbies"})
    assert row == "- [Note 64](#/notes/64): Strings to buy · Hobbies", row
