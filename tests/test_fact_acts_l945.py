"""L-chat-945: "change my handicap to 22" changes the note line that states it, after Confirm; Undo restores the note."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import acts, commands
from tessellate.core.database import Entry
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 11, 20, 12, 0)


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _note(session, text: str) -> int:
    entry = manager.create_entry(session, text)
    session.commit()
    return entry.id


@pytest.mark.parametrize(
    ("said", "slot", "value"),
    [("change my handicap to 22", "handicap", "22"), ("update the wifi password to fig-kettle-9", "wifi password", "fig-kettle-9"), ("set my rent to 230 a week", "rent", "230 a week")],
)
def test_the_sentence_is_a_fact_edit(said, slot, value):
    parsed = acts.parse(said, NOW)
    assert parsed and parsed["intent"] == "fact_edit" and (parsed["slot"], parsed["value"]) == (slot, value), parsed


@pytest.mark.parametrize("said", ["change my persona to Coach", "set the theme to dark", "change it to 22", "change the note to a list", "update my name to Sam"])
def test_other_changes_are_not_fact_edits(said):
    parsed = acts.parse(said, NOW)
    assert not parsed or parsed["intent"] != "fact_edit", parsed


def test_the_line_that_states_the_fact_is_changed_and_undo_puts_it_back(client, session):
    note = _note(session, "# Golf\n\nHandicap: 24\nClub: Riverside")
    planned = acts.preview(session, acts.parse("change my handicap to 22", NOW))
    assert planned["card"]["items"][1:] == ["Was: Handicap: 24", "Now: Handicap: 22"]
    session.expire_all()
    assert "Handicap: 24" in session.get(Entry, note).content  # waits for Confirm
    done = commands.run(session, planned["card"]["steps"])
    session.expire_all()
    assert session.get(Entry, note).content == "# Golf\n\nHandicap: 22\nClub: Riverside"
    commands.run(session, done["undo"])
    session.expire_all()
    assert "Handicap: 24" in session.get(Entry, note).content


def test_a_sentence_style_line_keeps_its_words(client, session):
    note = _note(session, "# Wifi\n\nThe wifi password is bluegum-5g.")
    planned = acts.preview(session, acts.parse("update the wifi password to fig-kettle-9", NOW))
    commands.run(session, planned["card"]["steps"])
    session.expire_all()
    assert session.get(Entry, note).content.endswith("The wifi password is fig-kettle-9.")


def test_no_line_offers_a_new_note(client, session):
    _note(session, "# Golf\n\nClub: Riverside")
    planned = acts.preview(session, acts.parse("change my handicap to 22", NOW))
    assert "No note states your handicap" in planned["card"]["label"]
    commands.run(session, planned["card"]["steps"])
    session.expire_all()
    assert any(e.content.strip() == "Handicap: 22" for e in session.query(Entry))


def test_two_notes_stating_it_ask_which(client, session):
    _note(session, "# Golf\n\nHandicap: 24")
    _note(session, "# Club card\n\nHandicap: 25")
    planned = acts.preview(session, acts.parse("change my handicap to 22", NOW))
    assert "card" not in planned and "stated in 2 notes" in planned["line"]
