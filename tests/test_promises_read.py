"""What a sentence promises, read with no model (`ai/promises_read.py`).

Two tables of plain sentences: the ones that promise something, with who and what they are read as, and the ones that
look like it and do not. The second is the one that matters: a wrong line in somebody's list of what they owe is worse
than a missing one."""

from __future__ import annotations

import re
import sys
from datetime import date, datetime
from pathlib import Path

import pytest

from tessellate.ai import promises_read
from tessellate.ai.promises_read import MINE, THEIRS

#: A Tuesday.
WRITTEN = datetime(2026, 12, 8, 10, 0)


def _read(text: str, known: frozenset[str] = frozenset()) -> list[tuple[str, str, str]]:
    return [(line.side, line.who, line.what) for line in promises_read.read_note(text, WRITTEN, known) if line.kind == "makes"]


@pytest.mark.parametrize(
    ("text", "side", "who", "what"),
    [
        ("I told Lena I'd send her two case studies.", MINE, "Lena", "Send two case studies"),
        ("I promised Priya a written scope by the end of the week.", MINE, "Priya", "Send a written scope"),
        ("Promised to call Dad on Sunday.", MINE, "Dad", "Call"),
        ("I'll write the launch email for Priya", MINE, "Priya", "Write the launch email"),
        ("Need to ring the landlord back about the boiler.", MINE, "the landlord", "Ring back about the boiler"),
        ("I owe Mum a call.", MINE, "Mum", "A call"),
        ("Still owe Dan 40 for the tickets.", MINE, "Dan", "40 for the tickets"),
        ("Borrowed Dan's drill for the shelves.", MINE, "Dan", "Give back the drill"),
        ("Borrowed a ladder from Marcus.", MINE, "Marcus", "Give back a ladder"),
        ("Dan needs his drill back by Saturday.", MINE, "Dan", "Give back the drill"),
        ("Aisha asked me to look over her CV.", MINE, "Aisha", "Look over her CV"),
        ("- [ ] Email Tom about the invoice", MINE, "Tom", "Email about the invoice"),
        ("Coffee with Aisha. I said I'd write her a short paragraph.", MINE, "Aisha", "Write a short paragraph"),
        ("Tom will send over last year's booking numbers.", THEIRS, "Tom", "Send over last year's booking numbers"),
        ("- Tom to confirm the SMS budget", THEIRS, "Tom", "Confirm the SMS budget"),
        ("- [ ] Priya to rethink the footer", THEIRS, "Priya", "Rethink the footer"),
        ("Still waiting on Tom for the SMS budget.", THEIRS, "Tom", "The SMS budget"),
        ("Waiting for the landlord to fix the boiler.", THEIRS, "the landlord", "Fix the boiler"),
        ("Waiting to hear back from Lena about dates.", THEIRS, "Lena", "Reply about dates"),
        ("Tom hasn't replied about the second invoice.", THEIRS, "Tom", "Reply about the second invoice"),
        ("Tom still hasn’t paid the invoice", THEIRS, "Tom", "Pay the invoice"),
        ("Call with Lena at Northwind. She'll get back to me with dates.", THEIRS, "Lena", "Get back to me with dates"),
        ("Coffee with Aisha. She offered to introduce me to the museum people.", THEIRS, "Aisha", "Introduce me to the museum people"),
        ("Need to chase up the invoice from the plumber.", THEIRS, "the plumber", "Send the invoice"),
        ("Lent Marcus the Muji lamp.", THEIRS, "Marcus", "Give back the Muji lamp"),
        ("Lent my tent to Marcus.", THEIRS, "Marcus", "Give back my tent"),
        ("Jo owes me 25 for dinner.", THEIRS, "Jo", "25 for dinner"),
        ("The landlord said he'd send someone about the damp.", THEIRS, "The landlord", "Send someone about the damp"),
        ("My sister is going to book the restaurant.", THEIRS, "My sister", "Book the restaurant"),
        ("Dan texted, he needs the drill back.", MINE, "Dan", "Give back the drill"),
        ("Asked Tom for the booking numbers.", THEIRS, "Tom", "Send the booking numbers"),
        ("Grace will send the slides.", THEIRS, "Grace", "Send the slides"),
        #: What was said to somebody is a promise whatever the verb, and "the neighbours" are somebody.
        ("Told Sam I'd feed the cat on Thursday.", MINE, "Sam", "Feed the cat"),
        ("Said to Jonah I'd water his plants.", MINE, "Jonah", "Water his plants"),
        ("Promised the kids I'd take them to the zoo.", MINE, "the kids", "Take them to the zoo"),
        ("I told the neighbours I'd trim the hedge.", MINE, "the neighbours", "Trim the hedge"),
        ("I said I'd mind Olga's shop on Saturday.", MINE, "Olga", "Mind Olga's shop"),
        #: Something of theirs that is still here.
        ("I've got Ben's ladder, must return it.", MINE, "Ben", "Give back the ladder"),
        ("Still have Ruth's casserole dish.", MINE, "Ruth", "Give back the casserole dish"),
        ("I have Omar's charger and need to give it back.", MINE, "Omar", "Give back the charger"),
        ("Found Nina's umbrella in the hall. Must take it back.", MINE, "Nina", "Give back the umbrella"),
        ("Let me check with the landlord and tell Ana.", MINE, "Ana", "Check with the landlord"),
        ("I'll ask Dan and get back to Priya.", MINE, "Priya", "Ask Dan"),
        ("Let me find out the price and let Sam know.", MINE, "Sam", "Find out the price"),
        ("I'll send Dad the photos even if they are blurry.", MINE, "Dad", "Send the photos"),
        ("I'll ask Lena if the room is free.", MINE, "Lena", "Ask if the room is free"),
        ("Agreed with Yusuf that I'd draft the agenda.", MINE, "Yusuf", "Draft the agenda"),
        ("Will send Yusuf the draft.", MINE, "Yusuf", "Send the draft"),
        ("Still need to pay Hannah for lunch.", MINE, "Hannah", "Pay for lunch"),
        ("Forgot to send Clara the minutes.", MINE, "Clara", "Send the minutes"),
        ("Haven't replied to Hannah about dinner.", MINE, "Hannah", "Reply about dinner"),
        ("Hannah paid for lunch, I owe her 12.", MINE, "Hannah", "12"),
        ("Yusuf is waiting for my comments on the draft.", MINE, "Yusuf", "Send my comments on the draft"),
        ("Need to let Paul know about the van.", MINE, "Paul", "Let them know about the van"),
        #: On its way, said in the present.
        ("The plumber is coming back with a quote.", THEIRS, "The plumber", "Come back with a quote"),
        ("Tom is sending the contract over tomorrow.", THEIRS, "Tom", "Send the contract over"),
        ("Yusuf will be sending the draft.", THEIRS, "Yusuf", "Send the draft"),
        ("Ravi's bringing the projector.", THEIRS, "Ravi", "Bring the projector"),
        ("The electrician is coming to fix the oven on Monday.", THEIRS, "The electrician", "Fix the oven"),
        #: Silence.
        ("Still no word from Elena about the contract.", THEIRS, "Elena", "Reply about the contract"),
        ("No reply from the council yet about the permit.", THEIRS, "the council", "Reply about the permit"),
        ("Haven't heard back from Ruth about the venue.", THEIRS, "Ruth", "Reply about the venue"),
        ("Nothing from Omar on the figures.", THEIRS, "Omar", "Reply about the figures"),
        #: A verb about their own day counts when it is for me, or is about a thing we both know.
        ("Lena will book the meeting room.", THEIRS, "Lena", "Book the meeting room"),
        ("Dad will pick me up at six.", THEIRS, "Dad", "Pick me up at six"),
        ("Priya will call the venue.", THEIRS, "Priya", "Call the venue"),
        ("Mum will ring tomorrow.", THEIRS, "Mum", "Ring"),
    ],
)
def test_a_plain_sentence_is_read_as_the_promise_it_makes(text: str, side: str, who: str, what: str) -> None:
    assert _read(text) == [(side, who, what)]


