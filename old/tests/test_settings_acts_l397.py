"""L-chat-397: every Settings toggle is an act, said however the owner says it (a typo, a polite lead,
the value last, "set X to off"), on Ask, Chat and the popup alike, each waiting for Confirm. Fixed clock."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import acts, commands
from tessellate.core import deps
from tests._clock import pin_clock

NOW = datetime(2026, 11, 20, 12, 0)


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.mark.parametrize(
    ("said", "setting", "value"),
    [
        ("turn of the spell checker", "spelling", False),
        ("spellchecker off", "spelling", False),
        ("set spell check to off", "spelling", False),
        ("could you please set the spell checker to on", "spelling", True),
        ("grammer check off", "grammar", False),
        ("set grammar checking to off", "grammar", False),
        ("hide the companion", "companion", False),
        ("show the companion", "companion", True),
        ("set the night run to on", "night", True),
        ("night run off", "night", False),
        ("desktop companion on", "desktop_companion", True),
        ("increase the text size", "text", "+1"),
        ("please decrease the font size", "text", "-1"),
        ("set text size to extra large", "text", "large"),
        ("set the text size to default", "text", "normal"),
        ("text size small", "text", "small"),
    ],
)
def test_a_toggle_is_read_however_it_is_said(said, setting, value):
    parsed = acts.parse(said, NOW)
    assert parsed and parsed["intent"] == "set_setting" and parsed["setting"] == setting and parsed["value"] == value, parsed


@pytest.mark.parametrize(
    "said",
    ["switch to persona Coach", "I want the Coach persona", "can you put on the Coach persona", "use persona Coach please", "swich to the Coach persona"],
)
def test_a_persona_is_read_however_it_is_said(said):
    parsed = acts.parse(said, NOW)
    assert parsed and parsed["intent"] == "set_setting" and parsed["setting"] == "persona" and parsed["name"].lower() == "coach", parsed


@pytest.mark.parametrize("said", ["turn of the century", "set the table to on", "hide the note", "show the companion app page", "increase the budget"])
def test_other_sentences_are_not_a_toggle(said):
    parsed = acts.parse(said, NOW)
    assert not parsed or parsed.get("intent") != "set_setting", parsed


def test_a_role_with_no_saved_persona_is_made_and_switched_to_on_confirm(session):
    config = deps.get_config()
    config.set_preference("personas", [])
    config.set_preference("active_persona", "Atlas")
    planned = acts.preview(session, acts.parse("use the pirate persona", NOW))
    assert "Pirate" in planned["card"]["label"], planned
    assert config.get_preference("active_persona", "Atlas") == "Atlas"  # the card changed nothing
    done = commands.run(session, planned["card"]["steps"])
    assert done["ok"] and config.get_preference("active_persona", None) == "Pirate"
    made = [p for p in config.get_preference("personas", []) if p["name"] == "Pirate"]
    assert len(made) == 1 and "pirate" in made[0]["prompt"].lower()
    commands.run(session, [{"name": s["name"], "arguments": s["arguments"]} for s in done["undo"]])
    assert config.get_preference("active_persona", None) == "Atlas"
    #: Said again, it switches to the one that is saved and makes no second.
    again = acts.preview(session, acts.parse("use the pirate persona", NOW))
    commands.run(session, again["card"]["steps"])
    assert len([p for p in config.get_preference("personas", []) if p["name"] == "Pirate"]) == 1


def test_a_name_that_is_no_role_and_no_persona_is_still_refused(session):
    planned = acts.preview(session, acts.parse("use the zzzqx persona", NOW))
    assert "card" not in planned and "Coach" in planned["line"]


@pytest.mark.parametrize("surface", [{"notes_only": True}, {}, {"use_tools": True}], ids=["ask", "chat", "popup"])
@pytest.mark.parametrize(("said", "word"), [("turn of the spell checker", "spell check"), ("set text size to large", "text size"), ("use the pirate persona", "Pirate"), ("hide the companion", "companion")])
def test_each_surface_draws_the_card_and_changes_nothing_yet(client, session, surface, said, word):
    config = deps.get_config()
    config.set_preference("personas", [])
    before = {k: config.get_preference(k, None) for k in ("spelling_variant", "active_persona", "personas")}
    body = {"question": said, "history": [], "use_tools": False, **surface}
    with client.stream("POST", "/chat/stream", json=body) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    cards = [e for e in events if e.get("type") in ("act", "confirm")]
    assert cards and word.lower() in json.dumps(cards[0]).lower(), events
    assert {k: config.get_preference(k, None) for k in before} == before
