"""L-chat-8503: an answer about a subject reads as one short piece grouped by theme, not a run of "You wrote “...”".

The notes are invented. What is pinned: no stock line opens or joins it, each theme is told in one place, the subject's
name is said once a sentence and not once a fact, every sentence is cited to its note, and a note that is only the
subject's name is neither the answer nor counted."""

from __future__ import annotations

import re
from datetime import date

import pytest

from tessellate.ai import composer_digest, composer_oneword, composer_overview, composer_piece

TODAY = date(2026, 12, 26)
PRIYA = [
    "Priya prefers the morning slot for the planning call.",
    "# Priya\n\nPriya leads the Harbour project. Her sister is Anjali.",
    "Priya's birthday is 14 May. She likes dark chocolate.",
    "Priya",
    "Priya said the Harbour launch moves to 9 February.",
]
ALLOTMENT = [
    "# Allotment\n\nPlan for the allotment: potatoes in bed one, beans in bed two.",
    "The allotment shed needs a new lock.",
    "Bought seed potatoes for the allotment.",
    "The allotment rent is 45 a year, due in March.",
    "Swapped plot tips with Omar at the allotment, he grows leeks.",
]


def _notes(bodies: list[str]) -> list[dict]:
    return [{"id": i, "source_id": i, "content": body, "created_at": "2026-12-26T09:00:00", "tags": [], "score": 1.0} for i, body in enumerate(bodies, 1)]


def _ask(question: str, bodies: list[str]) -> dict:
    said = composer_digest.answer(question, _notes(bodies), today=TODAY)
    assert said, question
    return said


@pytest.mark.parametrize("question", ["what do I know about Priya?", "tell me about Priya", "Priya", "summarise what I know about Priya"])
def test_a_person_is_told_as_one_short_piece(question):
    text = _ask(question, PRIYA)["text"]
    assert not re.search(r"you wrote|You have|There are|just that one word|The other is", text, re.I), text
    for fact in ("leads the Harbour project", "sister is Anjali", "Harbour launch moves to 9 February", "birthday is 14 May", "likes dark chocolate", "prefers the morning slot"):
        assert text.count(fact) == 1, (fact, text)
    #: The two facts on the Harbour project stand together.
    first = text.split("\n\n")[0]
    assert "leads the Harbour project" in first and "Harbour launch" in first
    assert len(text) < 330, text


@pytest.mark.parametrize("question", ["tell me about the allotment", "what do I know about the allotment", "tell me everything about the allotment"])
def test_a_place_is_told_by_theme_and_not_by_the_order_the_notes_were_written(question):
    text = _ask(question, ALLOTMENT)["text"]
    assert not re.search(r"you wrote|late December|After that|Soon after|note says", text), text
    assert "You bought seed potatoes" in text and "you swapped plot tips with Omar" in text.replace("You swapped", "you swapped")
    first = text.split("\n\n")[0]
    assert "potatoes in bed one" in first and "seed potatoes" in first, "the two on what is planted stand together"


def test_every_sentence_of_the_piece_is_cited_to_the_note_that_says_it():
    result = _ask("tell me about Priya", PRIYA)
    bodies = dict(enumerate(PRIYA, 1))
    assert {r["note_id"] for r in result["grounding"]} == {1, 2, 3, 5}
    for row in result["grounding"]:
        assert row["sentence"].rstrip(".") in result["text"], row
        assert row["source"].rstrip(".") in bodies[row["note_id"]], row


def test_a_sentence_that_leans_on_the_one_before_brings_it():
    text = _ask("tell me about Priya", [*PRIYA, "Harbour project: the budget is 12,000. Priya signs it off."])["text"]
    assert "the budget is 12,000. Priya signs it off" in text, text


def test_a_note_to_oneself_and_slang_keep_their_own_words():
    text = _ask("tell me about the kiln", [
        "Call the kiln man about the thermostat.", "The kiln takes nine hours to cool.", "kiln glaze is gonna be sooo good lol", "The kiln shelf holds twelve mugs.",
    ])["text"]
    assert "“Call the kiln man about the thermostat”" in text
    assert "kiln glaze is gonna be sooo good lol”" in text.replace("Kiln glaze", "kiln glaze"), "a quote that opens a sentence takes its capital"
    assert "The kiln takes nine hours to cool" in text and "holds twelve mugs" in text


