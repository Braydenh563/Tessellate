"""Four routing classes the composer audit of 2026-12-19 found (LEDGER L-chat-736, 740, 795, 796).

Asked through the chat route on the audit-1030 notebook and its fixed clock. Model-off answers; the
follow-on and closer readers run before the model on both paths (CHAT_PLAN decision 75).
"""

from __future__ import annotations

import pytest

import tests._seed_1030 as seed_1030


@pytest.fixture
def go(client, session, monkeypatch):
    seed_1030.seed(session)
    return seed_1030.asker(client, monkeypatch)


def _read(events) -> tuple:
    """What an answer was read from, not how it was worded (the wording varies with the turn number)."""
    metas = [e for e in events if e.get("type") == "meta"]
    return tuple((m.get("search_mode"), tuple(r.get("id") or r.get("note_id") for r in m.get("raw_results") or [])) for m in metas)


def _after(question: str, cited: str = "Todo this week") -> list[dict]:
    return [{"question": question, "answer": "ok", "objects": [cited]}]


# --- L-chat-736: a sentence that stands alone is not given the last subject ----------------------

STANDS_ALONE = [
    "when did I run into that uni friend of a friend?",
    "when did I miss that uni bus?",
    "what did I say about that gym routine?",
    "how long was that running plan?",
]


@pytest.mark.parametrize("question", STANDS_ALONE)
def test_a_demonstrative_with_its_own_noun_phrase_ignores_the_turn_before(go, question):
    alone, alone_events = go(question)
    after, after_events = go(question, _after("Show my open tasks"))
    assert _read(after_events) == _read(alone_events)
    assert "open tasks" not in after.lower()


@pytest.mark.parametrize("question", ["what do you do??", "what can you do?", "who are you?"])
def test_a_capability_ask_is_about_the_assistant_not_the_note_before(go, question):
    alone, alone_events = go(question)
    after, events = go(question, _after("Show my open tasks", "Shopping list"))
    assert _read(events) == _read(alone_events)
    assert "Shopping list" not in after
    assert not any(e.get("search_mode") == "attached" for e in events)


def test_a_real_back_reference_still_binds(go):
    after, _ = go("when is it due?", _after("tell me about Car", "Car"))
    assert "Car" in after or "18 December" in after


# --- L-chat-740: no subject word is not a request for the newest notes --------------------------

@pytest.mark.parametrize("question", ["harder", "again", "10 more", "only golf"])
def test_a_subject_less_ask_never_lists_the_newest_notes(go, question):
    said, _ = go(question)
    assert "newest notes" not in said


def test_what_it_cannot_do_is_the_tour_not_the_newest_notes(go):
    said, _ = go("what can't you do?")
    assert "newest notes" not in said
    assert "Atlas" in said


def test_a_time_with_no_subject_still_lists_the_newest(go):
    said, _ = go("what did I write recently?")
    assert "newest" in said.lower() or "Weekly review" in said


# --- L-chat-795: a courtesy closing a request is dropped, the request is answered ---------------

THANKED = [
    ("hide the companion, thanks", "hide the companion"),
    ("switch persona to bob, thanks", "switch persona to bob"),
    ("use the coach persona please, thank you", "use the coach persona"),
    ("gym routine thanks", "gym routine"),
    ("when is the dentist thx", "when is the dentist"),
]


def _kinds(events) -> list:
    #: The closing chips ("offer") follow the turn's own words and may differ; what was done does not.
    #: "waiting" is said once a slow second passes, so a busy machine says it and a quick one does not.
    return [e.get("type") for e in events if e.get("type") not in ("meta", "done", "offer", "waiting")]


@pytest.mark.parametrize(("thanked", "plain"), THANKED)
def test_a_request_ending_in_thanks_is_routed_as_the_request(go, thanked, plain):
    said_plain, plain_events = go(plain)
    said, events = go(thanked)
    assert _kinds(events) == _kinds(plain_events)
    assert _read(events) == _read(plain_events)
    assert not said.startswith(("You bet", "Not a problem", "Of course", "My pleasure", "Any time", "Sure thing"))


