"""Long messages, paragraphs and quotes in the composer (the owner,
2026-12-07: "how does the composer handle longer queries and mini paragraphs
or paragraphs or entries with quotes etc??").

Measured before (`ai/composer_long.py`'s docstring): the context of a long
message was read as its subject ("Your notes don't mention “partner”", "...
“I'm”", "... “mum”"), a journal entry was a failed search ("Nothing I found
was written today."), and three questions in one lost one and kept "And" in
a label. Every answer here passes INBOX 688's traceability check.
"""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer, composer_long
from tests._clock import cpu_time
from tests.test_composer_688 import assert_traceable

TODAY = date(2026, 12, 7)

NOTES = [
    {"id": 1, "content": "# Dentist\nCheck-up booked for the 21st at 3pm with Dr Patel. Bring the insurance card.", "created_at": "2026-12-01T10:00:00", "tags": []},
    {"id": 2, "content": "# Sleep\nMagnesium before bed and no screens after 10 helped me sleep better. Read 'Why We Sleep' by Matthew Walker.", "created_at": "2026-11-20T10:00:00", "tags": ["health"]},
    {"id": 3, "content": "# Launch plan\nProduct launch on January 14. Sam owns the press release; Priya owns the landing page.", "created_at": "2026-12-03T10:00:00", "tags": ["work"]},
    {"id": 4, "content": "# Boiler\nThe boiler service is due in March. The engineer said the pressure was fine.", "created_at": "2026-10-02T10:00:00", "tags": ["home"]},
]


def ask(question: str, **kwargs) -> dict:
    result = composer.compose(question, NOTES, today=TODAY, **kwargs)
    assert_traceable(result, question, NOTES)
    return result


# --- the hub's probe cases -----------------------------------------------------------------------


def test_a_long_question_is_answered_on_its_asking_sentence_and_its_context_topic():
    result = ask(
        "So I've been really tired lately and my partner said I should look at what I wrote down about sleep a while back, "
        "I think there was a book in there too. What did I note about it?"
    )
    assert "Magnesium before bed" in result["text"]
    assert "partner" not in result["text"]


def test_a_tip_of_the_tongue_paragraph_answers_its_last_question():
    result = ask("I'm trying to remember something. It was about a launch, maybe January? Someone was doing the press stuff but I forget who. Who owns the press release?")
    assert "Sam owns the press release" in result["text"]
    assert "I'm" not in result["text"]


def test_reported_speech_never_supplies_the_subject():
    result = ask('my mum said "you never go to the dentist" lol. when is my dentist appointment')
    assert "21st at 3pm" in result["text"]
    assert "mum" not in result["text"]


def test_a_quoted_title_is_one_match_unit_and_leads():
    result = ask('What did I write about "Why We Sleep"?')
    assert result["grounding"][0]["sentence"].startswith("Read 'Why We Sleep'")


def test_a_single_quoted_title_is_never_said_back_in_the_second_person():
    result = ask("What did I note about sleep?")
    assert "'Why We Sleep'" in result["text"]
    assert "Why You Sleep" not in result["text"]


def test_a_journal_entry_is_met_in_kind_and_offered_as_a_note():
    entry = "Had a long day at work today. Meetings all morning, then the launch review ran late and I skipped lunch. Feeling pretty drained honestly."
    result = ask(entry)
    assert result["shape"] == "statement"
    assert result["text"].startswith(composer_long.PHRASES["long_tired"])
    assert "Nothing" not in result["text"]
    assert result["offer"] == {"kind": "note", "label": "Save as a note", "text": entry}


def test_three_questions_are_each_answered_in_the_order_asked_without_their_connectives():
    text = ask("When is the dentist? And who owns the landing page? Also what helped me sleep?")["text"]
    labels = ["**When is the dentist?**", "**Who owns the landing page?**", "**What helped me sleep?**"]
    assert all(label in text for label in labels)
    assert [text.index(label) for label in labels] == sorted(text.index(label) for label in labels)
    assert "**And" not in text and "**Also" not in text


def test_a_part_the_notes_do_not_answer_keeps_its_place_with_its_own_no_answer():
    """The probe's dentist part was dropped: its note kept its title outside the content, which the composer never reads."""
    text = ask("Who owns the landing page? And when is the gym induction? Also what helped me sleep?")["text"]
    assert text.index("**Who owns the landing page?**") < text.index("**When is the gym induction?**") < text.index("**What helped me sleep?**")
    assert "gym induction" in text.split("**When is the gym induction?**")[1].split("**What helped")[0].lower()


def test_past_the_parts_answered_how_many_were_left_is_said():
    #: Five are answered since L-chat-632 (the owner, 2026-12-13: "any amount"); seven asked leave two.
    text = ask("When is the dentist? Who owns the landing page? What helped me sleep? When is the boiler service? "
               "What did the engineer say? Who owns the press release? When is the product launch?")["text"]
    assert text.count("?**") == composer_long.MAX_PARTS == 5
    assert text.rstrip().endswith(composer_long.PHRASES["long_left_two"])