def test_a_long_subject_stays_short_and_the_rest_is_a_press_away():
    bodies = [f"The harbour {thing} by the old north slipway still needs {what} before spring." for thing, what in (
        ("wall", "new stone"), ("lamp", "a bulb"), ("gate", "oil"), ("crane", "a driver"), ("kiosk", "paint"), ("ramp", "sand"),
        ("office", "a printer"), ("ferry", "fuel"), ("jetty", "planks"), ("chart", "a frame"))]
    result = _ask("tell me about the harbour", bodies)
    folded = result["support"]["more"]["lines"]
    assert len(folded) > 1 and result["text"].count("needs") == 10, "every note is told, some of them behind Show more"
    assert len(result["text"].split()) - len(" ".join(folded).split()) <= 80, "a piece is read in a few seconds"


def test_a_note_of_one_word_is_the_answer_only_when_nothing_else_says_it():
    alone = [{"id": 1, "content": "Milk"}, {"id": 2, "content": "The van is due in March."}]
    more = [*alone, {"id": 3, "content": "The milk float comes at six."}]
    assert composer_oneword.named("what do I know about milk", alone)["id"] == 1
    assert composer_oneword.named("what do I know about milk", more) is None
    assert composer_oneword.named("what is the milk note", more)["id"] == 1, "asked for by the word note, it is the note"


@pytest.mark.parametrize(("question", "subject"), [
    ("summarise what I know about Priya", "Priya"), ("tell me everything about the allotment", "allotment"), ("catch me up on Priya", "Priya"),
    ("give me a summary of the allotment", "allotment"), ("recap Priya", "Priya"), ("give me a summary of my week", None), ("summarise today", None),
])
def test_every_way_of_asking_for_a_subject_whole_reads_all_its_notes(question, subject):
    assert composer_overview.topic(question) == subject
    if subject:
        bodies = PRIYA if subject == "Priya" else ALLOTMENT
        assert _ask(question, bodies)["text"] == _ask(f"what do I know about {'the ' if subject == 'allotment' else ''}{subject}?", bodies)["text"]


def test_a_bare_name_asks_for_all_there_is_and_a_question_does_not():
    assert composer_overview.named_alone("Priya") == "Priya" and composer_overview.named_alone("the allotment") == "the allotment"
    assert composer_overview.named_alone("what now") is None and composer_overview.named_alone("when is the kiln free on Monday") is None


def test_a_club_that_meets_is_a_fact_and_a_thing_to_buy_is_on_the_list():
    said = _ask("what do I know about books?", ["Book club meets the first Tuesday about books.", "Buy two books for Omar.", "Books go back to the library on Fridays."])["text"]
    assert "Book club meets" in said and "“Book club" not in said, said
    assert "To do: “Buy two books for Omar”." in said, said


def test_a_note_named_for_a_person_keeps_their_name_and_all_it_opens_on():
    said = _ask("who is Omar?", ["# Omar\n\nMet at the pottery fair. He grows leeks. Likes strong tea.", "Omar to bring the ladder.", "# Gift ideas\n\nOmar: a tea tin. Lena: gloves."])["text"]
    assert said.startswith("Omar: met at the pottery fair. He grows leeks."), said
    assert "Your Gift ideas note has Omar: a tea tin." in said, said


def test_a_word_that_only_looks_like_the_subject_is_not_told():
    said = _ask("what do I know about running?", ["Running shoes are due a change.", "Running plan has three days a week.", "What the notes leave out is hosting.\n- PaaS runs your code\n- IaaS rents servers"])["text"]
    assert "hosting" not in said and "PaaS" not in said, said


def test_a_piece_from_several_notes_is_never_dressed_with_whose_words_they_are():
    from tessellate.ai import persona_vary

    quotes = ["Priya leads the Harbour project", "Priya prefers the morning slot"]
    piece = ". ".join(quotes) + ".\n\nHer birthday is 14 May."
    assert persona_vary.reword(piece, key="a chat", quotes=quotes) == (piece, "")
    assert persona_vary.reword(f"{quotes[0]}.", key="a chat", quotes=quotes[:1])[1] == "found"


