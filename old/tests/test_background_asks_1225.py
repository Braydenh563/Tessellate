"""Source text: one line reads that the page has a doer for each act the server names; everything else asks the app.

The animated background by a sentence (the owner, 2026-12-25: "shuffle the bg pls" had Chat stumped). Done at once
by the page, in Chat with and without a model; a note about a background is still a note."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands
from tests._app_js import app_js_text
from tests.test_setting_asks_l797 import _ask

NOW = datetime(2026, 3, 4, 9, 0)

ASKS = {
    "next": ["shuffle the bg pls", "shuffle the background", "shuffle my backgrounds", "change the background", "next background", "give me another background", "can you change the wallpaper please", "a different background please", "show me a new bg"],
    "quarter": ["change the background every 15 minutes", "shuffle the backgrounds every quarter of an hour"],
    "hour": ["change the background every hour", "rotate the wallpaper hourly"],
    "day": ["change the background every day", "switch my wallpaper daily"],
    "open": ["change the background every time i open the app"],
    "never": ["stop shuffling the background", "stop the background from changing", "keep this background", "leave the background as it is"],
    "on": ["start shuffling the backgrounds", "turn on the background shuffle"],
}


@pytest.mark.parametrize(("how", "said"), [(how, said) for how, all_said in ASKS.items() for said in all_said])
def test_each_is_read_as_the_change_it_asks_for(how, said):
    act = commands.read(said, NOW)
    assert (act["intent"], act["surface"]) == ("navigate", f"background:{how}")


@pytest.mark.parametrize("said", ["shuffle my notes", "shuffle the bg colour in my note", "what did i write about the background", "find my background note",
                                  "add a task to change the background", "remind me to change the background tomorrow", "change the background to lake"])
def test_other_sentences_are_left_alone(said):
    act = commands.read(said, NOW)
    assert not act or not str(act.get("surface") or "").startswith("background:")


def test_chat_does_it_and_says_so(client):
    said = _ask(client, "shuffle the bg pls")
    assert "Here is another background." in str(said)
    assert "stumped" not in str(said)


def test_the_page_carries_it_out():
    js = app_js_text()
    assert 'surface.startsWith("background:")) shuffleBackground(surface.slice(11));' in js
