"""Source text: only the page's own list of choices is read, since Python cannot call it; the rest is behaviour.

The screensaver by a sentence (L-general-3386): start it, turn it off, make it wait, choose its scene, in Chat with
and without a model, and through the AI's own `set_setting`. One start (`screensaver`), one record (the
page setting `screensaver`, a patch `screensaverDo` checks again); a change is a card that waits for Confirm."""

from __future__ import annotations

import json
from urllib.parse import quote
from datetime import datetime

import pytest

from tessellate.ai import app_acts, commands, reading, screensaver_asks
from tests._app_js import app_js_text
from tests.test_setting_asks_l797 import _ask, _step

NOW = datetime(2026, 3, 4, 9, 0)

STARTS = ["start the screensaver", "Start screensaver", "please start the screen saver now", "run the screensaver", "show me the screensaver",
          "begin the lock screen picture", "can you put the screensaver on now", "put the screensaver on", "turn on the screensaver now", "turn the screensaver on right now",
          "screen saver please", "screensaver now"]
OPENS = ["open the screensaver settings", "screensaver settings", "change the screensaver", "customise my screensaver", "set up the screen saver", "what are my screensaver settings?", "show my screensaver settings",
         "what is my screensaver set to"]
CHANGES = [
    ("turn the screensaver off", {"on": False}),
    ("turn off the screensaver", {"on": False}),
    ("disable the screen saver", {"on": False}),
    ("stop the screensaver from starting", {"on": False}),
    ("i don't want the screensaver", {"on": False}),
    ("turn the screensaver on", {"on": True}),
    ("enable the screensaver", {"on": True}),
    ("reset the screensaver", {"reset": True}),
    ("reset the screensaver settings to default", {"reset": True}),
    ("put the screensaver back to its defaults", {"reset": True}),
    ("make the screensaver wait ten minutes", {"wait": 10}),
    ("start the screensaver after 5 minutes", {"wait": 5}),
    ("screensaver after a minute", {"wait": 1}),
    ("set the screensaver to twenty five minutes", {"wait": 25}),
    ("set the screensaver to start after half an hour", {"wait": 30}),
    ("wait 10 mins before the screensaver", {"wait": 10}),
    ("set the screensaver to the clock", {"scene": "clock"}),
    ("use the constellation as the screensaver", {"scene": "sky"}),
    ("make the screensaver a plain clock", {"scene": "clock"}),
    ("change the screensaver to the companion at rest", {"scene": "still"}),
    ("hide the time on the screensaver", {"time": False}),
    ("show the time on the screensaver", {"time": True}),
    ("start the screensaver while the app is open", {"where": "open"}),
    ("only show the screensaver on the lock screen", {"where": "lock"}),
    ("lock the app when the screensaver starts", {"lock": True}),
    ("don't lock when the screensaver starts", {"lock": False}),
    ("hide the logo on the screensaver", {"logo": False}),
    ("show the logo on the screensaver", {"logo": True}),
    ("shuffle the screensavers", {"shuffle": True}),
    ("use a different screensaver every time", {"shuffle": True}),
    ("stop shuffling the screensaver", {"shuffle": False}),
    ("use a battery saver as the screensaver on battery", {"saver": True}),
    ("don't use the battery saver as the screensaver", {"saver": False}),
    ("use the northern lights as the screensaver", {"scene": "night"}),
    ("set the screensaver to the paper hills", {"scene": "paper"}),
    ("set the screensaver to the sunken city", {"scene": "atlantis"}),
    ("use the underwater city as the screensaver", {"scene": "atlantis"}),
    ("set the screensaver to the lost city of atlantis", {"scene": "atlantis"}),
    ("set the screensaver to marbled paper", {"scene": "marble"}),
    ("use suminagashi as the screensaver", {"scene": "marble"}),
    ("make the screensaver window frost", {"scene": "frost"}),
    ("set the screensaver to ice ferns", {"scene": "frost"}),
    ("set the screensaver to underwater", {"scene": "deep"}),
    ("set the screensaver to the lantern river", {"scene": "lanterns"}),
    ("use floating lanterns as the screensaver", {"scene": "lanterns"}),
    ("set the screensaver to the crystal cave", {"scene": "cave"}),
    ("use glow worms as the screensaver", {"scene": "cave"}),
    ("set the screensaver to floating islands", {"scene": "isles"}),
    ("set the screensaver to hot air balloons", {"scene": "balloons"}),
    ("set the screensaver to the endless library", {"scene": "library"}),
]
NOTES = ["what did i write about the screensaver", "find my screensaver note", "start a note about the screensaver", "remind me to turn the screensaver off tomorrow",
         "wait ten minutes", "add a task to choose a screensaver"]