def test_a_line_said_on_its_own_says_whose_it_is():
    assert _ask("what do I know about dark chocolate?", ["Priya's birthday is 14 May. She likes dark chocolate.", "The kiln takes nine hours."])["text"].startswith("Priya likes dark chocolate.")


def test_a_note_that_is_only_the_name_does_not_answer_for_the_rest(client, session):
    from tessellate.entry import manager
    from tests.test_composer_route_688 import _ask as route

    for body in ("Priya", *PRIYA):
        manager.create_entry(session, body)
    session.commit()
    for asked in ("summarise Priya", "what's up with Priya?"):
        said = route(client, asked, history=[])["text"]
        assert "only a title" not in said and "From your" not in said and said.startswith("Priya leads the Harbour project"), said


@pytest.mark.parametrize(("said", "asks"), [("and her birthday?", "What is Priya's birthday?"), ("and his job?", "What is Priya's job?"), ("and the flights?", "What are the flights for Priya?")])
def test_a_part_asked_of_a_person_is_theirs(said, asks):
    from tessellate.ai import composer

    before = [{"question": "who is Priya", "answer": "Priya leads the Harbour project.", "frame": {"note_ids": [1], "subject": "Priya", "person": "Priya", "ask": "who is Priya"}}]
    assert composer.follow_on(said, before).question == asks


def test_a_list_named_for_the_subject_is_told_and_what_is_ticked_is_not():
    said = _ask("what do I know about Tokyo", ["# Packing for Tokyo\n\n- passport\n- rail pass\n- umbrella", "# Tokyo trip\n\nFlights leaving 3 April. Staying in Shinjuku for six nights",
                "Tokyo has great ramen", "# Tokyo jobs\n\n- [x] book flights\n- [ ] get yen\n- [ ] buy a sim"])["text"]
    assert "Packing for Tokyo: passport, rail pass and umbrella." in said, said
    assert "Tokyo jobs, still to do: get yen and buy a sim." in said and "book flights" not in said, said


def test_her_again_is_not_the_second_one():
    from tessellate.ai import composer_follow_rank

    assert composer_follow_rank.items_said("Priya Shah: PM on Harbor. Her birthday is 4 June. Priya will own the move.") == []
    assert composer_follow_rank.items_said("You applied to PwC in May. You applied to Deloitte in June.") == ["PwC", "Deloitte"]


def test_what_else_after_everything_was_told_is_not_the_notes_again(client, session):
    from tessellate.entry import manager
    from tests.test_composer_route_688 import _ask as route

    for body in PRIYA:
        manager.create_entry(session, body)
    session.commit()
    first = route(client, "tell me about Priya", history=[])
    chips = [q for event in first["grounding"] for q in event["next"]]
    assert chips and not any("else" in q for q in chips), chips
    turns = [{"question": "tell me about Priya", "answer": first["text"]}]
    said = route(client, "What else have I saved about Priya?", history=turns)["text"]
    assert "all your notes say" in said and "You wrote" not in said, said
    #: On its own, or after a question about one thing of hers, it asks for all of it.
    for before in ([], [{"question": "when is Priya's birthday", "answer": "Priya's birthday is 14 May."}]):
        said = route(client, "What else have I saved about Priya?", history=before)["text"]
        assert "leads the Harbour project" in said and "You wrote" not in said, said


def test_tell_me_more_is_never_a_note_to_make(client, session):
    from tessellate.entry import manager
    from tests.test_composer_route_688 import _ask as route

    for body in PRIYA:
        manager.create_entry(session, body)
    session.commit()
    first = route(client, "tell me about Priya", history=[])["text"]
    assert "note about more" not in str(route(client, "tell me more", history=[{"question": "tell me about Priya", "answer": first}]))


def test_a_note_that_opens_on_the_subject_and_a_colon_is_told_past_its_first_sentence():
    said = _ask("what do I know about Japan", ["Japan trip: Tokyo 4 nights, Kyoto 3 nights. Flights booked for 10 March.", "Kyoto in Japan: tea ceremony in Gion", "Save for Japan"])["text"]
    assert "Flights booked for 10 March" in said, said


