"""L-chat-797 to 799 and 801: a settings or capability ask is recognised before any note is searched.

Each row runs its 20 phrasings (the audit's evidence plus natural variants) through Chat with no model and asserts
the act (a card that waits for Confirm, with the setting it changes) or the honest answer (the app's own line and
button, never a note). The notes questions that merely mention the same words must stay notes."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import setting_asks


def _ask(client, question: str, history=None) -> dict:
    events: dict[str, list] = {}
    with client.stream("POST", "/chat/stream", json={"question": question, "history": history or []}) as response:
        assert response.status_code == 200, response.read()
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    finals = events.get("answer_final") or []
    events["text"] = finals[-1]["text"] if finals else "".join(e["delta"] for e in events.get("answer", []))
    return events


def _step(out: dict) -> tuple[str, object]:
    step = out["act"][0]["steps"][0]["arguments"]
    return step["key"], step["value"]


def _offers(out: dict) -> list[dict]:
    return [e["offer"] for e in out.get("offer", [])]


ACTS_797 = [
    ("hide the companion", ("avatar-buddy", "off")),
    ("show the companion", ("avatar-buddy", "persona")),
    ("turn off the companion", ("avatar-buddy", "off")),
    ("turn the companion on", ("avatar-buddy", "persona")),
    ("disable the buddy", ("avatar-buddy", "off")),
    ("remove the mascot", ("avatar-buddy", "off")),
    ("remove the mascot right now", ("avatar-buddy", "off")),
    ("get rid of the little guy in the corner", ("avatar-buddy", "off")),
    ("hide atlas", ("avatar-buddy", "off")),
    ("hide the avatar", ("avatar-buddy", "off")),
    ("bring back the companion", ("avatar-buddy", "persona")),
    ("make the companion bigger", ("avatar-buddy-size", "1.3")),
    ("make the companion smaller", ("avatar-buddy-size", "0.8")),
    ("mute the companion", ("avatar-buddy-actions", "off")),
    ("stop the companion talking", ("avatar-buddy-actions", "off")),
    ("calm the companion down", ("avatar-buddy-actions", "calm")),
    ("make the companion calmer", ("avatar-buddy-actions", "calm")),
    ("the companion is too busy", ("avatar-buddy-actions", "calm")),
    ("change the companion to my avatar", ("avatar-buddy", "me")),
    ("make the companion follow my mouse", ("avatar-follow", "on")),
    ("please make the mascot a bit larger", ("avatar-buddy-size", "1.3")),
    ("unmute the companion", ("avatar-buddy-actions", "normal")),
    ("use atlas as the companion", ("avatar-buddy", "atlas")),
]
SAYS_797 = [
    ("move the companion to the left", "Drag it"),
    ("move the mascot to the bottom right corner", "Drag it"),
    ("make the companion wave", "click it to say hello"),
    ("why is there a character on my screen", "corner companion"),
]


@pytest.mark.parametrize(("said", "setting"), ACTS_797)
def test_a_companion_ask_is_the_act_it_asks_for(client, said, setting):
    out = _ask(client, said)
    assert out.get("act"), (said, out["text"])
    assert _step(out) == setting, said


@pytest.mark.parametrize(("said", "words"), SAYS_797)
def test_a_companion_ask_that_is_no_setting_answers_plainly(client, said, words):
    out = _ask(client, said)
    assert words in out["text"] and "note" not in out["text"].lower().replace("your notes", ""), (said, out["text"])
    assert not out.get("act")


def test_a_destructive_verb_with_no_note_match_never_offers_a_note(client):
    client.post("/entries", json={"content": "Meeting notes, part time job review: manager said the hours are fine."})
    out = _ask(client, "remove the mascot right now")
    assert _step(out) == ("avatar-buddy", "off")
    assert "Which note" not in out["text"]


@pytest.mark.parametrize("said", ["what did I write about the mascot", "notes about my character sheet", "hide the boiler note", "show the gym note"])
def test_a_notes_question_about_the_same_words_is_not_taken(client, said):
    assert setting_asks.read_act(said) is None and setting_asks.events(said, None, False) is None


MODEL_798 = [
    "connect a model", "which model are you using", "why is the model off", "is ollama running", "open model settings",
    "download a model", "who wrote that answer", "are you using a model", "what model is this", "do you have a model connected",
    "is there an llm", "how do i connect ollama", "set up a model", "which llm is answering", "is a local model running",
    "install a model", "use a bigger model", "what is answering me", "am i talking to a model or just notes", "show me the model settings",
]


@pytest.mark.parametrize("said", MODEL_798)
def test_a_model_question_reports_the_real_state_and_offers_the_button(client, said):
    out = _ask(client, said)
    assert "no model is connected" in out["text"].lower() or "composed it from your notes" in out["text"].lower(), (said, out["text"])
    assert any(o.get("surface") == "settings:models" for o in _offers(out)), said


def test_with_a_model_running_it_is_named():
    said = setting_asks.events("which model are you using", _Config({"chat_model": "llama3.2"}), True)
    assert "llama3.2" in said[0]["delta"] and "No model" not in said[0]["delta"]


class _Config:
    def __init__(self, prefs):
        self.prefs = prefs

    def get_preference(self, key, default=None):
        return self.prefs.get(key, default)


WEB_799 = [
    ("turn on web search", "off"), ("enable web search", "off"), ("switch on web search", "off"), ("turn web search on", "off"),
    ("allow web search", "off"), ("can you search the web", "off"), ("google python tutorials", "off"), ("whats the news today", "off"),
    ("latest news", "off"), ("search the web for the weather in Paris", "off"), ("is web search on", "off"), ("look it up online", "off"),
]


@pytest.mark.parametrize(("said", "_state"), WEB_799)
def test_web_off_is_said_and_the_button_is_the_webs_own(client, said, _state):
    out = _ask(client, said)
    assert "Web search is off" in out["text"], (said, out["text"])
    assert any(o.get("surface") == "web-search-on" for o in _offers(out)), said


PRIVACY_799 = [
    "does anything leave my computer", "is this private", "do you go online", "do you send my notes anywhere", "is my data safe",
    "are you online", "will my notes get uploaded", "is everything stored locally", "where are my notes stored", "is my data sent to the cloud",
]


@pytest.mark.parametrize("said", PRIVACY_799)
def test_the_privacy_question_has_the_fixed_answer(client, said):
    out = _ask(client, said)
    assert out["text"].startswith("Your notes stay on this computer"), (said, out["text"])
    assert "search words" in out["text"]


@pytest.mark.parametrize("said", ["open the web panel", "show the web panel"])
def test_the_web_panel_opens_with_its_button(client, said):
    out = _ask(client, said)
    assert any(o.get("surface") == "web-panel" for o in _offers(out)), said


def test_with_web_on_it_says_so_and_a_search_goes_through():
    on = _Config({"web_search_enabled": True})
    assert "already on" in setting_asks.events("turn on web search", on, False)[0]["delta"]
    assert setting_asks.events("google python tutorials", on, False) is None


def test_turning_web_search_off_is_a_card(client):
    from tessellate.core import deps

    deps.get_config().set_preference("web_search_enabled", True)  # off already answers "it is off" instead
    out = _ask(client, "turn off web search")
    assert _step(out) == ("web_search_enabled", False)


STYLE_801 = [
    "use short answers", "be concise", "be brief", "be more formal", "be more detailed", "too long", "normal length", "no jokes",
    "answer shorter", "shorter answers", "stop being so wordy", "talk plainly", "be friendlier", "make your answers detailed",
    "keep it short", "give me longer answers", "be more casual", "stop joking", "normal answers", "be less wordy",
]


@pytest.mark.parametrize("said", STYLE_801)
def test_a_style_ask_is_held_for_the_chat(client, said):
    out = _ask(client, said)
    assert "in this chat until you say stop" in out["text"], (said, out["text"])
    assert out["held"][-1]["held"], said


def test_set_answer_length_is_the_settings_card(client):
    out = _ask(client, "set answer length to short")
    assert _step(out) == ("response_mode", "quick")


def test_the_opposite_style_replaces_the_one_held(client):
    first = _ask(client, "be brief")
    second = _ask(client, "be more detailed", [{"question": "be brief", "answer": first["text"], "held": first["held"][-1]["held"]}])
    assert second["held"][-1]["held"] == ["detailed"]
    third = _ask(client, "normal length", [{"question": "be more detailed", "answer": second["text"], "held": ["detailed"]}])
    assert third["held"][-1]["held"] == ["normal"]


@pytest.mark.parametrize("said", ["explain the boiler in detail", "give me more detail on the gym note", "show my plain text notes", "what was too long about the meeting"])
def test_a_notes_question_holds_no_style(client, said):
    assert not _ask(client, said).get("held_marker")
    from tessellate.ai import chat_directives as cd

    assert cd.begin(said, []).held in (None, [])
