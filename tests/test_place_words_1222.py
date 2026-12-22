"""Source text: that each place is a feature the page can land on is a table in the script, which pytest cannot open.

Going somewhere by the name a person gives it ("open the notes tab", "go to the bin", "new chat"), 2026-12-22 audits."""

from __future__ import annotations

import re
from datetime import datetime

import pytest

from tessellate.ai import commands, place_acts
from tests._app_js import app_js_text
from tests._chat_acts import events, note, said

NOW = datetime(2026, 12, 22, 10, 0)


@pytest.mark.parametrize(("sentence", "surface"), [
    ("open the notes tab", "notes"), ("go to the notes page", "notes"), ("open today's note", "todays-note"),
    ("go to the bin", "reveal:library-bin"), ("open the recycle bin", "reveal:library-bin"), ("show me the trash", "reveal:library-bin"),
    ("open the archive", "reveal:library-archived"), ("open help", "reveal:atlas-help"), ("open the guide", "reveal:atlas-help"),
    ("open search", "reveal:finder"), ("open appearance", "reveal:settings:appearance"), ("open backup settings", "reveal:set-backups"),
    ("open the model settings", "reveal:settings:models"), ("go to privacy settings", "reveal:settings:privacy"), ("open settings", "settings"),
    ("new chat", "reveal:chat-new"), ("start a new chat", "reveal:chat-new"), ("import notes", "reveal:set-import-md"), ("import my notes", "reveal:set-import-md"),
    ("open keyboard shortcuts", "reveal:shortcuts"), ("change the text size", None), ("open the bin day note", None), ("open the import business note", None),
    ("open models", None), ("find", None), ("help", None), ("search", None),
])
def test_a_place_is_opened_by_its_name(sentence, surface):
    found = commands.read_typed(sentence, NOW)
    got = found["surface"] if found and found["intent"] == "navigate" else None
    assert got == surface, found


def test_every_part_is_a_feature_the_app_can_land_on():
    js = app_js_text()
    targets = js[js.index("const REVEAL_TARGETS"):]
    for _, key, line in place_acts._PARTS:
        assert re.search(rf'^\s*"?{re.escape(key)}"?: \{{', targets, re.M), key
        assert line.endswith(".")
    page = __import__("pathlib").Path("frontend/index.html").read_text(encoding="utf-8")
    for _, key, title in place_acts._PANES:
        assert re.search(rf'data-section="{key}"[^>]*>(?:\s|<[^>]*>)*{re.escape(title.replace("&", "&amp;"))}', page), (key, title)


def test_the_bin_is_the_bin_and_not_the_bin_day_note(client):
    note(client, "Bin day is Thursday")
    turn = events(client, "go to the bin")
    assert next(e for e in turn if e["type"] == "navigate")["surface"] == "reveal:library-bin"
    assert said(turn) == "Opening the Bin."


def test_quit_is_not_a_quiz(client):
    for word in ("quit", "exit"):
        line = said(events(client, word))
        assert "quiz" not in line.lower() and "saved" in line, line
