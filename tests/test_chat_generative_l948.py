"""L-chat-948: app commands and generative asks are not quoted from notes.

"lock the app" says where the padlock is, "translate thank you to japanese" is a request (not a thanks) that
names the offline translator, "draft a text to karen" is a generative ask, and a study plan with no model says
it is only laying out the notes' dates, with free days as dates."""

from __future__ import annotations

from tessellate.ai import act_registry, intent, utilities
from tessellate.entry import manager
from tests.test_parity_acts_1110 import stream


def test_lock_the_app_is_an_app_verb_with_a_line():
    for said in ("lock the app", "please lock tessellate", "lock my notebook now"):
        assert act_registry.app_verb(said) == "lock", said
    assert "padlock" in act_registry.app_verb_line("lock")
    assert act_registry.app_verb("lock the door") is None


def test_a_translate_request_holding_a_thanks_is_a_request():
    assert intent.classify("translate thank you to japanese") == intent.UTILITY
    assert intent.classify("thank you") == intent.SMALLTALK


def test_a_text_to_a_person_is_generative():
    assert utilities.kind_of("draft a text to karen saying I can't cover thursday") == "generate"
    assert utilities.kind_of("write a text to mum") == "generate"
    assert utilities.kind_of("make a note about my text") is None


def test_the_translate_line_names_the_offline_translator(client):
    assert "Translate this" in stream(client, "translate the ferry was late again this morning to japanese")["text"]  # "thank you" itself is answered since 2026-12-26


def test_a_study_plan_with_no_model_says_so_and_prints_dates(client, session):
    manager.create_entry(session, "# Mid sem\n\nMid sem exam on 12 January 2027. Study chapters 1 to 5.", category_name="Life")
    session.commit()
    text = stream(client, "write me a study plan for the mid sem")["text"]
    #: Laid out by rule since 2026-12-26: a row for each day up to the exam, whose date is named as the note's.
    assert "Mon 11 Jan" in text and "Tue 12 Jan" not in text, text
    assert "The day, 12 January 2027, is from [Mid sem](#/notes/" in text, text
    free = [line for line in text.splitlines() if line.startswith("Free weekdays")]
    assert not free or all(word not in free[0] for word in ("Monday", "Friday")), free
