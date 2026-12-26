"""Small talk with no model running, in the app's own voice (INBOX 741).

The owner: "more social, more engaging". "hi", "thanks", "how are you",
"bye" and "what can you do" get a warm, short reply of the app's own, varied,
never the same as the turn before, and never claiming Chat is closed: with
no model the composer still answers from the notes (CHAT_PLAN decision 22).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tessellate.ai import capability, intent
from tessellate.ai import composer_smalltalk
from tessellate.core import deps
from tessellate.search import websearch
from tests.test_composer_route_688 import _ask

EM_DASH = chr(0x2014)


@pytest.mark.parametrize(
    ("message", "kind"),
    [
        ("hi", "greeting"),
        ("hey there", "greeting"),
        ("good morning", "morning"),
        ("thanks", "thanks"),
        ("thank you so much", "thanks"),
        ("how are you", "how"),
        ("bye", "bye"),
        ("sorry", "sorry"),
        ("who are you", "who"),
        ("ok", "ack"),
    ],
)
def test_each_kind_of_small_talk_gets_a_reply_of_its_own_kind(message, kind):
    assert composer_smalltalk.social(message) in composer_smalltalk.social_surfaces(kind)


def test_what_can_you_do_says_what_the_composer_answers():
    reply = composer_smalltalk.social("what can you do", "about_app")
    assert reply in composer_smalltalk.social_surfaces("about_app")


def test_the_same_greeting_twice_is_not_answered_the_same_way():
    first = composer_smalltalk.social("hi")
    assert composer_smalltalk.social("hi", previous=first) != first


@pytest.mark.parametrize("line", [line for lines in composer_smalltalk.SOCIAL.values() for line in lines])
def test_every_social_line_follows_the_copy_rules(line):
    assert EM_DASH not in line and "!" not in line and "Oops" not in line
    assert line[0].isupper()
    assert "isn't running" not in line


def test_chat_small_talk_with_no_model_uses_the_app_voice(client):
    out = _ask(client, "thanks", use_tools=False)
    assert out["text"] in composer_smalltalk.SOCIAL["thanks"]


# Asking what the app can do is answered about the app, never searched (CHAT_PLAN
# decision 65; the owner, INBOX 810: "I asked if it could web search and then
# searched the web for the word "web" and then didnt even output the results").
# The eval set (fixtures/composer/capability_1011.json) is 40 ways of asking what
# Atlas can do, which must never search, and 15 requests, which must still act.

EVAL = json.loads((Path(__file__).parent / "fixtures/composer/capability_1011.json").read_text(encoding="utf-8"))


def test_the_eval_set_holds_the_owners_phrasings():
    assert len(EVAL["asks"]) >= 40 and len(EVAL["requests"]) >= 15
    assert "can you search the web?" in EVAL["asks"]


@pytest.mark.parametrize("question", EVAL["asks"])
def test_a_capability_question_is_about_the_app(question):
    assert capability.asks(question), question
    assert intent.classify(question) == intent.ABOUT_APP, question


@pytest.mark.parametrize("question", EVAL["requests"])
def test_a_request_is_not_a_capability_question(question):
    assert not capability.asks(question), question


@pytest.fixture
def web(monkeypatch):
    calls: list[str] = []

    def search(query, limit=5, searxng_url=None, provider=None):  # noqa: ANN001, ARG001
        calls.append(query)
        return []

    monkeypatch.setattr(websearch, "search_web", search)
    return calls


@pytest.mark.parametrize("on", [False, True])
@pytest.mark.parametrize("surface", [{"notes_only": True, "use_tools": False}, {"use_tools": True}])
def test_can_you_search_the_web_says_so_and_never_searches(client, web, on, surface):
    deps.get_config().set_preference("web_search_enabled", on)
    out = _ask(client, "can you search the web?", **surface)
    assert web == []
    assert out["text"].startswith("Yes, when web search is on.")
    assert f"It is {'on' if on else 'off'} now, in Settings, Web search." in out["text"]
    assert "web" not in json.dumps(out.get("grounding", [])).lower() or not out.get("grounding")


def test_what_can_you_do_is_the_overview(client):
    out = _ask(client, "what can you do?", notes_only=True, use_tools=False)
    #: Decided 2026-12-20 (L-chat-862): it speaks as Atlas, not as Atlas's assistant (the owner, 2026-11-10, "the Atlas voice stays (B10)"; decision 76, 2026-12-12).
    assert "Atlas" in out["text"].split("\n")[0] and "assistant" not in out["text"].split("\n")[0].lower()
    assert "**Work things out:**" in out["text"]


@pytest.mark.parametrize("question", ["who are you?", "what are you?", "what is your name?", "introduce yourself"])
def test_the_identity_lines_speak_as_atlas_never_as_its_assistant(client, question):
    """L-chat-862: one voice across the identity asks, with and without a model's name in them."""
    out = _ask(client, question, notes_only=True, use_tools=False)
    assert "Atlas" in out["text"] and "assistant" not in out["text"].lower().split("\n")[0], (question, out["text"])


