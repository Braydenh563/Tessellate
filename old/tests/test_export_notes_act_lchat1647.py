"""L-chat-1647: "export my notes tagged X as a zip" is an act, run in Chat with or without a model
(decision 75), and zips what the tag holds. Fixed clock."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import acts, commands
from tessellate.core.database import Entry
from tests._clock import pin_clock

NOW = datetime(2026, 12, 20, 12, 0)


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.mark.parametrize(
    ("said", "key", "value"),
    [
        ("export my notes tagged home as a zip", "tag", "home"),
        ("zip up my notes tagged home", "tag", "home"),
        ("export all notes in the Recipes category as a zip", "category", "Recipes"),
        ("export my notes about gardening as a zip", "topic", "gardening"),
    ],
)
def test_it_reads_a_selection_from_words(said, key, value):
    parsed = acts.parse(said, NOW)
    assert parsed and parsed["intent"] == "notes_export" and parsed[key].lower() == value.lower(), parsed


def test_one_named_note_is_still_the_single_export():
    assert acts.parse("export the boiler note as markdown", NOW)["intent"] == "note_export"


def test_the_card_names_the_selection_and_confirm_zips_it(session, app_state, unlocked_vault):
    session.add_all([Entry(content="# Boiler\n\nService due.", tags='["home"]'), Entry(content="# Secret\n\nhome", tags='["home"]', is_private=True)])
    session.commit()
    planned = acts.preview(session, acts.parse("export my notes tagged home as a zip", NOW))
    assert "home" in planned["card"]["label"] and planned["card"]["steps"][0]["name"] == "export_notes"
    done = commands.run(session, planned["card"]["steps"])
    assert done["ok"], done
