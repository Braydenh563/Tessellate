"""Time asked for by something in the person's life ("around when we moved house"): `ai/life_times.py`.

Half of what is tested is silence: a question about a habit, a plan, a day on the calendar or a thing the notes never
date is another reader's, and gets None. Each silence of a note stands beside the same thing said plainly, or is shown
to break with its guard taken out, so no case passes only because nothing would have answered."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

import pytest

from tests._clock import pin_clock
from tessellate.ai import life_events, life_times
from tessellate.api import chat_life
from tessellate.core import deps
from tessellate.core.database import Entry

NOW = datetime(2026, 12, 26, 20, 0)
_ROWS = """
2025-11-12|Work|halden|Halden made an offer. Start in March. Need to give notice at Brightwell.
2025-12-14|Home|moving|We have decided to move. Two bedrooms, a garden if we can.
2026-01-17|Home|moving|We got the house on Alder Road. Keys on 13 February.
2026-02-08|Home|moving|# Moving list\\n\\n- [x] Van booked\\n- [ ] Label the boxes
2026-02-14|Home|moving|# Moving day\\n\\nWe moved into Alder Road today. It rained, and the sofa only fits through the window.
2026-02-15|Journal||Couldn't sleep, new noises. Worried we've overstretched on the rent.
2026-02-18|Recipes||First proper dinner in the new kitchen: the lemon orzo.
2026-02-20|Money||Moved 200 to savings.
2026-03-02|Work|halden|# First day at Halden\\n\\nBadge, laptop, eleven names.
2026-03-04|Journal||Feeling slow at work. Everyone types faster than I think.
2026-04-09|People|tom|Tom and Hannah are getting married in September. He asked me to read something.
2026-04-24|Travel|lisbon|Booked Lisbon for May. Flights out on the 9th, back on the 17th.
2026-05-03|Travel|lisbon|# Lisbon packing\\n\\n- [x] Passports\\n- [ ] Swimming things
2026-05-09|Travel|lisbon|# Lisbon, day one\\n\\nWe landed at noon.
2026-05-10|Ideas||If the search box remembered what you clicked, half the ranking problem goes away.
2026-05-12|Reading|books|Read half of The Book of Disquiet in one afternoon.
2026-05-17|Travel|lisbon|Last day in Lisbon. Bought the blue tile. Home by ten.
2026-05-20|Money|budget|Lisbon cost 1,840 in the end.
2026-08-03|Family|mum|Mum fell on the back step. Broken wrist, not the hip. I drove up at night.
2026-08-06|Journal||Frightened, mostly. She looked small.
2026-08-30|People|tom|Choosing the reading for Tom's wedding.
2026-09-12|People|tom,wedding|# Tom's wedding\\n\\nTom and Hannah got married at the boathouse. I read the poem.
2026-09-13|Journal||Sore feet, happy. I want to see these people more.
2026-09-14|People|wedding|Sam from the wedding knows a carpenter: Ilse.
2026-11-02|Family|nell|Nell is moving to Bristol in January.
2026-06-01|Health|running|Easy run round the lake, 4k.
2026-07-01|Health|running|Easy run, 5k.
2026-09-20|Health|running|Easy run in the rain.
2026-11-20|Health|running|Easy run, legs heavy.
"""


def _notes() -> list[dict]:
    out = []
    for at, row in enumerate(_ROWS.strip().splitlines(), 1):
        day, category, tags, text = row.split("|", 3)
        out.append({"id": at, "content": text.replace("\\n", "\n"), "created_at": datetime.fromisoformat(f"{day}T12:00"), "category": category,
                    "tags": [t for t in tags.split(",") if t], "archived": False, "draft": False})
    return out


def _say(question: str) -> str:
    got = life_times.answer(_notes(), question, NOW, plain=chat_life._on_the_calendar)
    return got.text if got else ""


@pytest.mark.parametrize(("question", "moment", "holds", "lacks"), [
    ("what was I worried about around the time we moved house?", "Moving day", ["overstretched"], ["savings", "orzo"]),
    ("What was I worried about when we moved?", "Moving day", ["overstretched"], []),
    ("When we moved house, what was I worried about?", "Moving day", ["overstretched"], []),
    ("what was going on when Mum broke her wrist?", "Mum fell on the back step", ["Frightened"], ["Broken wrist"]),
    ("how did I feel when I started at Halden?", "First day at Halden", ["Feeling slow"], ["offer"]),
    ("what ideas did I have during the Lisbon trip?", "Lisbon", ["search box remembered"], ["1,840", "Passports"]),
    ("what was I reading while I was in Lisbon?", "Lisbon", ["Book of Disquiet"], ["blue tile"]),
    ("what ideas did I have in Lisbon?", "Lisbon", ["search box remembered"], ["1,840"]),
    ("what happened the day after Tom's wedding?", "Tom's wedding", ["Sore feet"], ["Sam from", "boathouse"]),
    ("what did I write before Tom's wedding", "Tom's wedding", ["Choosing the reading"], ["Sore feet"]),
])
def test_a_time_named_by_the_life_it_was_in(question: str, moment: str, holds: list[str], lacks: list[str]) -> None:
    said = _say(question)
    assert moment in said.split("\n")[0], said
    for words in holds:
        assert words in said
    for words in lacks:
        assert words not in said


def test_the_days_are_counted_from_the_moment() -> None:
    assert "[The day after](#/notes/6)" in _say("what was I worried about around the time we moved house?")
    assert "[Day two](#/notes/15)" in _say("what ideas did I have during the Lisbon trip?")


def test_a_trip_runs_from_its_first_day_to_its_last() -> None:
    assert "9 to 17 May" in _say("what was I reading while I was in Lisbon?").split("\n")[0]


def test_nothing_on_the_subject_says_so_and_gives_what_there_is() -> None:
    said = _say("what was I reading around when Mum broke her wrist?")
    assert "Nothing" in said and "Frightened" in said


@pytest.mark.parametrize(("question", "said"), [
    ("how long after moving did I start at Halden?", "16 days"),
    ("how long was it between Tom's wedding and the Lisbon trip?", "Lisbon"),
    ("where was I when I read the Book of Disquiet?", "Lisbon"),
])
def test_two_moments_and_the_place_a_day_was_in(question: str, said: str) -> None:
    assert said in _say(question)


@pytest.mark.parametrize("question", [
    "how do I feel after running?", "how did I feel after a run?",  # a habit is not a moment
    "what should I pack before the Lisbon trip?", "what do I need before moving?", "remind me after the wedding",
    "what did I write last week?", "what did I write since March?", "when did we move?", "when is Tom's wedding?",
    "what was I doing when I went to Peru?", "what did I eat in Lisbon?", "what did I write in November?", "what did I pay in savings?",  # nothing dates it
    "how long has it been since we moved?", "what was the plan with the boots before Tom's wedding?", "What did I note? When did we move?",
    "how was the wedding?", "how many runs did I do before the wedding?", "what is around the corner?", "", "around", "when",
])
def test_silence(question: str) -> None:
    assert _say(question) == ""


def test_an_archived_note_and_a_draft_are_not_read() -> None:
    notes = _notes()
    for note in notes:
        note["archived" if note["id"] % 2 else "draft"] = True
    assert life_times.answer(notes, "what was I worried about when we moved?", NOW) is None


def test_the_question_offered_is_one_it_answers() -> None:
    offered = life_times.offer(_notes(), NOW)
    assert offered and life_times.answer(_notes(), offered, NOW) is not None
    assert life_times.offer(_notes()[:3], NOW) == ""
    assert "Tom's wedding" not in life_times.offer(_notes(), NOW, "What is the latest on Tom's wedding?")


def test_what_to_ask_next_is_about_the_same_moment_and_has_an_answer() -> None:
    got = life_times.answer(_notes(), "what was going on around when we moved?", NOW)
    assert got.next[0] == "How did I feel around Moving day?"
    assert all(_say(q) for q in got.next)


def test_a_private_note_is_neither_the_moment_nor_what_was_written(client) -> None:
    """Through the app: a binned or private note never dates or fills an answer."""
    for note in _notes()[:8]:
        client.post("/entries", json={"content": note["content"], "category": note["category"]})
    question = "what was going on around the time we moved house?"
    with next(deps.get_session()) as session:
        rows = {e.content: e for e in session.query(Entry)}
        for note in _notes()[:8]:
            rows[note["content"]].created_at = note["created_at"]
        session.commit()
        assert "overstretched" in chat_life.answer(session, question, now=NOW).text
        worried = next(e for text, e in rows.items() if "overstretched" in text)
        worried.is_private = True
        session.commit()
        assert "overstretched" not in chat_life.answer(session, question, now=NOW).text
        next(e for text, e in rows.items() if "Moving day" in text).is_deleted = True
        session.commit()
        assert "Moving day" not in str(chat_life.answer(session, question, now=NOW))


def test_the_offer_to_ask_the_app_instead_is_not_under_a_question_of_ones_own_life(client) -> None:
    client.post("/entries", json={"content": "Moving day. Four trips in the van.", "category": "Home"})
    said = client.post("/chat/stream", json={"question": "what was going on around the time we moved house?"}).text
    assert "Moving day" in said
    assert "in the app?" not in said


# --- what a note must say to date a thing ----------------------------------------------------------------------------
_MOVED = "what was going on around the time we moved house?"
_SURGERY = "what was going on around my surgery?"
_WEDDING = "what happened after Tom's wedding?"
_NOTHING = re.compile(r"(?!)")


def _by(question: str, *notes: str, category: str = "Journal", tags: tuple[str, ...] = (), days: tuple[int, ...] = ()) -> str:
    """The answer when `notes` are all that could date it, among a few ordinary days."""
    rows = [(days[i] if days else 3, text, category, tags) for i, text in enumerate(notes)]
    rows += [(1, "Quiet Monday, soup.", "Journal", ()), (4, "Felt odd and tired. Read half of Dune.", "Journal", ()), (9, "Called the bank about the card.", "Journal", ())]
    held = [{"id": at, "content": text, "created_at": datetime(2026, 6, 1, 12) + timedelta(days=day - 1), "category": shelf, "tags": list(tagged), "archived": False, "draft": False}
            for at, (day, text, shelf, tagged) in enumerate(rows, 1)]
    got = life_times.answer(held, question, NOW, plain=chat_life._on_the_calendar)
    return got.text if got else ""


@pytest.mark.parametrize(("question", "note"), [
    (_MOVED, "We moved house today."), (_MOVED, "Moved in today! Keys at noon."), (_MOVED, "Moving day. Four trips in the van."), (_MOVED, "We moved to Leeds today. The flat is cold."), (_MOVED, "3 June: moved into the new house."),
    (_MOVED, "Finally moved into the flat today, can't believe it"), (_MOVED, "Tom and I moved house today"), (_MOVED, "Long day. Moved into the flat."),
    (_SURGERY, "Surgery today, went fine."), (_SURGERY, "Had my surgery this morning."),
    (_WEDDING, "Went to Tom's wedding."), (_WEDDING, "Tom got married today."), (_WEDDING, "# Tom's wedding\n\nCried at the vows."),
    ("what was going on when Sam moved?", "Sam moved to Leeds today"), ("what was going on when we got a dog?", "Got a dog today! Biscuit."),
    ("what was going on when Mum died?", "Mum died this morning."), ("what was going on after I fell?", "Fell off my bike today."), ("what was going on when I got married?", "Married Jo today!"), ("what was I doing when the boiler broke?", "The boiler broke this morning"),
    ("what happened after I broke my collarbone?", "Fell off my bike. Broken collarbone."), ("what was going on when I started my new job?", "First day at the new job. Badge."),
    ("what was going on when I left Brightwell?", "Last day at Brightwell. Cake."), ("what was going on when I ran the marathon?", "Ran the marathon today."),
    ("what was going on when I bought the car?", "Bought the car today"), ("what was going on when I passed my driving test?", "Passed my driving test today!"),
])
def test_a_note_that_says_it_happened_dates_it(question: str, note: str) -> None:
    assert "was 3 June" in _by(question, note).split("\n")[0]


def test_yesterday_is_the_day_before_the_note() -> None:
    assert "was 2 June" in _by(_MOVED, "We moved house yesterday. Tired.")


@pytest.mark.parametrize(("guard", "question", "note"), [
    ("NEGATED", _MOVED, "Moving day has not come."), ("MODAL", _MOVED, "Moving day would suit today"), ("UNSURE", _MOVED, "Moving day, says Jo"),
    ("CANCELLED", _MOVED, "We moved house today. Just kidding."), ("LOOKS_BACK", _MOVED, "Photos in a box, we moved house"),
    ("PLANNED", _MOVED, "Tried it on paper, we moved house"), ("PLANNED", _WEDDING, "# Tom's wedding: ideas\n\nWe laughed a lot."),
    ("OTHER_DAY", _MOVED, "We moved house last week"), ("OTHER_DAY", _MOVED, "We moved house in March"),
    ("OTHER_DAY", _MOVED, "Moving day tomorrow!"), ("STUDIED", _MOVED, "Watched a film, we moved house"), ("UNREAL", _MOVED, "Dreamt it. We moved house."),
    ("BOX", _MOVED, "We moved house.\n- [ ] Label the boxes"),
])
def test_a_doubt_a_plan_a_denial_and_a_dream_date_nothing(monkeypatch, guard: str, question: str, note: str) -> None:
    assert _by(question, note) == ""
    monkeypatch.setattr(life_events, guard, _NOTHING)
    assert _by(question, note), f"{guard} is not what keeps this silent"


@pytest.mark.parametrize(("question", "note"), [
    # the review's own
    (_MOVED, "We didn't move today, the sale fell through"), ("what was going on when we got a dog?", "Might get a dog"), (_MOVED, "Should we move?"),
    (_MOVED, "Should we move house today?"), (_MOVED, "Dreamt we moved"), (_MOVED, "Sam moved to Leeds today"), (_SURGERY, "Surgery is scheduled for June"), (_SURGERY, "Surgery is booked for June"),
    (_MOVED, "We never moved house today"), (_SURGERY, "No surgery today"), (_MOVED, "Perhaps we moved house"), (_MOVED, "Jo thinks we moved house today"), (_MOVED, "It is a month since we moved house"),
    (_WEDDING, "# Tom's wedding ideas\n\nWe laughed a lot."),
    # somebody else's
    (_MOVED, "Mum moved house today"), (_MOVED, "Sam called. Moved house today."), (_MOVED, "# Jo\n\nMoved to a flat today"), (_MOVED, "Moving day for Jo. Carried boxes."),
    (_SURGERY, "Mum had surgery today"), (_SURGERY, "Dad's surgery today"), ("what was going on when Dad died?", "Dad's car died today"), ("what was going on when Dad died?", "Dad's friend died today"),
    ("what was going on when I passed my driving test?", "Failed my driving test today. Jo passed hers."), ("what was going on when Sam graduated?", "I graduated today, Sam clapped"),
    # the same word, another thing
    (_MOVED, "Moved 200 to savings today"), (_MOVED, "We moved the sofa today to the other side of the house"), (_MOVED, "We moved out of the way today at the house"), (_MOVED, "Move house today"), (_MOVED, "We moved to Postgres today. The home page is slow."),
    ("what was going on when I left my job?", "Left work early today"), ("what was going on when I lost my job?", "Lost my job application today"), ("what was going on when I bought the car?", "Bought tyres for the car today"),
    ("what was going on when I started my new job?", "Started the sourdough today"), ("what was going on when I broke my wrist?", "Broke my wrist watch today"),
    ("what was going on after the marathon?", "Ran a half marathon today."), ("what was going on after the 10k?", "Ran the marathon today"),
    (_MOVED, "We moved house insurance today"), (_MOVED, "Got moved to a new house team today"), (_MOVED, "Moving day at work: new desks"), ("what was going on after I fell?", "Fell asleep early today"),
    ("what was going on when I retired?", "Retired the old laptop today"), ("what was going on when we got married?", "Married the two datasets today"), (_SURGERY, "Had to call the surgery today"),
    ("what was going on around my interview?", "Did a mock interview today"), (_MOVED, "Jo and I helped Sam. Moved house today."), (_MOVED, "# Moving day\n\nMum's, not mine. We carried boxes."),
    # round it, not it
    (_WEDDING, "Tom's wedding dress fitting today"), (_WEDDING, "# Tom's wedding\n\nBought the suit."), (_WEDDING, "# Tom's wedding speech\n\nWe laughed a lot."), (_WEDDING, "Bought shoes for Tom's wedding today"),
    (_WEDDING, "Sam from Tom's wedding came over today"), (_SURGERY, "Call about the surgery today"), (_MOVED, "# Moving day\n\nVan at 9am, keys at noon."), (_MOVED, "# Moving day\n\nBook the van."),
])
def test_somebody_elses_or_another_thing_dates_nothing(question: str, note: str) -> None:
    assert _by(question, note) == ""


def test_a_thing_done_again_and_again_is_no_moment() -> None:
    """The habit rule: the same notes, fewer of them, do date it."""
    question, note = "what did I write after I went to the dentist?", "Went to the dentist today."
    assert _by(question, note, note, days=(3, -40))
    assert _by(question, note, note, note, days=(3, -40, -80)) == ""


@pytest.mark.parametrize("question", [
    "what happened around the time of the French Revolution?", "how long was it between the French Revolution and the Battle of Waterloo?", "what was going on when he got married?",
    "what happened when the Berlin Wall fell?", "what happened after the war?", "what was life like in France before the revolution?", "what happened after the birth of the internet?",
    "what was the first note after I joined?", "what was the first note after I joined the choir?", "list the notes I wrote while I was studying", "what did I do when I started?",
])
def test_the_world_and_a_list_are_other_readers(question: str) -> None:
    """Silent before any note is read, with a note of every word of it in the notebook."""
    assert not life_times.asks(question)
    assert _by(question, f"{question.strip('?')} today", "Studied the French Revolution chapter today", "Joined the choir today", "The Battle of Waterloo today", days=(3, 3, 3, 20)) == ""


def test_a_list_is_kept_from_this_reader_by_its_own_guard(monkeypatch) -> None:
    question = "what was the first note after I joined the choir?"
    assert _by(question, "Joined the choir today") == ""
    monkeypatch.setattr(life_times, "_A_LIST", _NOTHING)
    assert life_times.asks(question)


@pytest.mark.parametrize("question", ["what should I have written after we moved house?", "how many notes did I write after we moved house?", "why was I sad after we moved house?"])
def test_a_thing_to_do_and_a_count_are_not_asked_of_those_days(monkeypatch, question: str) -> None:
    assert _by(question, "We moved house today.") == ""
    monkeypatch.setattr(life_times, "_NOT_THIS", _NOTHING)
    assert life_times.asks(question)


@pytest.mark.parametrize(("note", "category", "tags"), [
    ("Studied the French Revolution chapter today", "Study", ()), ("# Napoleon's wedding\n\nHe married Josephine.", "Journal", ()), ("Napoleon married Josephine.", "Journal", ()),
    ("Napoleon got married today", "Journal", ("history",)),
])
def test_a_page_of_study_dates_nothing(note: str, category: str, tags: tuple[str, ...]) -> None:
    for question in ("what was I doing around the French Revolution?", "what was going on around Napoleon's wedding?", "what was going on when Napoleon got married?"):
        assert _by(question, note, category=category, tags=tags) == ""


def test_a_feeling_nobody_wrote_down_is_not_answered_with_a_bank_call() -> None:
    held = [{"id": i, "content": text, "created_at": datetime(2026, 6, day, 12), "category": "", "tags": [], "archived": False, "draft": False}
            for i, (day, text) in enumerate([(3, "Ran the 10k today."), (12, "Called the bank about the lost card.")])]
    assert life_times.answer(held, "how did I feel after the 10k?", NOW) is None
    held.append({**held[1], "id": 9, "content": "Still proud of that run."})
    assert "Still proud" in life_times.answer(held, "how did I feel after the 10k?", NOW).text


# --- how long between ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("question", "opens"), [
    ("how long after moving did I start at Halden?", "**16 days**: "),
    ("how long before starting at Halden did we move?", "**16 days**: "),
    ("how long before moving did I start at Halden?", "It was the other way round: [First day at Halden](#/notes/9) came **16 days after** [Moving day](#/notes/5)."),
    ("how long after starting at Halden did we move?", "It was the other way round: [Moving day](#/notes/5) came **16 days before** [First day at Halden](#/notes/9)."),
])
def test_which_came_first_is_said_as_it_was(question: str, opens: str) -> None:
    assert _say(question).startswith(opens)


def test_two_things_on_one_day_are_the_same_day() -> None:
    said = _by("how long after we moved house did Mum die?", "We moved house today.", "Mum died this morning.")
    assert said.startswith("**The same day**: ") and "0 days" not in said


def test_weeks_are_rounded_as_every_other_answer_rounds_them() -> None:
    held = [{"id": i, "content": text, "created_at": datetime(2026, 6, 1, 12) if i == 0 else datetime(2026, 6, 28, 12), "category": "", "tags": [], "archived": False, "draft": False}
            for i, text in enumerate(["We moved house today.", "Felt settled at last."])]
    assert "[Four weeks after]" in life_times.answer(held, "how did I feel since we moved house?", NOW).text


# --- a note's own markup ---------------------------------------------------------------------------------------------
def test_a_notes_properties_are_not_its_words() -> None:
    said = _by(_MOVED, "---\ntype: diary\nstatus: moving\n---\nWe moved house today.")
    assert said.startswith("[We moved house today](#/notes/1) was 3 June.")
    assert "type:" not in _by("what was going on around my surgery?", "Surgery today.", "---\ntype: diary\n---\nRain all day.", days=(3, 4))


@pytest.mark.parametrize("note", ["# Moving day](https://evil.example/x) climb\n\nWe moved house today.", "We moved house today](https://evil.example/x) and [so on"])
def test_a_note_cannot_close_the_apps_link_and_open_its_own(note: str) -> None:
    said = _by(_MOVED, note)
    assert said and "](https://" not in said
    said = _by(_SURGERY, "Surgery today.", note.replace("We moved house today", "Rain"), "See [the site](https://evil.example/y)", days=(3, 4, 5))
    assert said and "evil.example/y" not in said and "](https://" not in said


# --- through the app -------------------------------------------------------------------------------------------------
_PINNED = datetime(2026, 12, 26, 20, 0, tzinfo=timezone.utc)


def _keep(client, monkeypatch, notes: list[dict]) -> None:
    pin_clock(monkeypatch, _PINNED)
    ids = {client.post("/entries", json={"content": n["content"], "category": n["category"], "tags": n["tags"]}).json()["id"]: n for n in notes}
    with next(deps.get_session()) as session:
        for entry in session.query(Entry).filter(Entry.id.in_(ids)):
            entry.created_at = ids[entry.id]["created_at"]
        session.commit()


def _chat(client, question: str, **body) -> str:
    said = client.post("/chat/stream", json={"question": question, **body}).text
    events = [json.loads(line) for line in said.splitlines() if line.startswith("{")]
    return "".join(str(e.get("delta") or "") for e in events if e.get("type") == "answer")


def test_chat_answers_from_the_days_round_it(client, monkeypatch) -> None:
    _keep(client, monkeypatch, _notes())
    said = _chat(client, "what was I worried about around the time we moved house?")
    assert said.startswith("[Moving day](#/notes/") and "was 14 February." in said and "[The day after](#/notes/" in said and "overstretched" in said
    assert "It was the other way round" in _chat(client, "how long before moving did I start at Halden?")


def test_chat_with_a_model_answers_a_life_the_same_and_leaves_the_world_to_the_model(ai_client, monkeypatch) -> None:
    _keep(ai_client, monkeypatch, [*_notes(), {**_notes()[0], "content": "Studied the French Revolution chapter today", "created_at": datetime(2026, 6, 3, 12), "category": "Misc"}])
    assert "overstretched" in _chat(ai_client, "what was I worried about around the time we moved house?")
    assert "was 3 June" not in _chat(ai_client, "what happened around the time of the French Revolution?")


def test_the_notebook_as_it_read_another_day_is_not_answered_from_what_it_says_now(client, monkeypatch) -> None:
    _keep(client, monkeypatch, _notes())
    question = "what was I worried about since we moved house?"
    assert "Six months after" in _chat(client, question)
    then = _chat(client, question, as_of="2026-02-20")
    assert "months after" not in then and "Frightened" not in then


def test_a_note_written_late_is_on_the_day_it_was_for_the_writer(client, monkeypatch) -> None:
    """23:30 on 13 February in New York is the 14th in UTC, which is how it is kept."""
    client.put("/preferences", json={"timezone": "America/New_York"})
    _keep(client, monkeypatch, [{"content": "We moved house today.", "category": "Home", "tags": [], "created_at": datetime(2026, 2, 14, 4, 30)},
                                {"content": "Worried about the rent.", "category": "Journal", "tags": [], "created_at": datetime(2026, 2, 14, 18, 0)}])
    said = _chat(client, "what was I worried about when we moved house?")
    assert "was 13 February" in said and "[The day after]" in said


def test_a_starter_offers_a_question_of_this_kind_and_chat_answers_it(client, monkeypatch) -> None:
    _keep(client, monkeypatch, _notes())
    offered = [str(chip) for chip in client.get("/chat/suggestions").json() if "What was going on around" in str(chip)]
    assert len(offered) == 1
    question = re.search(r"What was going on around [^?]+\?", offered[0]).group()
    assert re.match(r"\[[^\]]+\]\(#/notes/\d+\) was ", _chat(client, question))
