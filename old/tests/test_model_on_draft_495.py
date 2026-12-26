"""L-chat-495 (CHAT_PLAN decision 75): with a model up, a list the composer
read out of the notes is a draft beside those notes, never "never change"
facts; "summarise my week" reaches the model. A count stays exact facts.
Fake transport only: a real model's words are unverified here."""

from __future__ import annotations

from tessellate.ai import librarian
from tessellate.entry import manager
from tests.test_composer_route_688 import _ask

UNI = "my uni days this week are Tuesday and Thursday"
EXAM = "Exam on 15 December: maths final at 9am"


def _seed(session):
    for text in (UNI, EXAM, "Dentist on Friday at 3pm", "Gym plan: lift Monday and Thursday"):
        manager.create_entry(session, text)
    session.commit()


def _prompt(fake, before):
    (messages,) = fake.chat_calls[before:]
    return messages[0]["content"], messages[-1]["content"]


def test_a_dated_list_goes_as_a_draft_with_its_notes(ai_client, fake_ollama, session):
    _seed(session)
    before = len(fake_ollama.chat_calls)
    _ask(ai_client, "what is on 15 December")
    system, user = _prompt(fake_ollama, before)
    assert "Never change" not in system
    assert "leave out any draft line a note contradicts" in system
    assert "<<<data app draft>>>" in user and "<<<data note>>>" in user
    assert "maths final at 9am" in user.split("<<<data note>>>", 1)[1]


def test_summarise_my_week_is_answered_by_the_model(ai_client, fake_ollama, session):
    _seed(session)
    before = len(fake_ollama.chat_calls)
    out = _ask(ai_client, "summarise my week")
    assert out["meta"][-1]["answered_by"], out["meta"]
    assert fake_ollama.librarian_reply in out["text"]
    _system, user = _prompt(fake_ollama, before)
    assert UNI in user and EXAM in user


def test_a_count_stays_exact_facts(ai_client, fake_ollama, session):
    _seed(session)
    before = len(fake_ollama.chat_calls)
    _ask(ai_client, "how many notes do I have")
    system, user = _prompt(fake_ollama, before)
    assert "Never change, add or drop a number" in system
    assert "<<<data app facts>>>" in user and "<<<data note>>>" not in user


def test_the_notes_keep_to_their_budget():
    big = [(f"Note {i}", "word " * 400) for i in range(9)]
    user = librarian.build_facts_messages("q", "- a draft line", notes=big)[-1]["content"]
    assert user.count("<<<data note>>>") <= 4
    assert len(user) < librarian.NOTES_MAX_CHARS + 600
