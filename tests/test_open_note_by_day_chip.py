"""A note with no title is named by its day ("your note of 3 October"): the chip reads it once and opens it."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_due_lines
from tests import _seed_composer_1212 as base
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize(("title", "chip"), [
    ("Dentist", "Open the Dentist note"),
    ("your note of 2 December", "Open your note of 2 December"),
    ("Test table note", "Open Test table note"),
])
def test_the_open_chip_says_note_once(title, chip):
    assert composer_due_lines.open_chip(title) == chip


def test_the_chip_under_the_rent_opens_that_note(client, session, monkeypatch):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)
    asked = _chat(client, "what is my rent")
    chips = [a for e in asked.get("offer", []) for a in e["offer"].get("asks", [])] + [a for e in asked.get("grounding", []) for a in e.get("next", [])]
    opening = [c for c in chips if c.startswith("Open ")]
    assert opening == ["Open your note of 3 October"], chips
    pressed = _chat(client, opening[0])
    panels = [e for e in pressed.get("panel", []) if e.get("panel") == "open_items"]
    assert len(panels) == 1 and panels[0]["open_now"], pressed["said"]
    assert [i["kind"] for i in panels[0]["items"]] == ["note"]
    assert "3 October" not in panels[0]["items"][0]["title"] and panels[0]["items"][0]["title"].startswith("Rent is $1,800")
