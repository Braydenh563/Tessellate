"""One sentence, two acts, with a model on (audit 2026-12-22 b1 harness): "Tag the boiler note as urgent and pin it"
got the model's right tag card, then the app's own misreading in place of the pin: "Tag the note “Boiler” #urgent #pin-it"."""

from __future__ import annotations

import importlib
import pytest

from tessellate.ai import commands_text, two_acts
from tessellate.core.database import Entry
from tests.test_harness_plan_card import _Models, _Scripted

importlib.import_module("tessellate.ai.commands")  # with acts, which it reads: sets the registry's reader


def _cards(session, asked: str, calls: list[dict]) -> list[dict]:
    from tessellate.ai import agent

    return [e for e in agent.run_agent(session, asked, [], _Models(), _Scripted([calls])) if e.get("type") in ("confirm", "act")]


@pytest.fixture()
def boiler(session, app_state) -> int:
    note = Entry(content="# Boiler\n\nService due.", tags='["home"]')
    session.add(note)
    session.commit()
    return note.id


@pytest.mark.parametrize("asked", ["Tag the boiler note as urgent and pin it", "tag the boiler note urgent, and then favourite it"])
def test_a_right_call_for_either_half_keeps_its_own_card(session, boiler, asked):
    cards = _cards(session, asked, [
        {"name": "tag_note", "arguments": {"note_id": boiler, "add": ["urgent"]}},
        {"name": "pin_note", "arguments": {"note_id": boiler}},
    ])
    assert [c.get("name") for c in cards] == ["tag_note", "pin_note"], cards


def test_a_tag_list_never_holds_the_next_act():
    assert commands_text._tags("urgent and pin it") == []
    assert commands_text._tags("urgent, archive them") == []
    assert commands_text._tags("urgent and home repairs") == ["urgent", "home-repairs"]
    assert two_acts.split("tag the boiler note as urgent and favourite it") == ("tag the boiler note as urgent", "favourite it")
