"""When a thing in one's life happened is quoted from the note that tells it (ai/told_when.py).

"How long have we had the dog" found nothing where a note said "We got a dog today", and "when did we go to Porto" named
the trip home. Where no older reader says when it was, the answer is the note's own sentence with the day the note was
written, and the notes that speak of the same thing stand together in date order. The checks read such an answer whole:
outside the quote marks there is only a note's own day and how long ago it was written.
"""

from __future__ import annotations

import re
import time
from datetime import date, datetime

import pytest

from tessellate.ai import told_when
from tessellate.api import chat_extra
from tessellate.core import crypto, database, vault
from tessellate.core.calendar_words import day_said
from tessellate.core.database import Entry
from tessellate.entry import manager
from tests._clock import pin_clock
from tests._told_when_cases import CASES, LEADS
from tests.test_composer_frame_1110 import _talk
from tests.test_private_run_history_3094 import _private_space
from tests.test_private_sealed_columns import PASSWORD

NOW = datetime(2026, 12, 26, 12, 0)
#: How an answer may be built once each quote is an “”: nothing else is said, so no day of the thing itself can be.
_LINK = r"(?P<{0}>\[(?:Your n|N|n)ote(?: “”)? of (?P<{0}day>[^\]]+)\]\(#/notes/(?P<{0}id>\d+)\))(?:, changed on [^,:]+)?"
_AGO = r"(?P<{0}ago>today|yesterday|\d+ days ago(?:, about [\w ]+ (?:weeks?|months?|years?))?)"
_ONE = re.compile(rf"{_LINK.format('a')},? says “”\.? You (?:wrote that|added that note) {_AGO.format('a')}\.")
_NEAR = re.compile(rf"The (?:nearest|earliest that comes near) is your {_LINK.format('a')}: “”\.? "
                   rf"You (?:wrote that|added that note) {_AGO.format('a')}\.")
_ROW = re.compile(rf"- {_LINK.format('a')}, (?:written|added) {_AGO.format('a')}: “”\.?")
_MORE = re.compile(r"(?:One more note mentions|\w+ more notes mention) it\.")


def _row(number: int, written: str, text: str, **more) -> dict:
    return {"id": number, "content": text, "created_at": datetime.fromisoformat(written), "edited_at": None, "brought": False, **more}


def _said(question: str, *notes: tuple[str, str], **more) -> str:
    ask = told_when.read(question)
    assert ask is not None, question
    rows = [_row(i, day, text, **more) for i, (day, text) in enumerate(notes, 1)]
    found = told_when.answer([ask, *told_when.also_called(ask, rows)], rows, NOW)
    return found[0] if found else ""


def _shown(said: str, written: dict[int, date]) -> list[int]:
    """The notes an answer shows, once each part of it is only a quote, a note's own day and the count from that day."""
    top, *after = re.sub(r"“[^”]*”", "“”", said).split("\n\n")
    one = _ONE.fullmatch(top) or _NEAR.fullmatch(top)
    blocks = [[one]] if one else []
    if not one:
        assert top == "Your notes say, oldest first:", said
        after = ["Also in your notes:", *after]
    while after and after[0] == "Also in your notes:":
        blocks.append([_ROW.fullmatch(line) for line in after[1].split("\n")])
        after = after[2:]
    parts = [part for block in blocks for part in block]
    assert all(parts) and (not after or len(after) == 1 and _MORE.fullmatch(after[0])), said
    for part in parts:
        day = written[int(part["aid"])]
        gap = (NOW.date() - day).days
        assert part["aday"] == day_said(day, NOW.date()), said
        assert part["aago"].split(",")[0] == {0: "today", 1: "yesterday"}.get(gap, f"{gap} days ago"), said
    shown = [int(part["aid"]) for part in parts]
    assert len(set(shown)) == len(shown) <= 3, said
    for block in blocks:
        days = [written[int(part["aid"])] for part in block]
        assert days == sorted(days), said
    return shown