def test_a_count_of_things_is_no_fact_told():
    from tessellate.ai import told_facts

    for asked in ("my two runs side by side", "number of work notes", "count my work notes", "my work notes"):
        assert told_facts.facts(asked) == [], asked
    assert told_facts.facts("Priya runs the Harbour team now")


MORE_PRIYA = [
    *PRIYA, "Ask Priya about the budget for the Harbour banners.", "Lunch with Priya at the new Thai place, she had the green curry.", "Priya lent me her copy of The Overstory.",
    "I promised Priya I'd send the budget on Friday.", "Priya is moving to Leith in March.", "Priya's train gets in at 10:40 on Tuesday.", "Priya and Tom disagree about the venue.",
]


@pytest.mark.parametrize("question", ["what do I know about Priya?", "who is Priya?", "tell me about Priya", "Priya"])
def test_a_subject_of_many_notes_is_told_by_theme_too(question):
    """Past seven notes it was "Priya comes up in twelve notes." and one line after another opening on her name."""
    result = _ask(question, MORE_PRIYA)
    text, folded = result["text"], result["support"]["more"]["lines"]
    shown = text
    for line in folded:
        shown = shown.replace(line, "")
    assert "comes up in" not in text and not re.search(r"you wrote|You have \w+ notes", text), text
    first = text.split("\n\n")[0]
    assert "leads the Harbour project" in first and first.count("Priya ") <= 3, first
    assert len(shown.split()) <= composer_piece.WORDS + 10, shown
    for fact in ("birthday is 14 May", "moving to Leith", "The Overstory", "send the budget", "disagree about the venue", "10:40"):
        assert text.count(fact) == 1, (fact, text)
    assert {r["note_id"] for r in result["grounding"]} >= {2, 3, 1, 5, 6, 8, 9, 10}
    assert text.index("Harbour launch moves") < text.index("To do: “Ask Priya about the budget"), "what is to do follows what is known"


@pytest.mark.parametrize("question", ["what do I know about Priya?", "tell me about Priya", "Priya"])
def test_a_reminder_about_them_is_told_and_is_not_a_note(client, session, question):
    from tessellate.entry import manager
    from tests.test_composer_route_688 import _ask as route

    for body in MORE_PRIYA:
        manager.create_entry(session, body)
    session.commit()
    client.post("/reminders", json={"text": "call Priya about the hall", "due_at": "2099-01-04T09:00:00"})
    said = route(client, question, history=[])["text"]
    assert said.startswith("Priya leads the Harbour project. Her sister is Anjali."), said
    assert not re.search(r"\d+ notes|comes up in|You wrote|First mentioned", said), said
    assert "You have a reminder to call Priya about the hall, 4 January 2099." in said, said


def test_what_the_notes_say_is_told_and_the_notes_themselves_are_listed():
    assert _ask("what do my notes say about the allotment", ALLOTMENT)["text"] == _ask("what do I know about the allotment", ALLOTMENT)["text"]


def test_a_document_is_told_and_a_board_is_named_beside_the_notes():
    """One board among ten notes sent the whole answer back to "You wrote “...”" a dozen times (showcase notebook, "what do I
    know about Harbor?"): a board's labels say nothing in a sentence, so it is named with its link, and the notes are told."""
    rows = _notes(PRIYA) + [
        {"id": 90, "source_id": 7, "kind": "document", "title": "Launch brief", "content": "# Launch brief\n\nPriya signs off the launch budget.", "created_at": "2026-12-26T09:00:00", "tags": [], "score": 1.0},
        {"id": 91, "source_id": 3, "kind": "board", "title": "Priya launch plan", "content": "# Priya launch plan\n\n- Priya brief\n- Store page", "created_at": "2026-12-26T09:00:00", "tags": [], "score": 1.0},
    ]
    result = composer_digest.answer("what do I know about Priya?", rows, today=TODAY)
    text = result["text"]
    assert "You wrote" not in text and "leads the Harbour project" in text, text
    assert "signs off the launch budget" in " ".join([text, *((result.get("support") or {}).get("more") or {}).get("lines", [])]), text
    assert "the document [**Launch brief**](#/docs/7)" in text and "the board [**Priya launch plan**](#/library/board/3)" in text, text
    assert {("board", 3), ("document", 7)} <= {(r.get("kind"), r["note_id"]) for r in result["grounding"]}