@pytest.mark.parametrize(
    "text",
    [
        "I need to write the cancellation copy",  # nobody on the other end: a task
        "Marcus will be forty in March.",
        "Marcus handed in his notice.",
        "Should I send Lena the case studies?",
        "If Tom will send the numbers we can start.",
        "I won't send Lena the case studies.",
        "Tom won't pay the deposit.",
        "Train to Porto on Tuesday.",
        "Lisbon to Porto takes three hours.",
        "Idea to share with everyone later.",
        "Decided to buy the Corolla.",
        "Subscriptions to cancel: streaming, the language app.",
        "Everyone will bring a dish.",
        "Portugal will show you what a sardine can be.",
        "It will help the clinic.",
        "This will save Tom an hour.",
        "> I'll send Lena the case studies",  # a quotation
        "# Tom to confirm the budget",  # a heading
        "```\nTom will send(data)\n```",
        "Book the study room for Tue 10-12",
        "Mum's birthday is 14 January. She mentioned wanting the Ottolenghi book.",
        "The weather will let up by Friday.",
        "Rain didn't stop the run.",
        "Friday to finish the deck.",
        "Never lend Marcus anything.",
        #: A doubt, a question asked of somebody, a condition.
        "I doubt Tom will send the invoice.",
        "I wonder if Priya will send the figures.",
        "Not sure Lena will bring the keys.",
        "Asked Sam whether Omar will pay the deposit.",
        "No idea if the landlord will fix the boiler.",
        "I hope Ruth will share the recipe.",
        "I don't think Dan will return the ladder.",
        "Maybe Lena will bring the keys.",
        "Tom will pay me back if he gets the job.",
        "I will send Tom the slides if he asks.",
        "I'll call Priya unless she calls first.",
        "Lena will bring the projector, I think.",
        "Lena will share the deck, provided the client signs.",
        #: Between two other people, and in the news.
        "Kim told me that Ben will send Ana the report.",
        "Omar will pay Ruth the deposit.",
        "Hannah told Paul he'd send the photos.",
        "Hannah reckons Paul will send the forms.",
        "Lena is sending the contract to Sam.",
        "Tesla will deliver fewer cars this year, analysts said.",
        "Boeing will cancel more orders, according to the paper.",
        #: Their own lives.
        "Tom is going to move house next month.",
        "Lena will call it a day.",
        "Omar will take the train.",
        "Ruth is going to buy a car.",
        "Sam will finish at five.",
        "Priya will get back on Friday.",
        "Dan will take a break in March.",
        "Ravi will make it to the final.",
        "Clara is giving a talk on Friday.",
        "Paul is fixing his bike.",
        "Clara will be bringing her sister.",
        "Paul's sharing was open and honest.",
        "I'll let Clara know if anything changes.",
        "The plumber is coming on Tuesday.",
        "I'm going to move in with Sam.",
        "I'll take the train with Priya.",
        #: "I'd" that is "I had", somebody's thing that is not a thing, and a reply nobody wants.
        "I told Lena I'd lost the keys.",
        "I told Lena I'd already sent it.",
        "I told Sam I'd love a coffee.",
        "I've got Dan's number.",
        "No reply from Tom needed.",
    ],
)
def test_a_sentence_that_only_looks_like_one_says_nothing(text: str) -> None:
    assert _read(text) == []


