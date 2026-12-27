"""Something to write reads the note it is about: "write a short email to Mr Osei about the boiler" went to the model with
no note and spoke of "our office" (a 1.5B model, 2026-12-26)."""

from __future__ import annotations

import pytest

from tessellate.ai import drafting, general_ask
from tessellate.api import chat_general
from tessellate.api.chat_service_parts import _POINTS_BACK
from tests.test_chat_general_1226 import SURFACES, _prompt

BOILER = "Flat: boiler pressure drops to 0.6 every fortnight. Landlord is Mr Osei"
BINS = "Call the council about the bins, reference 88213"
NOTES = [
    BOILER, BINS, "Mum: birthday 19 February, wants the blue scarf from Tolley's", "Reading group: Middlemarch in January, Priya hosts, bring cheese",
    "Netflix is 10.99 a month, Spotify 11.99", "Sourdough starter: feed Clint every morning", "Running: 5k in 27:40 on Sunday, left knee sore after",
]


@pytest.fixture
def notebook(ai_client):
    for note in NOTES:
        kept = ai_client.post("/entries", json={"content": note})
        assert kept.status_code < 300
    return ai_client


@pytest.mark.parametrize("surface", ["chat", "agent"])
@pytest.mark.parametrize(("ask", "sent"), [
    ("write a short email to Mr Osei about the boiler", [NOTES[0]]),
    ("draft a message to Priya about cheese", [NOTES[3]]),
    ("write a toast for mum's birthday", [NOTES[2]]),
    ("help me write to the council about the bins", [NOTES[1]]),
    ("write a poem about autumn leaves", []),
    ("tell me a joke", []),
    ("translate good morning into French", []),
])
def test_what_is_written_reads_the_notes_it_is_about(notebook, fake_ollama, surface, ask, sent):
    prompt, _said = _prompt(fake_ollama, ask, notebook, **SURFACES[surface])
    assert [n for n in NOTES if n[:24] in prompt] == sent


def test_a_draft_reads_whom_it_is_to_past_a_title_or_what_it_is_about():
    notes = [{"id": i, "content": n} for i, n in enumerate(NOTES)]
    assert [n["id"] for n in drafting.draft_notes("write an email to Mr Osei", notes)] == [0]
    assert [n["id"] for n in drafting.draft_notes("text to Sam about the bins", notes)] == list(range(len(NOTES))), "not an ask to write"
    assert [n["id"] for n in drafting.draft_notes("draft a text to Sam about the bins", notes)] == [1]


@pytest.mark.parametrize(("ask", "written"), [
    ("help me write to the council about the bins", True), ("write a short email to Mr Osei about the boiler", True),
    ("write an email to Sam and save it as a document", False), ("write a note about the bins", False), ("add the bins to my list", False),
])
def test_a_letter_goes_to_the_model_with_the_writing_brief_and_no_tools(notebook, fake_ollama, ask, written):
    rounds = len(fake_ollama.tool_rounds)
    prompt, _said = _prompt(fake_ollama, ask, notebook, use_tools=True)
    assert drafting.is_only_written(ask) is written
    if written:
        assert drafting.DRAFTING in prompt and len(fake_ollama.tool_rounds) == rounds


@pytest.mark.parametrize(("text", "mark"), [
    ("Dear council, I am writing with regret about a missed collection. My reference is 88213, kindly reply soon.", general_ask.WRITTEN_WITH),
    ("Dear sirs, kindly arrange another collection whenever convenient. Yours faithfully, a patient resident.", general_ask.WRITTEN),
])
def test_a_letter_says_whether_a_note_was_used(text, mark):
    assert chat_general._went_past(text, "help me write to the council about the bins", [{"content": BINS}]) == mark


@pytest.mark.parametrize(("part", "leans"), [
    ("how many people live there", True), ("what is the weather there", True), ("is there milk", False), ("how many are there in a dozen", False),
])
def test_a_part_that_says_there_leans_on_the_place_before(part, leans):
    assert bool(_POINTS_BACK.search(part)) is leans