@pytest.mark.parametrize("said", STARTS)
def test_start_it_is_done_at_once(said):
    act = commands.read(said, NOW)
    assert act["intent"] == "navigate" and act["surface"] == "screensaver"


@pytest.mark.parametrize("scene", screensaver_asks.SCENES)
def test_every_scene_answers_to_its_own_name(scene):
    """Set as the one, and started for this once, which leaves the one that is set alone (L-general-4650)."""
    name = screensaver_asks.SCENES[scene]["name"].lower()
    act = commands.read(f"set the screensaver to {name}", NOW)
    assert act and act["value"] == {"scene": scene}
    act = commands.read(f"start the {name} screensaver", NOW)
    assert act["intent"] == "navigate" and act["surface"] == "screensaver" and act["scene"] == scene
    assert screensaver_asks.SCENES[scene]["name"] in act["line"]


@pytest.mark.parametrize("said", OPENS)
def test_its_settings_open(said):
    act = commands.read(said, NOW)
    assert act["intent"] == "navigate" and act["surface"] == "reveal:set-screensaver"


@pytest.mark.parametrize(("said", "patch"), CHANGES)
def test_a_change_is_one_patch_of_its_record(said, patch):
    act = commands.read(said, NOW)
    assert act and act.get("setting") == "screensaver" and act["value"] == patch


@pytest.mark.parametrize("said", NOTES)
def test_a_sentence_about_something_else_is_left_alone(said):
    act = commands.read(said, NOW) or {}
    assert act.get("setting") != "screensaver" and "screensaver" not in str(act.get("surface"))


@pytest.mark.parametrize("said", ["make the screensaver wait 0 minutes", "make the screensaver wait 90 minutes"])
def test_a_wait_it_cannot_have_is_said_and_changes_nothing(client, said):
    out = _ask(client, said)
    assert "1 to 60 minutes" in out["text"]
    assert not (out.get("act") or [{}])[0].get("steps")


def test_chat_shows_a_card_and_starts_at_once(client):
    out = _ask(client, "turn the screensaver off")
    assert _step(out) == ("screensaver", {"on": False})
    assert out["act"][0]["steps"][0]["arguments"]["store"] == "page"
    assert out["act"][0].get("done") is not True
    started = _ask(client, "start the screensaver")
    assert "screensaver" in str(started) and "screensaver" in started["text"].lower()


@pytest.mark.parametrize(("said", "meant"), [
    ("wait ten minutes", {"wait": 10}), ("make it wait 10 minutes", {"wait": 10}), ("after 5 minutes", {"wait": 5}), ("turn it off", {"on": False}),
    ("turn it back on", {"on": True}), ("make it the clock", {"scene": "clock"}), ("hide the time", {"time": False}),
])
def test_the_next_sentence_leans_on_the_screensaver(said, meant):
    turns = [{"text": "start the screensaver"}]
    sentence, _kind = reading.follow(said, turns, NOW)
    assert commands.read(sentence, NOW)["value"] == meant
    assert reading.follow(said, [{"text": "what did i write about soup"}], NOW) != (sentence, _kind)


def test_wait_ten_minutes_after_it_is_a_card_in_chat(client):
    history = [{"question": "start the screensaver", "answer": "Starting the screensaver."}]
    assert _step(_ask(client, "wait ten minutes", history)) == ("screensaver", {"wait": 10})