@pytest.mark.parametrize(
    ("text", "due"),
    [
        ("I'll send Lena the deck by Friday.", date(2026, 12, 11)),
        ("Priya will send the services list on Monday.", date(2026, 12, 14)),
        ("I told Tom I'd call him tomorrow.", date(2026, 12, 9)),
        ("I'll send Lena the deck.", None),
        ("I'll send Lena the deck by 18/12/2026.", date(2026, 12, 18)),
        ("I'll send Lena the deck by 18/12.", date(2026, 12, 18)),
        ("I'll send Lena the deck by 2026-12-18.", date(2026, 12, 18)),
        ("Tom will send last week's numbers.", None),  # a day gone by is what it is about, not when it is due
    ],
)
def test_the_day_is_read_on_the_notes_own_clock(text: str, due: date | None) -> None:
    assert [line.due for line in promises_read.read_note(text, WRITTEN) if line.kind == "makes"] == [due]


@pytest.mark.parametrize(
    ("text", "side", "who"),
    [
        ("Sent Priya the scope.", MINE, "Priya"),
        ("Finally gave Dan his drill back.", MINE, "Dan"),
        ("Priya signed off the service list", THEIRS, "Priya"),
        ("Tom approved the second invoice.", THEIRS, "Tom"),
        ("Got the dates from Lena.", THEIRS, "Lena"),
        ("Sender name approved", "", ""),
        ("Heard back from Elena about the contract.", THEIRS, "Elena"),
        ("Tom sent the invoice to see if the total is right.", THEIRS, "Tom"),
    ],
)
def test_the_sentence_that_ends_one_is_read_too(text: str, side: str, who: str) -> None:
    assert [(line.side, line.who) for line in promises_read.read_note(text, WRITTEN) if line.kind == "keeps"] == [(side, who)]


def test_a_sentence_can_say_two_things_were_done() -> None:
    lines = promises_read.read_note("Called Priya and sent the scope.", WRITTEN)
    assert [(line.who, line.deed, line.kind) for line in lines] == [("Priya", "call", "keeps"), ("Priya", "send", "keeps")]


@pytest.mark.parametrize(
    "text",
    [
        "Need to give it back.",
        "Have not sent Priya the scope.",
        "Tom hasn't approved it.",
        "Ask Lena if Tom sent the invoice.",
        "I doubt Tom sent the invoice.",
        "I wonder whether Tom sent the invoice.",
        "Not sure Tom sent the invoice.",
        "Not sure if the invoice arrived.",
        "I think Tom sent the invoice.",
        "Tom sent the invoice, I think.",
        "Check Tom sent the invoice.",
        "Make sure that Priya signed the form.",
        "Has Tom sent the invoice",
        "I'll pay once Tom has sent the invoice.",
        "Hopefully Priya approved the budget.",
        "Need to have the deck from Tom by Friday.",
        "Let me check with the landlord and tell Ana.",
        "Let Priya know about the dates.",
    ],
)
def test_what_has_not_happened_ends_nothing(text: str) -> None:
    assert [line for line in promises_read.read_note(text, WRITTEN) if line.kind == "keeps"] == []