# --- the sentence splitter -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("I saw Dr. Patel last year. When is my next check-up?", ["I saw Dr. Patel last year.", "When is my next check-up?"]),
        ("Bring snacks, e.g. fruit. Who owns the landing page?", ["Bring snacks, e.g. fruit.", "Who owns the landing page?"]),
        ("It cost 3.5 pounds. When is the dentist?", ["It cost 3.5 pounds.", "When is the dentist?"]),
        ("I was going to ask... when is the dentist?", ["I was going to ask...", "when is the dentist?"]),
        ("line one\n\n- when is the dentist\n* who owns it", ["line one", "when is the dentist", "who owns it"]),
        ('She said "Go now. Then call." and left. Who owns it?', ['She said "Go now. Then call." and left.', "Who owns it?"]),
        ("“It’s late. Very late.” Who owns it?", ["“It’s late. Very late.”", "Who owns it?"]),
        ("I didn't know. Sam's plan won't work.", ["I didn't know.", "Sam's plan won't work."]),
        ('A stray " mark. Who owns it?', ['A stray " mark.', "Who owns it?"]),
    ],
)
def test_sentences_are_cut_at_stops_outside_quotes_and_abbreviations(text, expected):
    assert composer_long.units(text) == expected


def test_a_single_sentence_is_left_exactly_as_typed():
    for question in ("when is the dentist?", 'What did I write about "Why We Sleep"?', "notes about the launch press release and the landing page owners"):
        reading = composer_long.read(question)
        assert reading.question == question and not reading.statement


def test_quoted_phrases_are_read_but_reported_speech_is_not():
    assert composer_long.quoted('What did I write about “Why We Sleep”?') == ["Why We Sleep"]
    assert composer_long.quoted("what's in 'the long walk' note") == ["the long walk"]
    assert composer_long.quoted("I didn't say it's Sam's") == []
    assert composer_long.quoted('mum said "go to bed" so when is the dentist') == []


# --- more long and quoted input ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        #: Email-style, with a greeting and a sign-off.
        ("Hi,\n\nHope you're well. Quick one: when is the dentist appointment?\n\nThanks,\nJo", "21st at 3pm"),
        #: Rambling, the ask after a comma.
        ("ok so um I was thinking about the launch and I really can't remember, who owns the landing page", "Priya owns the landing page"),
        #: A pasted paragraph, then "this".
        (
            "Magnesium glycinate is often taken before bed to improve sleep quality. Some studies suggest it reduces the time to fall asleep.\n\n"
            "What do my notes say about this?",
            "Magnesium before bed",
        ),
        #: Nested quotes in reported speech.
        ("Sam said \"Priya told me 'the landing page is late'\" - who owns the landing page?", "Priya owns the landing page"),
        #: Curly quotes around a title.
        ("What did I write about “Why We Sleep”?", "Read 'Why We Sleep'"),
        #: Apostrophes inside words.
        ("I can't find it and it's driving me mad. Who's doing the press release?", "Sam owns the press release"),
        #: A question in the middle of a paragraph.
        ("Sorting out the house today. Who owns the landing page? Anyway the cat's been sick again.", "Priya owns the landing page"),
        #: An ellipsis before the ask.
        ("I was going to ask... when is the dentist?", "21st at 3pm"),
        #: An abbreviation in the context.
        ("I saw Dr. Patel last year. When is my next check-up?", "21st at 3pm"),
        #: Reported speech in the same sentence as the ask.
        ('my mum said "you never go to the dentist" so when is my dentist appointment', "21st at 3pm"),
        #: A quote the ask points at names the subject.
        ('Priya keeps saying "the landing page". What did I write about that?', "Priya owns the landing page"),
        #: Context gives a shared term its whole name.
        ("I wrote something about the boiler service last winter. When is the service due?", "due in March"),
        #: An ask said as a want.
        ("Busy week coming up. I want to know when the dentist is", "21st at 3pm"),
        #: An order to look something up.
        ("I need the details for the launch. Tell me who owns the press release.", "Sam owns the press release"),
        #: Whitespace and line breaks everywhere.
        ("   \n\n  so   \n  who owns   the press release  \n\n ", "Sam owns the press release"),
    ],
)
def test_long_and_quoted_messages_are_answered_from_their_ask(message, expected):
    assert expected in ask(message)["text"]


def test_a_bullet_list_of_questions_is_answered_part_by_part():
    result = ask("- when is the dentist\n- who owns the landing page\n- what helped me sleep")
    assert result["shape"] == "multi"
    assert "**When is the dentist?**" in result["text"] and "**What helped me sleep?**" in result["text"]


def test_questions_on_separate_lines_without_marks_are_parts():
    assert ask("when is the dentist\nwho owns the press release")["shape"] == "multi"