@pytest.mark.parametrize("pure", ["thanks", "thank you", "ok thanks", "thanks a lot", "thx"])
def test_pure_thanks_is_still_thanks(go, pure):
    said, events = go(pure)
    assert said
    assert "Weekly review" not in said
    assert not any(e.get("type") in ("act", "frame", "grounding") for e in events)


def test_a_thank_you_that_is_part_of_the_sentence_stays(go):
    from tessellate.ai import question_noise

    assert question_noise.drop_courtesy("write a thank you") == "write a thank you"
    assert question_noise.drop_courtesy("gym routine thanks") == "gym routine"


# --- L-chat-796: changing persona by asking, in the plain phrasings ------------------------------

PERSONA_PHRASES = [
    ("switch to coach", "Coach"), ("use atlas again", "Atlas"), ("go back to atlas", "Atlas"),
    ("make coach the active persona", "Coach"), ("be the analyst", "Analyst"), ("answer as coach", "Coach"),
    ("change your persona to coach", "Coach"), ("i want the analyst", "Analyst"), ("persona coach", "Coach"),
    ("change who answers to analyst", "Analyst"), ("speak as the coach", "Coach"), ("coach mode", "Coach"),
    ("switch to coach, thanks", "Coach"), ("please go back to atlas", "Atlas"),
]


@pytest.mark.parametrize(("question", "name"), PERSONA_PHRASES)
def test_a_plain_persona_change_is_the_persona_card(go, question, name):
    said, events = go(question)
    assert f"Switch the persona to {name}" in said
    assert any(e.get("type") == "act" for e in events)


@pytest.mark.parametrize("question", ["turn personas off", "stop using personas", "personas off"])
def test_personas_off_is_the_setting_card(go, question):
    said, events = go(question)
    assert "personas" in said.lower()
    steps = [s for e in events if e.get("type") == "act" for s in e.get("steps", [])]
    assert any(s["arguments"].get("key") == "personas_off" and s["arguments"].get("value") is True for s in steps)


def test_the_personas_off_step_sets_the_preference(session):
    from tessellate.ai import app_acts
    from tessellate.core import deps

    app_acts.run_step(session, "set_setting", {"store": "server", "key": "personas_off", "value": True, "previous": False})
    assert deps.get_config().get_preference("personas_off", False) is True


@pytest.mark.parametrize("question", ["coach", "what did I write about coach", "use enumerate", "coach notes", "go to coach"])
def test_a_note_titled_coach_is_still_searched(client, session, monkeypatch, question):
    from tessellate.entry import manager

    seed_1030.seed(session)
    manager.create_entry(session, "# Coach\nMeeting the coach on Thursday about the relay team.", tags=[])
    session.commit()
    said, events = seed_1030.asker(client, monkeypatch)(question)
    assert "Switch the persona" not in said
    assert not any(e.get("type") == "act" for e in events)
    if "enumerate" not in question:
        assert "coach" in said.lower()


@pytest.mark.parametrize(
    ("asked", "kept"),
    [
        ("who is Ty", "who is Ty"), ("what is cheers", "what is cheers"), ("my notes mentioning Ty", "my notes mentioning Ty"),
        ("when did I last see Ty", "when did I last see Ty"), ("I got thanks", "I got thanks"),
        ("hide the companion, ty", "hide the companion"), ("gym routine, cheers", "gym routine"),
    ],
)
def test_a_closer_that_is_also_a_name_stays_unless_set_off(asked, kept):
    """A name or word equal to a closer ends the question; only a comma or stop makes it a closer (review of L-chat-795)."""
    from tessellate.ai import question_noise

    assert question_noise.drop_courtesy(asked) == kept