def test_a_name_the_notebook_knows_is_a_person_even_when_it_is_a_word() -> None:
    assert _read("Stone will send the forms.") == []
    assert _read("Stone will send the forms.", frozenset({"stone"})) == [(THEIRS, "Stone", "Send the forms")]


def test_a_tick_box_is_carried_with_its_line() -> None:
    lines = promises_read.read_note("Weekly\n\n- [x] Tom to approve the invoice\n- [ ] Priya to share the list", WRITTEN)
    assert [(line.who, line.box, line.at) for line in lines] == [("Tom", True, 2), ("Priya", False, 3)]


def test_two_spellings_of_one_person_share_a_key() -> None:
    assert promises_read.who_key("The landlord") == promises_read.who_key("my landlord") == "landlord"


@pytest.mark.parametrize("text", ["Coffee with Tom", "coffee with tom", "ring Lena Hale back", "Call the landlord", "Ask priya about it", "ring mark hale"])
def test_a_reminder_with_somebody_in_it_is_looked_up(text):
    assert promises_read.names_somebody(text, frozenset({"mark hale"}))


@pytest.mark.parametrize("text", ["Water the plants", "Pay the bill", "Book a table for 7", "Drink some water", "Renew the car insurance"])
def test_a_reminder_with_nobody_in_it_is_not(text):
    assert not promises_read.names_somebody(text, frozenset({"tom", "mark hale"}))


@pytest.mark.parametrize(
    "text",
    ["Need to call the plumber.", "I need to ring the plumber", "- [ ] call the plumber", "Remember to call the plumber",
     "I'll call the plumber", "I must phone the dentist on Friday.", "I need to call the plumber about the leak."],
)
def test_ringing_a_trade_or_a_service_is_a_task_not_a_promise(text):
    """L-chat-3662: "call the plumber" made a promise to a person called The plumber."""
    assert _read(text) == []


@pytest.mark.parametrize(
    "text, who",
    [("Need to call the plumber back.", "the plumber"), ("Need to ring Sam", "Sam"), ("Need to call my sister", "my sister"),
     ("I'll send the plumber the photos", "the plumber"), ("the plumber will call", "the plumber")],
)
def test_somebody_owed_a_call_or_a_thing_is_still_a_person(text, who):
    assert [person for _side, person, _what in _read(text)] == [who]


def test_a_rule_that_waits_for_a_word_misses_nothing_without_it(monkeypatch):
    """Each rule that looks for somebody anywhere in a sentence is tried only where its cue is (it is what costs). The
    cue is a shortcut: with none of them, every sentence of the tables is read the same."""
    from tests import test_promises_guess, test_promises_people

    said = [
        text
        for module in (sys.modules[__name__], test_promises_guess, test_promises_people)
        for text in re.findall(r'"([^"\\\n]{12,})"', Path(module.__file__).read_text(encoding="utf-8"))
    ]
    assert len(said) > 300 and sum(bool(cue) for *_rest, cue, _opens in promises_read._MAKES) >= 15
    quick = [promises_read.read_note(text, WRITTEN) for text in said]
    slow = tuple((side, pattern, how, "", False) for side, pattern, how, _cue, _opens in promises_read._MAKES)
    monkeypatch.setattr(promises_read, "_MAKES", slow)
    assert quick == [promises_read.read_note(text, WRITTEN) for text in said]


@pytest.mark.parametrize(
    "said,what,due",
    [
        ("I told @Ines Varga I will send her the paper samples by Tuesday.", "Send the paper samples", "2026-12-29"),
        ("I owe @Ines Varga the envelope order.", "The envelope order", "None"),
        ("I will send @Ines Varga the ribbon list by Wednesday.", "Send the ribbon list", "2026-12-30"),
        ("- [ ] I will send @Ines Varga the ribbon list by Wednesday.", "Send the ribbon list", "2026-12-30"),
    ],
)
def test_a_person_named_with_an_at_is_owed_the_same_l8508(said, what, due):
    [line] = promises_read.read_note(said, datetime(2026, 12, 26, 20, 0), frozenset({"ines varga"}))
    assert (line.side, line.who, line.what, str(line.due)) == ("mine", "Ines Varga", what, due)
    assert "@Ines Varga" in line.quote, "it is quoted as it was written"


def test_a_notes_properties_are_not_read_as_what_somebody_said_l8509():
    block = "---\ntype: meeting\ndate: 2026-12-29 10:00\nattendees: [Ines Varga]\ntodo: I'll send Ines the ribbon list\n---\n"
    [line] = promises_read.read_note(f"{block}# Paper\n- [ ] I'll send Ines the envelope order\n", WRITTEN)
    assert (line.what, line.at) == ("Send the envelope order", 7), "and its line is still counted from the note's top"