def _bare(text: str) -> str:
    return re.sub(r"\W", "", text)


@pytest.mark.parametrize("question, plain, notes", CASES)
def test_an_answer_is_the_notes_words_and_no_day_of_its_own(question, plain, notes):
    said = _said(question, *notes)
    if not said:
        assert not plain, "the note that says it was not found"
        return
    shown = _shown(said, {i: date.fromisoformat(day) for i, (day, _) in enumerate(notes, 1)})
    for quote in re.findall(r"“([^”]*)”", said):
        assert any(_bare(quote.rstrip("…")) in _bare(text) for _, text in notes), quote
    assert not plain or not said.startswith("The ") and shown, said


def test_later_notes_on_the_same_thing_stand_beside_the_first():
    #: Two of the reviewers' later notes name neither the thing nor the doing ("Took it back the next morning"): words alone cannot join them.
    missed = []
    for question, _, notes in CASES:
        said = _bare(_said(question, *notes)) if len(notes) > 1 else ""
        missed += [text for _, text in notes if said and _bare(text)[:20] not in said]
    assert sorted(missed) == ["Took it back the next morning, still employed.", "We've had Biscuit since January."]


@pytest.mark.parametrize("day, ago", [
    ("2026-12-26", "today"), ("2026-12-25", "yesterday"), ("2026-12-24", "2 days ago"), ("2026-11-26", "30 days ago"),
    ("2026-06-03", "206 days ago, about seven months"), ("2025-12-26", "365 days ago, about one year"), ("2023-12-20", "1,102 days ago, about three years"),
])
def test_the_count_is_the_notes(day, ago):
    said = _said("when did we move house", (day, "We moved house today."))
    year = "" if day.startswith("2026") else f" {day[:4]}"
    assert said.startswith("[Your note of ") and f"{year}](#/notes/1) says “We moved house today.” You wrote that {ago}." in said, said


def test_an_ending_and_a_correction_are_on_the_screen():
    said = _said("how long have we had the dog", ("2026-02-01", "We got a dog today."), ("2026-11-20", "The dog died this morning."))
    assert said == ("Your notes say, oldest first:\n\n"
                    "- [Note of 1 February](#/notes/1), written 328 days ago, about eleven months: “We got a dog today.”\n"
                    "- [Note of 20 November](#/notes/2), written 36 days ago: “The dog died this morning.”")
    said = _said("when did we move house", ("2026-06-03", "We moved house today."), ("2026-06-05", "Actually it was the 2nd that we moved, not the 3rd."))
    assert "not the 3rd.”" in said


def test_a_passing_mention_is_no_part_of_the_story():
    said = _said("how long have we had the dog", ("2026-02-01", "We got a dog today."), ("2026-11-20", "The dog died this morning."),
                 ("2026-11-25", "The dog was not in my dream again."),
                 ("2026-12-01", "Still no other dog."), ("2026-12-02", "Back past the dog park, only once."))
    #: The rest are counted, no longer passed over in silence: which note is meant is the reader's to say.
    assert said.count("\n- ") == 2 and "died this morning" in said and said.endswith("Three more notes mention it."), said
    #: However many later notes hold the words, the ending keeps its place.
    said = _said("how long have we had the dog", ("2026-02-01", "We got a dog today."), ("2026-03-20", "The dog died this morning."),
                 *((f"2026-0{m}-05", f"Got dog food for Ama, bag {m}.") for m in range(4, 9)))
    assert "died this morning" in said and "bag 8" in said and said.endswith("Four more notes mention it."), said


def test_a_name_the_notes_give_the_thing_is_the_thing():
    notes = ("2026-03-10", "We got a dog today."), ("2026-05-01", "Biscuit is our dog, a beagle."), ("2026-09-20", "We've had Biscuit since January.")
    for question in ("how long have we had Biscuit", "when did we get the dog"):
        said = _said(question, *notes)
        assert "We got a dog today." in said and "since January" in said, said