def test_a_one_sentence_entry_is_a_statement_and_a_recall_said_as_one_is_not():
    assert ask("Today I finally finished the slides for the launch review and went for a long walk after work to clear my head")["shape"] == "statement"
    assert ask("I think I wrote something down about the boiler service last winter, I can't remember the month")["shape"] != "statement"


def test_a_good_day_is_met_as_one_and_a_not_good_one_is_not():
    assert ask("Went for a long run this morning and then had lunch with Sam. Really great day overall.")["text"].startswith(composer_long.PHRASES["long_good"])
    assert not ask("Went to the shops and then cleaned the flat for hours. Not a great day honestly.")["text"].startswith(composer_long.PHRASES["long_good"])


def test_a_professional_voice_is_offered_the_note_plainly():
    text = ask("Finished the quarterly report today. Sent it to the team and booked the review for Thursday afternoon.", voice="professional")["text"]
    assert text.endswith(composer_long.PHRASES["long_save_pro"].strip())


def test_a_150_word_paragraph_with_its_question_last_is_answered():
    story = (
        "This week has been a lot. On Monday the train was late and I missed the stand-up, then on Tuesday the heating went off again "
        "and I spent the evening on hold. Wednesday was better: I cooked a proper dinner and read for an hour before bed. "
    ) * 3
    message = story + "Anyway, the reason I'm asking is that the launch is coming up fast. Who owns the landing page?"
    assert 140 <= len(message.split()) <= 200
    assert "Priya owns the landing page" in ask(message)["text"]


def test_a_300_word_message_is_composed_quickly():
    """The budget is the composer's own work on a long message, so what is not its work is taken out
    (L-chat-935, 4 s on a CI leg where it takes 5 ms): the warm-up reads the long message itself, not
    the short question, because the long path compiles patterns the short one never reaches; and the
    collector is off for the timed call, because a full collection over a worker's heap 40 minutes
    into a run is billed to whatever thread allocated last. The 2 s cap is unchanged."""
    import gc

    filler = "Spent the morning tidying the flat and sorting the post, then walked to the shops for bread and milk. " * 16
    message = filler + "When is the dentist?"
    assert len(message.split()) >= 300
    composer.compose(message, NOTES, today=TODAY)  # warm every reader the long path reaches
    gc.collect()
    gc.disable()
    try:
        with cpu_time() as spent:
            result = composer.compose(message, NOTES, today=TODAY)
    finally:
        gc.enable()
    assert spent.took < 2.0, f"{spent.took:.2f} s; {spent.why}"
    assert "21st at 3pm" in result["text"]


def test_the_models_retrieval_searches_the_same_reading():
    """CHAT_PLAN decision 75: the notes a model reads are found by the same reading."""
    assert composer_long.focus("I'm trying to remember something. Who owns the press release?") == "Who owns the press release?"
    assert composer_long.focus("who owns the press release") == "who owns the press release"


def test_the_route_searches_the_focused_question(monkeypatch, app_state):
    #: `app_state` points the app at a temp data dir: the route reads its config before the search (the repo-data guard).
    from types import SimpleNamespace

    from tessellate.api import chat_service  # noqa: F401  # `_cs()` reads it from sys.modules
    from tessellate.api import chat_service_retrieve as retrieve

    seen: list[str] = []

    def stop(session, question, *args, **kwargs):
        seen.append(question)
        raise RuntimeError("stop")

    monkeypatch.setattr(retrieve.search_manager, "retrieve_detailed", stop)
    monkeypatch.setattr(retrieve, "_glossary", lambda session: {})
    found = SimpleNamespace()
    with pytest.raises(RuntimeError):
        retrieve._search_notes(None, "I'm trying to remember something. Who owns the press release?", found, [], None, None)
    assert seen and "remember" not in seen[0] and "press release" in seen[0]


# --- a title kept in the title field (L-chat-427) ---------------------------------------------------

TITLED = [{"id": 9, "title": "Dentist", "content": "Check-up booked for the 21st at 3pm with Dr Patel. Bring the insurance card.", "created_at": "2026-12-01T10:00:00", "tags": []}, *NOTES[1:]]


def test_a_note_titled_only_in_its_title_field_is_found_and_named():
    result = composer.compose("when is my dentist appointment", TITLED, today=TODAY)
    assert "21st at 3pm" in result["text"] and "Dentist" in result["text"]


def test_a_title_field_note_is_found_inside_a_long_message():
    question = 'my mum said "you never go to the dentist" lol. when is my dentist appointment'
    result = composer.compose(question, TITLED, today=TODAY)
    assert "21st at 3pm" in result["text"]
    assert "mum" not in result["text"]


def test_a_title_already_in_the_body_is_not_doubled():
    notes = [{"id": 1, "title": "Dentist", "content": "# Dentist\nCheck-up on the 21st.", "created_at": "2026-12-01T10:00:00", "tags": []}]
    from tessellate.ai import composer_frame

    assert composer_frame.with_titles(notes)[0] is notes[0]
