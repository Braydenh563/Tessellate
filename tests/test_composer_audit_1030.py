"""Composer deep audit 2026-10-30 (docs/roadmap/agent-remaining/audit-1030-composer.md)."""

from __future__ import annotations

from tessellate.ai import composer, composer_ask, question_noise, spelling
from tessellate.ai import composer_unfound


def test_z65_a_typo_is_spell_checked_once_per_question(monkeypatch):
    """"recepie for banan bread" took 10 s: `compare_sides` re-read the
    question for each of its patterns, and every reading spell-checked each
    unknown word against the whole list, uncached."""
    calls = []
    real = composer.rephrase
    # `compare_sides` and `rephrase` moved together to `composer_ask` (AR3):
    # patched where it is looked up.
    monkeypatch.setattr(composer_ask, "rephrase", lambda q: calls.append(q) or real(q))
    composer.compare_sides("recepie for banan bread")
    assert len(calls) == 1
    assert hasattr(spelling._candidates, "cache_info")  # noqa: SLF001
    spelling._candidates.cache_clear()  # noqa: SLF001
    question_noise._repaired.cache_clear()  # noqa: SLF001
    real("recepie for banan bread")
    asked = spelling._candidates.cache_info()  # noqa: SLF001
    real("recepie for banan bread")
    #: The line's reading is kept, so the second time not one word is looked for again.
    assert question_noise._repaired.cache_info().hits > 0  # noqa: SLF001
    assert spelling._candidates.cache_info().misses == asked.misses  # noqa: SLF001


import datetime as dt  # noqa: E402

import pytest  # noqa: E402

from tessellate.ai import composer_digest  # noqa: E402
from tests._consent import confirmed  # noqa: E402

_N = dt.datetime(2026, 10, 29, 10)
_DID_NOTES = [
    {"id": i, "content": c, "created_at": _N, "updated_at": _N, "category": "Personal"}
    for i, c in enumerate([
        "# Reminders\n\nRemember to pay rent on the 1st. Need to call the bank about the card.",
        "# Conference\n\nThe conference in June was great; met Tom there.",
        "# Bills\n\nPaid the phone bill on 2 October.",
    ], 1)
]

@pytest.fixture(autouse=True)
def _a_fixed_day(monkeypatch):
    """The reply's seed carries the day (`chat_said._reply_seed`), so the phrasing picked for "ticked off" moved with
    the real calendar: on 2026-11-05 it became "Done. Ticked off ...". Tests use a fixed clock (CLAUDE.md section 8)."""
    import datetime as _dt

    from tessellate.core import clock

    monkeypatch.setattr(clock, "today", lambda: _dt.date(2026, 11, 4))



@pytest.mark.parametrize(("question", "lead"), [
    # The note is named by its title and opens (owner, L-chat-8504), never "your note of 29 October" alone.
    # Z19: a plan is not the doing.
    ("did I pay rent", "Not yet, as far as your notes go. Your [Reminders](#/notes/1) note of 29 October only plans it: Remember to pay rent"),
    ("did I call the bank", "Not yet, as far as your notes go."),
    # Z18: writing verbs need only the thing; an irregular past meets its verb.
    ("did I write about the conference", "Yes, your [Conference](#/notes/2) note of 29 October mentions the conference:"),
    ("did I mention Tom", "Yes, your [Conference](#/notes/2) note of 29 October mentions Tom:"),
    ("did I pay the phone bill", "Yes, your [Bills](#/notes/3) note of 29 October says so: Paid the phone bill"),
    # Z18: the no form is a sentence, not the question echoed back.
    ("have I written anything about meditation", "I found nothing in your notes about meditation."),
    ("did I go to the gym", "I found nothing in your notes about the gym."),
])
def test_z18_z19_did_i_answers(question, lead):
    said = composer_digest.answer(question, _DID_NOTES, today=_N.date())["text"]
    assert said.startswith(lead), said
    assert "says you" not in said, said


def test_z60_a_tick_that_ran_says_so_and_asks_no_confirm(client, session):
    """"Tick off the sunscreen" ticked the line, then said "I will mark it
    done" over a card that read "Nothing changes until you confirm"."""
    import json

    from tessellate.entry import manager

    entry = manager.create_entry(session, "# Lisbon packing list\n\n- [x] Passport\n- [ ] Sunscreen\n- [ ] Charger")
    session.commit()
    events = []
    body = {"question": "tick off the sunscreen", "use_tools": True}
    with client.stream("POST", "/chat/stream", json=body) as response:
        events = confirmed(client, [json.loads(line) for line in response.iter_lines() if line.strip()])
    acts = [e for e in events if e.get("type") == "act"]
    said = "".join(e["delta"] for e in events if e["type"] == "answer")
    assert acts and acts[-1]["done"] is True, events
    assert not acts[-1]["notice"], acts[-1]
    assert "ticked off “Sunscreen”" in said.replace("“sunscreen”", "“Sunscreen”"), said
    assert " will " not in f" {said} ", said
    session.refresh(entry)
    assert "- [x] Sunscreen" in entry.content