def test_many_notes_show_three_and_say_how_many_more():
    visits = [(f"2026-0{m}-01", f"Saw Sam today, visit {m}.") for m in range(1, 7)]
    said = _said("when did I see Sam", *visits)
    assert said.count("\n- ") == 3 and "visit 1." in said and "visit 6." in said and said.endswith("Three more notes mention it."), said
    last = _said("when did I last see Sam", *visits)
    assert "visit 6." in last and "\n- " not in last, last


def test_a_note_is_named_by_its_heading_and_says_when_it_was_changed_or_brought_in():
    said = _said("when did we move house", ("2026-06-03", "# Novel\n\nWe moved house today."), edited_at=datetime(2026, 7, 1, 9))
    assert said.startswith("[Your note “Novel” of 3 June](#/notes/1), changed on 1 July, says “We moved house today.”"), said
    assert "You added that note 206 days ago" in _said("when did we move house", ("2026-06-03", "We moved house today."), brought=True)


def test_words_that_look_like_a_link_or_a_quote_stay_inside_the_quote():
    said = _said("when did we move house", ("2026-06-03", "Kofi wrote “We moved house](x) [y](javascript:1) today” to all."))
    assert said.count("](") == 1 and said.count("“") == said.count("”") == 1, said


def test_a_to_do_is_shown_with_its_box():
    #: It was left out, and the answer then said the notes were silent on it: the open box says it is not done.
    said = _said("when did I book the van", ("2026-06-03", "- [ ] book the van"))
    #: Moved 2026-12-27: an open to-do says when nothing was done, so it is named without a day of its own.
    assert "It is still open in your" in said, said


@pytest.mark.parametrize("question, lead, notes", LEADS)
def test_the_note_that_tells_it_leads_and_the_rest_are_beside_it(question, lead, notes):
    said = _said(question, *notes)
    assert said, "the notes were not found"
    _shown(said, {i: date.fromisoformat(day) for i, (day, _) in enumerate(notes, 1)})
    quotes = re.findall(r"“([^”]*)”", said)
    if not lead:
        assert said.startswith("The "), said
        return
    assert said.startswith("[Your note of ") and quotes[0] == lead, said
    assert len(quotes) == len(notes) or "last" not in question and lead[0] == "☑", said


def test_a_thousand_mentions_are_counted_not_read_one_by_one():
    ask = told_when.read("when did I last walk the dog")
    rows = [_row(i, f"20{10 + i // 360:02d}-{i // 30 % 12 + 1:02d}-{i % 28 + 1:02d}", f"Fed the dog, bag {i}. " + "Rain again. " * 60) for i in range(2000)]
    rows.append(_row(2001, "2026-12-01", "Walked the dog."))
    started = time.perf_counter()
    said = told_when.answer([ask], rows, NOW)[0]
    assert "“Walked the dog.”" in said and time.perf_counter() - started < 0.6, said


@pytest.mark.parametrize("question", [
    "when did I write it", "when did I last edit this note", "when is the wedding", "when did I add the board", "when did I make this",
    "how long is the report",
    "when did they say it", "when did I run 5 km", "when do I get paid", "what did we move", "when was the war", "when did I run my fastest pace",
    "how long have I been learning Spanish",
])
def test_other_readers_questions_are_left_to_them(question):
    assert told_when.read(question) is None