def test_a_model_question_says_what_a_model_adds(client):
    out = _ask(client, "can you translate?", notes_only=True, use_tools=False)
    #: Common phrases are translated with no model since 2026-12-26, so it leads with that and says what needs more.
    assert out["text"].startswith("Common phrases, yes.") and "a model from" in out["text"]
    assert "Settings, [Models](#/settings/models)" in out["text"]


@pytest.mark.parametrize("surface", [{"use_tools": True}, {"use_tools": False}, {"notes_only": True, "use_tools": False}])
def test_with_a_model_running_the_model_answers_with_the_line_as_context(ai_client, fake_ollama, web, monkeypatch, surface):
    """Decision 75 (the owner, 2026-10-11): with a model up the composer is
    the model's assistant, not its replacement. The model is asked, the
    capability line reaches it as a labelled fact, and nothing searches."""
    seen: list[list[dict]] = []
    real = fake_ollama.chat_stream

    def recording(model, messages, mode=None):  # noqa: ANN001, ANN202
        seen.append(messages)
        return real(model, messages, mode)

    monkeypatch.setattr(fake_ollama, "chat_stream", recording)
    calls = len(fake_ollama.chat_models)
    out = _ask(ai_client, "can you search the web?", **surface)
    assert len(fake_ollama.chat_models) > calls, "the model was not asked"
    assert web == []
    system = " ".join(m["content"] for m in seen[-1] if m["role"] == "system")
    assert "The app's own answer to this" in system and "Yes, when web search is on." in system
    assert not out["text"].startswith("Yes, when web search is on.")


def test_from_your_notes_with_a_model_up_is_still_the_apps_answer(ai_client, fake_ollama, web):
    """The Ask box's own choice (Use AI off) is the person's, model or not."""
    calls = len(fake_ollama.chat_models)
    out = _ask(ai_client, "can you search the web?", notes_only=True, use_tools=False, answer_from="notes")
    assert out["text"].startswith("Yes, when web search is on.")
    assert len(fake_ollama.chat_models) == calls and web == []


# Where the notes go is a capability question with a plain answer.


@pytest.mark.parametrize(
    ("question", "lead"),
    [
        ("do you send my notes anywhere", "No."),
        ("do my notes go online", "No."),
        ("is my data private", "Yes."),
        ("are my notes safe", "Yes."),
        ("where are my notes stored", "Your notes stay on this computer"),
        ("can you see my notes", "Yes, here on this computer."),
    ],
)
def test_where_the_notes_go_is_answered_plainly(question, lead):
    """"do you send my notes anywhere" was answered "Yes. Say make a note"."""
    assert capability.asks(question), question
    assert capability.answer(question).startswith(lead), capability.answer(question)


def test_going_online_is_still_the_web_question():
    assert capability.answer("can you go online").startswith("Yes, when web search is on.")
