"""Source text: two tests read source, because what they keep is an absence (no hook on the writing desk or the edit routes) and a page echo that needs a browser to drive; the rest drive the routes.

Held directives per conversation (the owner, 2026-12-07, INBOX): "if I say,
speak to me like a pirate. then it will do so within that chat until i say
otherwise", asked once whether it is for this chat or always, always kept in
What it remembers, the saved British spelling read by the composer as well,
and none of it reaching an edit. One module (`ai/chat_directives.py`), one
hook a surface (`api/chat_held.py`): Chat, Ask, the popup agent, the Guide and
the documents assistant. The suite's clock is fixed (conftest)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.ai import chat_directives as cd
from tessellate.ai import memory
from tessellate.core.database import UserPreference
from tests._app_js import app_js_text, frontend_text


def _ask(client, question: str, history=None, **body) -> dict:
    events: dict[str, list] = {}
    payload = {"question": question, "history": history or [], **body}
    with client.stream("POST", "/chat/stream", json=payload) as response:
        assert response.status_code == 200, response.read()
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    text = "".join(e["delta"] for e in events.get("answer", []))
    finals = events.get("answer_final") or []
    events["text"] = finals[-1]["text"] if finals else text
    events["streamed"] = text
    events["held_now"] = events["held"][-1]["held"] if events.get("held") else None
    return events


def _turn(question: str, out: dict) -> dict:
    return {"question": question, "answer": out["text"], **({"held": out["held_now"]} if out["held_now"] is not None else {})}


def _asks(out: dict) -> list[str]:
    offers = [e["offer"] for e in out.get("offer", []) if e["offer"].get("kind") == "ask"]
    return offers[-1]["asks"] if offers else []


def _saved(session) -> list[str]:
    session.expire_all()
    return [r.content for r in session.query(UserPreference).filter(UserPreference.active == True)]  # noqa: E712


# Reading a message ------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "key"),
    [
        ("talk like a pirate", "pirate"),
        ("speak to me like a pirat", "pirate"),  # a slip, read through `meaning.fold_typo`
        ("give me the time in 24 hour time from now on", "clock24"),
        ("use british spelling", "uk"),
        ("britsh spelling from now on please", "uk"),
        ("be brief", "brief"),
        ("use metric", "metric"),
        ("call me captain in this chat", "name=Captain"),
    ],
)
def test_a_directive_is_held_and_asked_once(said, key):
    turn = cd.begin(said, [])
    assert key in turn.held and key in turn.keys
    if not key.startswith("name="):
        assert turn.asks == cd.CHOICES and cd.ASK_LINE in (turn.reply or turn.tail)


@pytest.mark.parametrize(
    "said",
    [
        "give me a brief summary of my week",
        "write a formal letter to John",
        "what is 5 miles in kilometres",
        "what happens in the next 24 hours",
        "i like pirates",
        "call me Sam",  # the Settings name, `ai/address.py`
        "stop that",  # nothing held: passes on
    ],
)
def test_an_ordinary_message_holds_nothing(said):
    turn = cd.begin(said, [])
    assert turn.held is None and turn.keys == [] and turn.reply is None


#: Notes questions that lead with show, tell, give, use or keep, or name a
#: directive's word as a noun: 7 of these 15 held one (the review, L-world-class-932).
NOTES_QUESTIONS = [
    "what did I write about the metric system", "show my notes on metric conversions",
    "did Sam say he would be brief", "tell me about the pirate party", "give me the metric for churn",
    "what is my 24 hour fitness membership number", "show the British English essay notes",
    "tell me about formal dinner plans", "show me the formal tone guidelines note", "call me Dave notes",
    "say what the pirate tour costs", "keep it short notes from the meeting", "Use the metric notes from Sara",
    "tell me the day first meeting plans", "what did the kids say about pirate talk at school",
    "use the metric for churn",
]


@pytest.mark.parametrize("said", NOTES_QUESTIONS)
def test_a_notes_question_holds_no_directive(said):
    turn = cd.begin(said, [])
    assert not (turn.held or turn.reply or turn.once), (turn.held, turn.once, turn.reply, turn.question)
    assert turn.question in (None, said)


@pytest.mark.parametrize(
    "said",
    [
        "be a pirate", "talk like a pirate", "speak like a pirate from now on", "use 24 hour time", "please be brief",
        "keep answers short", "use British spelling", "use metric", "call me Sam in this chat", "talk like a pirat",
        "act like a pirate", "can you talk like a pirate", "pirate mode on", "answer like a pirate would",
        "could you speak more formally", "keep it formal", "use the metric system", "show times in 24 hour time from now on",
    ],
)
def test_a_directive_in_a_directive_shape_still_holds(said):
    turn = cd.begin(said, [])
    assert turn.held or turn.reply or turn.once, said


def test_held_across_turns_until_stopped():
    history = [{"question": "talk like a pirate", "answer": "Arr.", "held": ["pirate"]}]
    assert cd.begin("what's on today", history).keys == ["pirate"]
    history.append({"question": "what's on today", "answer": "Nothing.", "held": ["pirate"]})
    stopped = cd.begin("stop the pirate talk", history)
    assert stopped.held == [] and stopped.reply == "Stopped pirate talk."
    assert cd.begin("talk normally", history).held == []
    assert cd.begin("talk normally", history).reply == "Back to normal."


def test_a_page_that_does_not_echo_held_still_holds_from_the_questions():
    history = [{"question": "be brief from now on", "answer": "Done."}, {"question": "what's on", "answer": "x"}]
    assert cd.held_from(history) == ["brief"]
    assert cd.held_from(history + [{"question": "stop that", "answer": "ok"}]) == []


def test_a_directive_with_a_question_answers_the_question():
    turn = cd.begin("give me the time in 24 hour time", [])
    assert turn.question == "give me the time" and turn.held == ["clock24"] and cd.ASK_LINE in turn.tail
    once = cd.begin("what's on today in 24 hour time", [])
    assert once.held is None and once.once == ["clock24"] and once.question == "what's on today"


def test_the_opposite_replaces_and_a_name_replaces_a_name():
    assert cd.effective(["clock24", "clock12"], []) == ["clock12"]
    assert cd.effective(["name=Sam", "name=Captain"], []) == ["name=Captain"]
    assert cd.effective(["-uk"], ["uk", "brief"]) == ["brief"]


# Rendering -----------------------------------------------------------------


def test_british_spelling_24_hour_time_and_day_first_are_applied():
    text = "The color organizer meets at 3pm on December 7. Your center is 5 miles away."
    out = cd.local(text, ["uk", "clock24", "dayfirst", "metric"])
    assert "colour" in out and "organiser" in out and "centre" in out
    assert "15:00" in out and "7 December" in out and "km" in out


def test_quotes_code_and_links_are_never_changed():
    text = 'You said "I love color" and [color notes](/n/4) and `color = 1`.\n\n```\ncenter()\n```'
    out = cd.local(text, ["uk"])
    assert '"I love color"' in out and "[color notes](/n/4)" in out and "`color = 1`" in out and "center()" in out


def test_pirate_and_brief_shape_the_whole_answer():
    out = cd.whole("Your dentist is at 3pm. It is on Friday. Bring your card.", ["pirate", "brief"], "q")
    assert out.startswith("Arr, yer dentist be at 3pm.") and "Bring" not in out
    assert any(line in out for line in ("That be the lot, matey.", "Fair winds to ye.", "Back to the ship with ye."))


# Always: the one store ---------------------------------------------------------


def test_always_saves_to_what_it_remembers_and_forget_turns_it_off(session):
    asked = cd.begin("use british spelling", [], session)
    history = [{"question": "use british spelling", "answer": asked.reply, "held": asked.held}]
    kept = cd.begin("Always", history, session)
    assert kept.reply.startswith("Saved to What it remembers: Use British spelling.")
    assert _saved(session) == ["Use British spelling."]
    #: A new chat (no history) now spells the British way, composer and model alike.
    assert cd.begin("what's on", [], session).keys == ["uk"]
    gone = cd.begin("forget british spelling", [], session)
    assert "Turned off in What it remembers" in gone.reply and _saved(session) == []


def test_the_owners_own_saved_preference_is_read_and_can_be_switched_off_here(session):
    session.add(UserPreference(content="Please use British spelling in everything you write.", active=True))
    session.commit()
    assert cd.begin("what's on", [], session).keys == ["uk"]
    off = cd.begin("stop using british spelling", [], session)
    assert off.held == ["-uk"] and off.keys == [] and cd.ASK_LINE in off.reply
    history = [{"question": "stop using british spelling", "answer": off.reply, "held": off.held}]
    assert cd.begin("Just this chat", history, session).reply == "Kept for this chat only."
    assert _saved(session)  # still saved for every other chat
    cd.begin("always", history, session)
    assert _saved(session) == []


def test_remember_saves_and_a_private_chat_saves_nothing(session):
    said = cd.begin("remember that I like 24 hour time", [], session)
    assert "Use 24 hour time." in said.reply and _saved(session) == ["Use 24 hour time."]
    private = cd.begin("remember that I like metric units", [], session, private=True)
    assert private.reply == "Nothing is saved from a private chat." and "Use metric units." not in _saved(session)


# The model line, and no leak into edits ----------------------------------------


def test_the_model_reads_the_held_directives_only_inside_the_turn(session):
    turn = cd.begin("talk like a pirate", [])
    assert cd.prompt_line() == "" and "pirate" not in memory.persona_with_memory(session, "Base.")
    with cd.scope(turn):
        line = memory.persona_with_memory(session, "Base.")
        assert "talk like a pirate" in line and "never text you write into notes, documents or edits" in line


def test_the_writing_desk_and_edits_have_no_hook():
    from pathlib import Path

    src = Path(__file__).resolve().parents[1] / "src" / "tessellate"
    for name in ("api/routes_drafts.py", "ai/drafter.py", "ai/spelling.py", "api/routes_ai_edit.py"):
        path = src / name
        if path.exists():
            text = path.read_text()
            assert "chat_held" not in text and "chat_directives" not in text, name


# Chat, Ask and the popup agent: /chat/stream ---------------------------------------


def test_chat_holds_cancels_and_carries_the_topic(client):
    said = _ask(client, "talk like a pirate")
    assert said["held_now"] == ["pirate"] and cd.ASK_LINE in said["text"] and _asks(said) == cd.CHOICES
    history = [_turn("talk like a pirate", said)]
    hello = _ask(client, "hello", history)
    assert hello["held_now"] == ["pirate"] and hello["text"].lower().startswith(("arr", "ahoy", "aye"))
    history.append(_turn("hello", hello))
    shorter = _ask(client, "say that in 24 hour time", history)
    assert shorter["held_now"] == ["pirate"] and shorter["text"]
    stopped = _ask(client, "stop that", history)
    assert stopped["held_now"] == [] and stopped["text"] == "Back to normal."
    history.append(_turn("stop that", stopped))
    plain = _ask(client, "hello", history)
    assert not plain["text"].lower().startswith("arr") and plain["held_now"] == []


def _plain(client, question: str, history=None, **body) -> dict:
    response = client.post("/chat", json={"question": question, "history": history or [], **body})
    assert response.status_code == 200, response.text
    return response.json()


def test_the_non_streaming_route_holds_cancels_and_shapes_like_the_stream(client, ai_client, fake_ollama):
    """L-chat-407: `/chat` (`_composed_chat` with no model, `blocking_turn` with one) takes the same hook."""
    said = _plain(client, "talk like a pirate")
    assert said["held"] == ["pirate"] and cd.ASK_LINE in said["ai_response"] and said["asks"] == cd.CHOICES
    history = [{"question": "talk like a pirate", "answer": said["ai_response"], "held": said["held"]}]
    hello = _plain(client, "hello", history)
    assert hello["held"] == ["pirate"] and any(w in hello["ai_response"].lower() for w in ("arr", "ahoy", "aye")), hello
    stopped = _plain(client, "stop that", history)
    assert stopped["held"] == [] and stopped["ai_response"] == "Back to normal."
    #: With a model: the reply is reshaped and the model is told.
    ai_client.post("/entries", json={"content": "The design review is on Friday at 3pm in the hall."})
    fake_ollama.librarian_reply = "The color review is at 3pm in the center."
    held = [{"question": "use british spelling and 24 hour time", "answer": "ok", "held": ["uk", "clock24"]}]
    model = _plain(ai_client, "when is the review", held)
    assert "colour" in model["ai_response"] and "15:00" in model["ai_response"] and "centre" in model["ai_response"], model["ai_response"]
    assert model["held"] == ["uk", "clock24"]
    system = " ".join(m["content"] for call in fake_ollama.chat_calls for m in call if m["role"] == "system")
    assert "use British spelling" in system and "24 hour clock" in system
    #: A page that holds nothing gets the plain response, with no held list.
    assert _plain(client, "hello")["held"] is None


def test_a_held_directive_never_shapes_the_status_lead_on_the_plain_route(client):
    history = [{"question": "talk like a pirate", "answer": "ok", "held": ["pirate"]}]
    said = _plain(client, "what did I write about sourdough", history)["ai_response"]
    assert said.startswith("The AI is not running, so this comes from your notes alone.\n\n"), said
    assert any(w in said.split("\n\n", 1)[1].lower() for w in ("arr", "ahoy", "aye")), said


def test_ask_box_holds_on_the_same_endpoint(client):
    said = _ask(client, "be brief from now on", notes_only=True)
    assert said["held_now"] == ["brief"]
    again = _ask(client, "make it shorter", [{"question": "x", "answer": "One. Two. Three. Four.", "held": ["brief"]}], notes_only=True)
    assert again["text"] == "One. Two."


def test_model_and_composer_shape_alike(client, ai_client, fake_ollama):
    history = [{"question": "use british spelling and 24 hour time", "answer": "ok", "held": ["uk", "clock24"]}]
    ai_client.post("/entries", json={"content": "The design review is on Friday at 3pm in the hall."})
    fake_ollama.librarian_reply = "The color review is at 3pm in the center."
    model = _ask(ai_client, "when is the review", history, use_tools=False)
    assert "colour" in model["text"] and "15:00" in model["text"] and "centre" in model["text"], model["text"]
    #: The model was told as well, in its own system line.
    system = " ".join(m["content"] for call in fake_ollama.chat_calls for m in call if m["role"] == "system")
    assert "use British spelling" in system and "24 hour clock" in system
    #: The composer's answer goes through the same shaping.
    composed = _ask(client, "hello", [{"question": "talk like a pirate", "answer": "ok", "held": ["pirate"]}])
    model_pirate = _ask(ai_client, "when is the review", [{"question": "talk like a pirate", "answer": "ok", "held": ["pirate"]}], use_tools=False)
    for out in (composed, model_pirate):
        assert out["text"].lower().startswith(("arr", "ahoy", "aye")), out["text"]


def test_a_question_grounded_time_survives_the_notes_check_under_24_hour_time(ai_client, fake_ollama, monkeypatch):
    """L-chat-409, the real-model check: the model's "15:30" for the question's "3:30 pm", or today's date from the
    prompt's own clock, was judged unbacked by the notes check (`chat_degrade.falls_back`), so the reply was the notes
    answer with no time in it (0 to 2 of 3); and "3:30 pm. It's" lost its full stop when it was reshaped."""
    from datetime import datetime, timezone

    from tests._clock import pin_clock

    pin_clock(monkeypatch, datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc))
    for content in ("Snowdon trip: start at Pen-y-Pass at 7am", "Planning meeting whiteboard"):
        ai_client.post("/entries", json={"content": content})
    held = [{"question": "use 24 hour time", "answer": "ok", "held": ["clock24"]}]
    for reply in ("The meeting starts at 15:30.", "The meeting starts at 3:30 pm on Saturday, December 12, 2026.",
                  "The meeting starts at 3:30 pm. It's on Saturday, December 12, 2026."):
        fake_ollama.librarian_reply = reply
        out = _ask(ai_client, "A meeting starts at 3:30 pm. When is it?", held, use_tools=False)
        assert "15:30" in out["text"] and "3:30 pm" not in out["text"] and "15:30 It" not in out["text"], out["text"]
        assert not any((e.get("composition") or {}).get("fallback") for e in out.get("stats", [])), out["text"]


def test_a_note_the_model_writes_keeps_its_own_spelling(ai_client, fake_ollama):
    fake_ollama.tool_script = [[{"name": "create_note", "arguments": {"content": "The color plan for the center"}}]]
    fake_ollama.librarian_reply = "The color plan goes in your notes."
    history = [{"question": "use british spelling", "answer": "ok", "held": ["uk"]}]
    out = _ask(ai_client, "make a note about the color plan", history, use_tools=True)
    #: The card's write is the model's words as they were; only the reply is reshaped. (The reply was "Saved the
    #: color plan.", which a turn whose card still waits no longer says.)
    assert out["confirm"][0]["arguments"]["content"] == "The color plan for the center"
    assert out["text"].endswith("\n\nThe colour plan goes in your notes.")


def test_popup_agent_and_chat_pages_echo_held_and_frame():
    js = app_js_text()
    assert 'event.type === "held" && onHeld' in js
    assert "if (Array.isArray(h)) kept.held = h" in js and "answer: answerRaw, ...kept }" in js  # popup agent
    assert "onHeld: (held) => { t.held" in js and "held: message.held" in js  # Chat, and a reopened chat
    assert "onHeld: (held) => { turnHeld" in js  # Ask


def test_the_popup_agent_and_the_documents_assistant_draw_the_choice_as_chat_does():
    """L-chat-408: "Just this chat" and "Always" are one-tap chips, one recipe (`followupStrip`) for all three."""
    js = app_js_text()
    assert js.count("function followupStrip(") == 1 and "Kit.askPicks = " in js
    assert "const strip = followupStrip(picks," in js  # Chat's own Next strip is the same function
    assert "onOffer: (e) => { asked.picks = AnswerKit.askPicks(e?.offer)" in js and "AnswerKit.followupStrip(asked.picks," in js  # popup agent
    kit = (Path(__file__).resolve().parents[1] / "frontend/js/documents-codekit.js").read_text(encoding="utf-8")
    assert "AnswerKit.followupStrip(body.asks," in kit and 'docAssistAsk("ask")' in kit  # documents assistant


def test_a_saved_chat_keeps_its_held_list(client):
    made = client.post("/conversations", json={"question": "talk like a pirate", "answer": "Arr.", "held": ["pirate"]}).json()
    client.post(f"/conversations/{made['id']}/turns", json={"question": "stop that", "answer": "Back to normal.", "held": []})
    messages = client.get(f"/conversations/{made['id']}").json()["messages"]
    held = [m.get("held") for m in messages if m["role"] == "assistant"]
    assert held == [["pirate"], []]


# The Guide -----------------------------------------------------------------------


def _guide(client, question: str, history=None) -> dict:
    events = []
    with client.stream("POST", "/help/ask/stream", json={"question": question, "history": history or []}) as response:
        for line in response.iter_lines():
            if line.strip():
                events.append(json.loads(line))
    return events[-1]


def test_guide_holds_cancels_and_carries_the_topic(client):
    done = _guide(client, "talk like a pirate")
    assert done["held"] == ["pirate"] and done["asks"] == cd.CHOICES and done["asks_to"] == "guide"
    history = [{"role": "user", "content": "talk like a pirate"}, {"role": "assistant", "content": done["content"], "held": done["held"]}]
    answer = _guide(client, "how do I pin a note", history)
    assert answer["content"].lower().startswith(("arr", "ahoy", "aye")) and answer["held"] == ["pirate"]
    history += [{"role": "user", "content": "how do I pin a note"}, {"role": "assistant", "content": answer["content"], "held": answer["held"]}]
    shorter = _guide(client, "make it shorter", history)
    assert len(shorter["content"]) <= len(answer["content"])
    stopped = _guide(client, "stop that", history)
    assert stopped["held"] == [] and stopped["content"] == "Back to normal."


def test_guide_model_is_told(ai_client, fake_ollama):
    history = [{"role": "user", "content": "be brief"}, {"role": "assistant", "content": "ok", "held": ["brief"]}]
    _guide(ai_client, "how do I pin a note", history)
    system = " ".join(m["content"] for call in fake_ollama.chat_calls for m in call if m["role"] == "system")
    assert "one or two sentences" in system



def test_guide_fallback_holds_as_the_stream_does(client):
    """`/help/ask` answers when a stream cannot be opened: the same hook."""
    done = client.post("/help/ask", json={"question": "talk like a pirate", "history": []}).json()
    assert done["held"] == ["pirate"] and done["asks"] == cd.CHOICES and "type" not in done
    history = [{"role": "user", "content": "talk like a pirate"}, {"role": "assistant", "content": done["content"], "held": done["held"]}]
    answer = client.post("/help/ask", json={"question": "how do I pin a note", "history": history}).json()
    assert answer["content"].lower().startswith(("arr", "ahoy", "aye")) and answer["held"] == ["pirate"]
    plain = client.post("/help/ask", json={"question": "how do I pin a note", "history": []}).json()
    assert "held" not in plain and not plain["content"].lower().startswith("arr")

# The documents assistant ---------------------------------------------------------


def _code_doc(client):
    return client.post("/documents", json={"title": "maths.py", "content": "def add(a, b):\n    return a - b\n", "file_type": "py"}).json()


def test_documents_assistant_holds_and_never_changes_code(ai_client, fake_ollama):
    doc = _code_doc(ai_client)
    said = ai_client.post(f"/documents/{doc['id']}/code-assist", json={"action": "ask", "question": "use british spelling"}).json()
    assert said["held"] == ["uk"] and cd.ASK_LINE in said["text"]
    last = {"question": "use british spelling", "answer": said["text"], "held": said["held"]}
    fake_ollama.librarian_reply = "```python\ndef add(a, b):\n    color = a + b\n    return color\n```\nThe color is the sum."
    fixed = ai_client.post(f"/documents/{doc['id']}/code-assist", json={"action": "fix", "diagnostic": "line 2: wrong", "last": last}).json()
    assert fixed["kind"] == "change" and "color = a + b" in fixed["code"], fixed
    assert fixed["text"] == "The colour is the sum." and fixed["held"] == ["uk"]
    system = fake_ollama.chat_calls[-1][0]["content"]
    assert "British spelling" in system and "never text you write into notes, documents or edits" in system
    stopped = ai_client.post(f"/documents/{doc['id']}/code-assist", json={"action": "ask", "question": "stop that", "last": last}).json()
    assert stopped["held"] == [] and stopped["text"] == "Back to normal."


# The short-answers rule never loses part of an answer without saying so ----------


def test_short_answers_keep_a_whole_list_and_say_what_they_left_out(client, session):
    from tessellate.api import chat_held

    for day in range(1, 7):
        client.post("/entries", json={"content": f"# Portugal day {day}\n\nDay {day} is a walk in town {day}. The train leaves at {day}pm. #portugal"})
    session.add(UserPreference(content="Keep answers short.", active=True))
    session.commit()
    listed = _ask(client, "list my notes about portugal")
    assert all(f"town {n}" in listed["text"] for n in range(1, 7)), listed["text"]

    turn = cd.begin("what do I know about portugal", [], session)
    lines = [json.dumps(e) + "\n" for e in (
        {"type": "meta", "ollama_running": False, "composed": True},
        {"type": "answer", "delta": "You have 13 notes.\n\nThey go together.\n\nTen days in May.\n\nTwo in Sintra."},
        {"type": "done"},
    )]
    sent = [json.loads(x) for x in chat_held.shaped(lines, turn)]
    final = next(e["text"] for e in sent if e["type"] == "answer_final")
    assert final == "You have 13 notes.\n\nThey go together.\n\nKept short: 2 more paragraphs left out."
    assert next(e["offer"]["asks"] for e in sent if e["type"] == "offer") == [cd.WHOLE_ASK]
    #: The tap asks the same question again with the rule off for that answer, saved or held.
    for held in ([], ["brief"]):
        again = cd.begin(cd.WHOLE_ASK, [{"question": "what do I know about portugal", "answer": final, "held": held}], session)
        assert (again.question, again.reply, again.again) == ("what do I know about portugal", None, True) and "brief" not in again.keys
        assert "brief" in cd.begin("and lisbon", [{"question": "x", "answer": "y", "held": held}], session).keys


@pytest.mark.parametrize(
    ("text", "kept", "left"),
    [
        ("One. Two.", "One. Two.", 0),
        ("One. Two. Three.", "One. Two.", 1),
        ("One.\n\nTwo.\n\nThree.\n\nFour.", "One.\n\nTwo.", 2),
        ("Due:\n\n**Today**\n- a\n- b\n\n**Friday**\n- c\n- d\n- e\n\nMore.", "Due:\n\n**Today**\n- a\n- b\n\n**Friday**\n- c\n- d\n- e", 1),
        ("Two due:\n- a\n- b\n- c\n- d\n- e", "Two due:\n- a\n- b\n- c\n- d\n- e", 0),
        ("One.\n\nThese go with it:\n\n- a\n\nMore.", "One.\n\nThese go with it:\n\n- a", 1),
        ("Two due. One late.\n\n- a\n- b\n- c\n- d", "Two due. One late.\n\n- a\n- b\n- c\n- d", 0),
        ("One. Two. Three.\n\nFour.\n\n- a", "One. Two.", 3),
    ],
)
def test_short_cuts_sentences_never_rows(text, kept, left):
    from tessellate.ai.chat_directives_render import short

    assert short(text) == (kept, left)


def test_short_answers_never_cut_a_models_warning_or_its_failure_line(ai_client, session, fake_ollama):
    """The model is told to be short; what it still writes is not cut (it lost "do not run it if you smell gas"),
    and the line saying it stopped stays, or half an answer passes for a finished one."""
    ai_client.post("/entries", json={"content": "The boiler sits at 1.5 bar and the service is due in May."})
    session.add(UserPreference(content="Keep answers short.", active=True))
    session.commit()
    reply = "The boiler sits at 1.5 bar.\n\nDo not run it if you smell gas. Call the engineer first."
    fake_ollama.librarian_reply = reply
    said = _ask(ai_client, "what pressure is the boiler at?", use_tools=False)
    assert said["text"].startswith(reply) and cd.WHOLE_ASK not in _asks(said), said["text"]

    from tessellate.api import chat_held

    turn = cd.Turn(keys=["brief"])
    lines = [json.dumps(e) + "\n" for e in (
        {"type": "meta", "ollama_running": True, "composed": False},
        {"type": "answer", "delta": "The boiler sits at 1.5 bar, and the service is"},
        {"type": "answer", "delta": "\n\nThe AI couldn't finish that. Check that it is running.", "offline": True},
        {"type": "done"},
    )]
    sent = [json.loads(x) for x in chat_held.shaped(lines, turn)]
    assert not [e for e in sent if e["type"] == "answer_final"] and "couldn't finish" in "".join(e.get("delta", "") for e in sent)


@pytest.mark.skipif(not shutil.which("node"), reason="node runs the page's own function")
def test_the_tap_leads_the_next_questions():
    """The app's four next questions filled the strip, so "Show the whole answer" came fifth and was never drawn."""
    line = re.search(r"Kit\.nextPicks = .*", frontend_text("answer-kit.js")).group(0)
    script = f"const Kit = {{}}; {line}\nconsole.log(JSON.stringify(Kit.nextPicks([{json.dumps(cd.WHOLE_ASK)}], ['a', 'b', 'c', 'd'])))"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [cd.WHOLE_ASK, "a", "b", "c"]
    for name in ("chat-turn.js", "ask-compose.js"):
        assert "AnswerKit.nextPicks(" in frontend_text(name)