def test_a_long_note_is_read_in_line_with_its_length():
    ask = told_when.read("how long have we had the dog")
    for piece in ("dog ", "have dog a", "We have had dog, ", "a\n", "Aa is my ", "“[(", "dog. ", "- [ ] dog\n"):
        note = _row(1, "2026-06-03", piece * (40_000 // len(piece)))
        started = time.perf_counter()
        told_when.also_called(ask, [note])
        told_when.answer([ask], [note], NOW)
        assert time.perf_counter() - started < 3, piece


# Through the chat, as asked in the app with no model.


@pytest.fixture
def keep(session, monkeypatch):
    pin_clock(monkeypatch, NOW)

    def _keep(text: str, day: str = "2026-06-03", **columns) -> Entry:
        entry = manager.create_entry(session, text)
        entry.created_at = entry.updated_at = datetime.fromisoformat(f"{day}T10:00")
        for name, value in columns.items():
            setattr(entry, name, value)
        session.commit()
        return entry

    return _keep


def _chat(client, question: str) -> str:
    return _talk(client, [question])[0]["text"]


def _told(session, question: str) -> str:
    events = chat_extra.told_when_events(session, question, NOW)
    return events[0]["delta"] if events else ""


@pytest.mark.parametrize("question, day, text, said", [
    ("when did we go to Porto", "2026-06-01", "Flew to Porto today. Flight was late.", "On 1 June"),
    ("when did we replace the gutters", "2026-06-03", "We replaced the gutters on 3 February.", "3 February"),
    ("when did I lose my keys", "2026-06-08", "Lost my keys on the bus last week.", "in the week of 1 June, about seven months ago"),
])
def test_an_answer_that_says_when_is_kept(client, keep, question, day, text, said):
    keep(text, day)
    answer = _chat(client, question)
    assert said.lower() in answer.lower() and "Your note of" not in answer, answer


@pytest.mark.parametrize("question, tells, notes", [
    ("how many days since I watered the orchid", "Watered the orchid again.", [("2026-10-01", "Watered the orchid."), ("2026-10-12", "Watered the orchid again.")]),
    ("how long have I been off sugar", "No sugar in my tea since 1 September.", [("2026-10-01", "No sugar in my tea since 1 September.")]),
    ("when did I call the bank", "Rang the bank and fixed the mortgage rate.",
     [("2026-10-20", "Meant to call the bank about the mortgage, didn't get round to it."), ("2026-10-28", "Rang the bank and fixed the mortgage rate.")]),
])
def test_an_answer_that_leaves_the_day_out_gives_way_to_the_note(client, keep, question, tells, notes):
    for day, text in notes:
        keep(text, day)
    answer = _chat(client, question)
    assert f"“{tells}”" in answer and "ote of " in answer, answer


def test_what_is_past_is_never_said_as_still_to_come(client, keep):
    keep("Booked the chimney sweep for 2 July.", "2026-06-15")
    keep("Sweep cancelled, van broke down.", "2026-07-02")
    answer = _chat(client, "when did the sweep come")
    assert "Sweep cancelled" in answer and ", in " not in answer, answer


def test_a_document_that_says_when_is_read(client, keep):
    keep("Soup and the crossword.")
    client.post("/documents", json={"title": "House log", "content": "I replaced the gutters on 3 February 2026."})
    assert "3 February" in _chat(client, "when did I replace the gutters")


def test_a_thing_made_is_no_plan_to_make_it(client, keep):
    keep("Made risotto for the first time. Came out well.")
    assert _chat(client, "have I ever made risotto").startswith("Yes, ")


def test_the_notes_are_shown_and_linked(session, keep):
    first, last = keep("We got a dog today."), keep("The dog died this morning.", "2026-11-20")
    keep("Soup and the crossword.", "2026-07-01")
    for question in ("how long have we had the dog?", "when did we get the dog?", "how long ago did we get the dog", "how long is it since we got the dog"):
        said = _told(session, question)
        assert _shown(said, {first.id: date(2026, 6, 3), last.id: date(2026, 11, 20)}) == [first.id, last.id], said


def test_a_follow_on_keeps_the_note(client, keep):
    keep("We moved house today. The van was late because of the rain.")
    said = _talk(client, ["when did we move house", "why was the van late", "open that note"])
    assert said[0]["frame"]["note_ids"] and "rain" in said[1]["text"] and "#/notes/" in said[2]["text"]


@pytest.mark.parametrize("question", ["when did we move house", "how long ago did we move house", "how long since we moved house"])
@pytest.mark.parametrize("hidden", [{"is_private": True}, {"is_deleted": True}, {"archived_at": NOW}, {"is_draft": True}], ids=lambda h: next(iter(h)))
def test_a_note_out_of_sight_gives_nothing(session, keep, hidden, question):
    keep("We moved house today. Zanzibar crates everywhere.", **hidden)
    keep("Soup and the crossword.", "2026-07-01")
    assert _told(session, question) == ""


def test_a_note_of_another_space_gives_nothing(client, keep):
    made = client.post("/spaces", json={"name": "Quiet"}).json()["id"]
    keep("We moved house today. Zanzibar crates everywhere.", workspace_id=made)
    body = {"question": "when did we move house", "notes_only": True}
    here = client.post("/chat/stream", json=body, headers={"X-Workspace-ID": "default"}).text
    there = client.post("/chat/stream", json=body, headers={"X-Workspace-ID": made}).text
    assert "Zanzibar" not in here
    assert "Zanzibar" in there


def _sealed(client, session, space: str, text: str, day: str = "2026-06-03") -> Entry:
    """A note written inside a private space: its text is encrypted where it lies."""
    made = client.post("/entries", json={"content": text}, headers={"X-Workspace-ID": space})
    assert made.status_code in (200, 201), made.text
    with database.impersonate_workspace(session, space):
        entry = session.get(Entry, made.json()["id"])
        assert crypto.is_encrypted(entry.content) and entry.is_private
        entry.created_at = entry.updated_at = datetime.fromisoformat(f"{day}T10:00")
        session.commit()
    return entry


def _signed_in(client) -> str:
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    return token


def _streamed(client, question: str, space: str = "default") -> str:
    """Everything the page is sent: the answer and its sources."""
    return client.post("/chat/stream", json={"question": question, "notes_only": True}, headers={"X-Workspace-ID": space}).text


def test_a_private_space_answers_inside_it_and_gives_nothing_locked(client, session, keep, caplog):
    with vault.acting_for(_signed_in(client)):
        space = _private_space(client)
        _sealed(client, session, space, "We got a dog today. Zanzibar crates everywhere.")
        inside = _streamed(client, "how long have we had the dog", space)
        assert "You wrote that 206 days ago" in inside and "Zanzibar" in inside, inside
        assert "Zanzibar" not in _streamed(client, "how long have we had the dog")
        locked = client.post("/private-spaces/lock")
        assert locked.status_code == 200
        for question in ("how long have we had the dog", "when did we get the dog"):
            assert "Zanzibar" not in _streamed(client, question) + _streamed(client, question, space)
    assert "Zanzibar" not in caplog.text


def test_a_week_named_in_the_question_is_the_notes_of_that_week(client, keep):
    keep("Missed the bus today.", "2026-11-03")
    keep("Missed the bus today, soaked.", "2026-12-16")
    said = _chat(client, "when did I miss the bus last week")
    assert "soaked" in said and "3 November" not in said, said


def test_a_later_note_out_of_sight_is_neither_shown_nor_counted(session, keep):
    #: Beside the answer and in "more notes mention it" is where a hidden note would now leak.
    seen = [keep(f"Walked the dog, lap {n}.", f"2026-0{n}-03") for n in range(1, 6)]
    for hidden in ({"is_private": True}, {"is_deleted": True}, {"archived_at": NOW}, {"is_draft": True}):
        keep("Too icy to walk the dog, Zanzibar shut.", "2026-12-20", **hidden)
    last, all_of_them = _told(session, "when did I last walk the dog"), _told(session, "when did I walk the dog")
    assert f"#/notes/{seen[-1].id})" in last and "Zanzibar" not in last + all_of_them, last
    assert all_of_them.strip().endswith("Two more notes mention it."), all_of_them


def test_a_beside_note_of_a_locked_private_space_is_not_shown(client, session, keep):
    with vault.acting_for(_signed_in(client)):
        space = _private_space(client)
        keep("Walked the dog today.")
        _sealed(client, session, space, "Too icy to walk the dog, Zanzibar shut.", "2026-12-20")
        locked = client.post("/private-spaces/lock")
        assert locked.status_code == 200
        for headers in ("default", space):
            said = _streamed(client, "when did I last walk the dog", headers)
            assert "Zanzibar" not in said and "more note" not in said, said


@pytest.mark.parametrize("question, text", [
    ("how long have we had the dog", "We got a dog today."),
    ("how long have we had the bike", "Bought a bike today."),
    ("how long have I had the car", "Picked up the car yesterday."),
    ("how long have we had the dog", "We got a dog this week."),
    ("how long have we had the dog", "We got a dog three days ago."),
    ("how long have I known Priya", "Met Priya today at the allotment."),
    ("how long have we lived in Leeds", "Moved to Leeds today."),
    ("how long have I had the orchid", "Priya gave me an orchid today."),
])
def test_a_note_that_says_today_still_tells_how_long(client, keep, question, text):
    keep(text)
    keep("Soup and the crossword.", "2026-07-01")
    answer = _chat(client, question)
    assert f"“{text}”" in answer and "206 days ago" in answer and "do not say" not in answer, answer


@pytest.mark.parametrize("question", ["how long have I had the dog", "when did we get the dog"])
def test_anothers_thing_is_not_listed_as_mine(client, keep, question):
    keep("We got a dog today.")
    keep("Sam's dog died this morning.", "2026-07-01")
    answer = _chat(client, question)
    assert "Sam" not in answer and "got a dog" in answer, answer


@pytest.mark.parametrize("question, mine", [
    ("when did my dad break his wrist", "I broke my wrist today."),
    ("when did my sister have surgery", "Had surgery today."),
    ("when was my sister's surgery", "Had surgery today."),
    ("when did my dad break his wrist", "I broke my wrist today. Dad drove me."),
])
def test_somebody_elses_doing_is_not_told_by_mine(client, keep, question, mine):
    keep(mine)
    answer = _chat(client, question)
    assert "nearest" not in answer and "ote of " not in answer, answer


def test_a_dated_answer_reads_no_more_than_the_notes_it_cites(client, keep, monkeypatch):
    keep("We got a dog today.")
    searched: list = []
    real = chat_extra._told_rows
    monkeypatch.setattr(chat_extra, "_told_rows", lambda session, probes, only=None: searched.append(only) or real(session, probes, only))
    assert "3 June" in _chat(client, "when did we get the dog")
    assert searched and all(searched), searched




@pytest.mark.parametrize("thing, text", [
    ("guitar", "Tom gave me a lesson on the guitar."),
    ("boat", "The harbour man gave us a tour of the boat."),
    ("car", "Dad gave me a lift in the car."),
    ("dog", "Sam gave me the dog's lead."),
])
def test_being_given_something_about_a_thing_is_not_getting_it(client, keep, thing, text):
    keep(text, "2019-02-01")
    answer = _chat(client, f"how long have I had the {thing}")
    assert "You wrote that" not in answer, answer


@pytest.mark.parametrize("other", [
    "Sam's poor dog died today.", "My neighbour's little dog died today.", "The Smiths' dog died today.",
    "The neighbours' dog died today.", "Sam’s old dog died today.",
])
def test_anothers_dog_by_any_owner_is_not_listed_as_mine(client, keep, other):
    keep("We got a dog today.")
    keep(other, "2026-07-01")
    answer = _chat(client, "how long have I had the dog")
    assert "got a dog" in answer and "died" not in answer, answer


@pytest.mark.parametrize("thing, texts", [
    ("dog", ["Picked up Nan's dog. He is ours now."]),
    ("piano", ["We got Grandad's piano."]),
    ("car", ["Bought Sam's car. Runs well."]),
    ("dog", ["We adopted Nan's dog today.", "The dog died today."]),
    ("piano", ["We got Grandad's piano today.", "Sold the piano today."]),
    ("dog", ["We got a dog today.", "We lost Nan's dog today, the one we took in."]),
])
def test_what_was_somebodys_and_came_to_me_is_mine(client, keep, thing, texts):
    for day, text in zip(("2026-03-01", "2026-07-01"), texts, strict=False):
        keep(text, day)
    answer = _chat(client, f"how long have I had the {thing}")
    assert all(text.split(".")[0] in answer for text in texts) and "do not say" not in answer, answer


@pytest.mark.parametrize("question", ["how long ago did my little brother move out", "how long is it since my little brother moved out"])
def test_an_adjective_is_no_second_person(client, keep, question):
    keep("My brother finally moved out today.")
    assert "206 days ago" in _chat(client, question)


_JUNK = ("Started the washing machine and left for work.", "Told the boss I might resign today.", "Quit smoking. Day one.")


def _asked(client, keep, question: str, *texts: str) -> str:
    for text in (*texts, "Soup and the crossword."):
        keep(text, "2026-06-03")
    return _chat(client, question)


@pytest.mark.parametrize("question", ["how long have we lived here", "how long have we been here", "how long have we lived in this house",
                                      "how long since we moved in", "when did we move in", "when did we last move"])
def test_an_end_word_of_something_else_is_no_move(client, keep, question):
    answer = _asked(client, keep, question, "We moved in today!", *_JUNK)
    assert not any(word in answer for word in ("washing", "resign", "smoking"))


@pytest.mark.parametrize("question", ["how long have we lived here", "when did we move in"])
def test_with_no_moving_note_the_notes_do_not_say(client, keep, question):
    answer = _asked(client, keep, question, *_JUNK)
    assert not any(word in answer for word in ("washing", "resign", "smoking"))


@pytest.mark.parametrize("question, start, planning", [
    ("how long have i worked here", "Started work at the bakery today.", "Might ask about starting work earlier."),
    ("how long have i been married", "We got married today.", "Booked the venue for the wedding.")])
def test_a_state_is_told_by_its_start_never_its_planning(client, keep, question, start, planning):
    answer = _asked(client, keep, question, start, planning, "Left work early.", "Planning the wedding speeches.")
    assert start.rstrip(".") in answer or "you got married" in answer
    assert not any(word in answer for word in ("Booked", "Planning", "Might ask", "Left work"))


def test_no_word_is_made_up_for_where_i_have_worked(client, keep):
    assert "workeded" not in _asked(client, keep, "how long have i worked here", "Told the boss I might resign today.")


def test_since_when_is_how_long(client, keep):
    assert "3 June" in _asked(client, keep, "since when have i had the dog", "We got a dog today.")


@pytest.mark.parametrize("question, note", [("how many months have i had the bike", "Bought a bike today."),
                                            ("how many months have we had the dog", "We got a dog today.")])
def test_months_are_no_missing_word(client, keep, question, note):
    assert "“months”" not in _asked(client, keep, question, note)


@pytest.mark.parametrize("thing, note", [("printer", "Got annoyed about the printer today."), ("washing machine", _JUNK[0]),
                                         ("horse", "I dreamt we got a horse.")])
def test_a_mention_is_not_when_it_was_got(client, keep, thing, note):
    answer = _asked(client, keep, f"how long have we had the {thing}", note)
    assert "do not say" in answer or "nearest" in answer


@pytest.mark.parametrize("question, note", [("when did i get married", "My brother got married today."), ("when did i have surgery", "My mum had surgery today."),
                                            ("when did i have a baby", "My sister had a baby today."), ("when did i quit my job", "My brother quit his job today."),
                                            ("when did i buy a house", "My sister bought a house today.")])
def test_anothers_event_is_not_mine(client, keep, question, note):
    answer = _asked(client, keep, question, note)
    assert "do not say" in answer
    assert "our brother" not in answer and "our sister" not in answer and "our mum" not in answer


@pytest.mark.parametrize("question, note", [("when was I given the watch", "Mum gave me her watch today."), ("when did I get the ring", "Mum gave me a photo of the ring.")])
def test_what_names_me_is_not_somebody_elses(client, keep, question, note):
    assert "somebody else" not in _asked(client, keep, question, note)


@pytest.mark.parametrize("own", ["We got married today. Best day.", "We got married three years ago today", "Our anniversary. Ten years married."])
@pytest.mark.parametrize("question", ["when did i get married", "how long have we been married"])
def test_my_own_note_is_not_passed_over_for_anothers(client, keep, own, question):
    keep(own, "2024-05-04")
    keep("Daisy got married today.", "2024-08-10")
    answer = _chat(client, question)
    assert own.split(".")[0] in answer and "somebody else" not in answer, answer


@pytest.mark.parametrize("question, notes, wanted", [
    ("since when have i had a job", ("Started my new job today.", "Sam's brother quit his job."), "Started my new job today."),
    ("since when have i worked at Brightwell", ("Started at Brightwell today.", "Did some work in the shed."), "Started at Brightwell today."),
    ("since when have i been married", ("We got married today.", "Daisy got married today."), "We got married today."),
])
def test_since_when_reads_as_how_long(client, keep, question, notes, wanted):
    answer = _asked(client, keep, question, *notes)
    assert wanted in answer and "you started your" not in answer and "shed" not in answer, answer


@pytest.mark.parametrize("question, note, day, count", [
    ("how many months have i had the bike", "Bought a bike today.", "2026-06-03", "about seven months"),
    ("how many months have i had the tortoise", "Adopted a tortoise today.", "2024-02-29", "about 34 months"),
    ("how many weeks have i had the bike", "Bought a bike today.", "2026-06-03", "about 29 weeks"),
])
def test_a_count_is_given_in_what_was_asked_for(client, keep, question, note, day, count):
    keep(note, day)
    answer = _chat(client, question)
    assert count in answer, answer


def test_the_thing_still_had_is_the_one_spoken_of(client, keep):
    for day, text in (("2025-01-05", "Bought a bike."), ("2025-06-05", "Gave the bike away."), ("2026-03-05", "Bought a new bike today.")):
        keep(text, day)
    answer = _chat(client, "how long have i had the bike")
    assert answer.startswith("[Your note of 5 March]") and "Bought a new bike today." in answer, answer


@pytest.mark.parametrize("thing, note", [
    ("boiler", "Got a quote for the boiler."), ("caravan", "Got the email: the caravan is delayed."),
    ("allotment", "Got a phone call about the allotment."), ("kettle", "Got the kettle descaled."),
])
def test_getting_something_about_a_thing_counts_no_days(client, keep, thing, note):
    answer = _asked(client, keep, f"how long have we had the {thing}", note)
    assert "days ago" not in answer, answer


@pytest.mark.parametrize("thing, note", [
    ("dog", "Got home with a dog today."), ("house", "Got the keys to the house today."),
    ("boiler", "Got a new boiler fitted today."), ("skis", "Got a pair of skis today."),
])
def test_a_getting_said_another_way_still_counts(client, keep, thing, note):
    answer = _asked(client, keep, f"how long have we had the {thing}", note)
    assert "days ago" in answer, answer


@pytest.mark.parametrize("question, note", [
    ("when did i quit my job", "Might quit my job if this carries on"),
    ("when did we buy a house", "Good thing you didn't buy the house after all"),
    ("how long since the wedding", "You were planning the wedding"),
    ("how long have i been running", "Haven't started running yet"),
    ("when did i join the choir", "Thinking about joining the choir."),
    ("when did i have the operation", "Operation is booked for next month."),
    ("how long since the operation", "The operation was cancelled."),
])
def test_what_has_not_happened_gives_no_day(client, keep, question, note):
    answer = _asked(client, keep, question, note)
    assert answer.startswith("Your notes do not say") and "days ago" not in answer and "months ago" not in answer, answer