def test_the_step_runs_only_with_a_patch_the_record_knows(session):
    ok = app_acts.run_step(session, "set_setting", {"store": "page", "key": "screensaver", "value": {"on": False}, "previous": {"on": True}})
    assert ok["page"] == {"key": "screensaver", "value": {"on": False}} and ok["undo"]["arguments"]["value"] == {"on": True}
    assert ok["label"] == "The screensaver is off"
    #: Undo of a reset puts the whole record back.
    whole = {"on": False, "scene": "sky", "wait": 9, "where": "open", "lock": False, "time": True, "dim": 0, "hour": "dusk", "who": "me", "colours": "night", "moves": "calm"}
    back = app_acts.run_step(session, "set_setting", {"store": "page", "key": "screensaver", "value": whole, "previous": {}})
    assert back["page"]["value"] == whole and "screensaver" in back["label"]
    for bad in ({"reset": False}, {"dim": 61}, {"on": "no"}, {"wait": 99}, {"nope": 1}, "off", {}):
        assert "error" in app_acts.run_step(session, "set_setting", {"store": "page", "key": "screensaver", "value": bad})


@pytest.mark.parametrize(("value", "want"), [
    ("start", {"start": True}), ("off", {"on": False}), ("on", {"on": True}), ("reset", {"reset": True}), ("default", {"reset": True}), ("10 minutes", {"wait": 10}), ("clock", {"scene": "clock"}),
    ("wait ten minutes", {"wait": 10}), ("constellation", {"scene": "sky"}), ("hide the time", {"time": False}),
])
def test_the_ai_tool_reaches_it(session, value, want):
    from tessellate.ai.tools.notebook_actions import _set_setting

    out = _set_setting(session, {"setting": "screensaver", "value": value})
    assert out["client"] == {"setting": {"key": "screensaver", "value": want}}
    assert "creensaver" in out["label"]


def test_the_ai_tool_says_what_it_takes(session):
    from tessellate.ai.tools._common import ToolError
    from tessellate.ai.tools.notebook_actions import _set_setting

    with pytest.raises(ToolError, match="start, on, off"):
        _set_setting(session, {"setting": "screensaver", "value": "purple"})


def test_the_record_here_is_the_pages_own():
    """The words and limits are checked again by the page (screensaver-control.js), so the two lists must agree."""
    js = app_js_text()
    #: The scenes are not typed twice: both sides read screensaver-list.js.
    listed = list(screensaver_asks.SCENES)
    assert list(screensaver_asks.CHOICES["scene"]) == listed and set(screensaver_asks.CHOICES["saverScene"]) < set(listed)
    for key, values in screensaver_asks.CHOICES.items():
        if key in ("scene", "saverScene"):
            continue
        assert f"{key}: [" + ", ".join(f'"{v}"' for v in values) + "]" in js
    assert 'if (key === "screensaver") return screensaverDo("asked", value);' in js
    #: Not a feature to land on: `revealFeature` opens what has left the page again, so a scene ended at once came back.
    assert 'screensaver: () => screensaverDo("start"),' in js and '"screensaver-start": {' not in js


@pytest.mark.parametrize("agent", [False, True])
def test_with_a_model_running_both_still_work(ai_client, agent):
    def ask(question):
        body = {"question": question, "history": [], "use_tools": agent}
        with ai_client.stream("POST", "/chat/stream", json=body) as response:
            return [json.loads(line) for line in response.iter_lines() if line.strip()]

    assert [e["surface"] for e in ask("start the screensaver") if e["type"] == "navigate"] == ["screensaver"]
    cards = [e for e in ask("turn the screensaver off") if e["type"] == "act"]
    assert [s["arguments"]["value"] for s in cards[0]["steps"]] == [{"on": False}] and len(cards) == 1


@pytest.mark.parametrize(("said", "surface"), [("can you put the screensaver on now", "Starting the screensaver"), ("what are my screensaver settings?", "set-screensaver")])
def test_a_plain_way_to_ask_is_not_answered_with_a_description(client, said, surface):
    assert surface in str(_ask(client, said))


def test_help_does_not_promise_keys_that_were_changed(client):
    """The Guide says each person's own keys (core/shortcut_keys.py), so it no longer hedges with "unless you chose others"."""
    sent = {"X-Shortcuts": quote(json.dumps({"screensaver": "Ctrl+Shift+9"}))}
    body = client.post("/help/ask", json={"question": "how do i start the screensaver?"}, headers=sent).json()["content"]
    assert "Ctrl+Shift+9" in body and "Alt+Shift+S" not in body
    assert "{keys:" not in body and "from anywhere" in body