@pytest.mark.parametrize(("question", "framed"), [
    ("how do I turn the oven on", {"turn"}),
    ("how hot is the oven", {"hot"}),
    ("have I seen Arrival", {"seen"}),
    ("what should I mark as done", {"mark"}),
    ("what is the total of my budget", {"total"}),
])
def test_z16_a_questions_frame_words_are_never_called_missing(question, framed):
    """"These notes do not mention “turn”" sat under answers that answered:
    the words that shape a question are not its topic."""
    stems = composer_unfound._frame_stems(question)  # noqa: SLF001
    assert {composer._stem(w) for w in framed} <= stems, stems  # noqa: SLF001
    #: The thing asked for after "what" is the topic, and stays checkable.
    assert composer._stem("hotel") not in composer_unfound._frame_stems("What hotel is near the Porto lodge?")  # noqa: SLF001


_PEOPLE = [
    {"id": i, "content": c, "created_at": _N - dt.timedelta(days=i), "updated_at": _N - dt.timedelta(days=i), "category": "Personal"}
    for i, c in enumerate([
        "# Tom\n\nMet Tom at the conference in June. He works on the data team at Atlas. Likes climbing.",
        "# Priya\n\nOn 28 October we talked about the Atlas scope. Priya is the product lead for Atlas.",
        "# Goals\n\nQ1: run a 10k, read 12 books. Q2: learn Spanish basics.",
    ], 1)
]


@pytest.mark.parametrize(("question", "lead", "absent"), [
    # Z12: the sentence that says the work leads.
    ("what does Priya do", "Priya is the product lead for Atlas", None),
    #: The same sentence leads; R9-6 says it with its referent ("Tom works", never a bare "He works").
    ("what is Tom's job", "Tom works on the data team at Atlas", None),
    ("where does Tom work", "Tom works on the data team at Atlas", None),
    # A labelled list keeps every item, and a named label keeps to itself.
    ("what are my goals for Q1", "From your Goals note: run a 10k, read 12 books.", "Spanish"),
    ("what are my Q2 goals", "From your Goals note: learn Spanish basics.", "10k"),
])
def test_z12_the_asked_property_or_label_leads(question, lead, absent):
    said = composer_digest.answer(question, _PEOPLE, today=_N.date())["text"]
    assert said.startswith(lead), said
    assert absent is None or absent not in said, said


def test_to_dos_written_as_sentences_answer_what_is_left():
    """2026-10-30 probe: "what do I need to do for the trip" said no checklist
    had anything left, beside "Book the train to Leeds and then draft the
    itinerary"."""
    notes = [{"id": 1, "content": "# Trip plan\n\nBook the train to Leeds and then draft the itinerary for Sam.",
              "created_at": _N, "updated_at": _N, "category": "Personal"}]
    said = composer_digest.answer("what do I need to do for the trip", notes, today=_N.date())["text"]
    assert said.startswith("There is no checklist for it, but Trip plan has this to do:"), said
    assert "Book the train to Leeds" in said, said


def _z11(i, content, day=_N):
    return {"id": i, "content": content, "created_at": day, "updated_at": day, "category": "Personal"}


_SARA = [
    _z11(1, "# Gift ideas\n\nSara: a jazz record. Tom: socks. Mum: a scarf."),
    _z11(2, "# Sara\n\nSara is my sister. Her birthday is 12 December.", dt.datetime(2026, 9, 25, 9)),
    _z11(3, "# Movies\n\nWatched Arrival on 9 October with Sara and liked it a lot."),
]


def test_z11_the_note_about_a_person_leads_and_a_list_line_keeps_its_list():
    """"who is Sara" led with the gift list's "Sara: a jazz record" because
    the search ranked it first; the Sara note came second."""
    said = composer_digest.answer("who is Sara", _SARA, today=_N.date())["text"]
    lines = [x for x in said.split("\n") if x.strip()]
    # The notes' lines read as one paragraph since L210, and with no count before it since L-chat-8503; the Sara note still leads it.
    assert lines[0].startswith("Sara is your sister. "), said
    assert "Your Gift ideas note has Sara: a jazz record." in said, said


def test_z11_a_review_note_named_for_the_book_answers_did_i_like_it():
    """"did I like Piranesi" quoted the reading list: the Piranesi note's
    "Loved it. 9/10." was dropped as too short and never names the book."""
    books = [_z11(1, "# Books\n\nReading list: Piranesi, Dune, Circe."), _z11(2, "# Piranesi\n\nLoved it. 9/10. The house is the world.")]
    said = composer_digest.answer("did I like Piranesi", books, today=_N.date())["text"]
    assert said.startswith("Your Piranesi note of 29 October says: Loved it. 9/10."), said


def test_z11_the_note_named_for_a_topic_leads_an_overview():
    """"summarise everything about uni" led with "Just missed the bus to uni"
    and the Uni note came under "Other notes"; "everything" was read as a
    second subject the notes had to hold."""
    uni = [_z11(1, "Just missed the bus to uni today, so annoyed"), _z11(2, "# Uni\n\nSecond year of a design degree at Leeds. Lectures Monday and Thursday.")]
    said = composer_digest.answer("summarise everything about uni", uni, today=_N.date())["text"]
    assert said.index("design degree") < said.index("bus"), said
