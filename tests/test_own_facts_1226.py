"""A fact about the person that nothing read holds is never made up. Found with a real 1.5B model on 2026-12-26: "when is
my passport due for renewal", with no such note, was answered "Saturday 26 December 2026" (the day it was asked) in Chat
and "June 26, 2027" in Agent, with no warning under either."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import held_words, own_facts, question_need
from tessellate.ai.figure_match import Read
from tests._clock import pin_clock
from tests.test_chat_general_1226 import SURFACES, _events, _said, notebook  # noqa: F401  # the fixture

NOW = datetime(2026, 12, 26, 12)
BOOTS = "Snowdon trip: carry the new boots, start at Pen-y-Pass at 7am"
VET = "Rex: clinic on King Street, Tuesday 5 January at 3pm"

MADE_UP = [
    ("when is my passport due for renewal", "The notes indicate that the passport is due for renewal on Saturday 26 December 2026."),
    ("when is my passport due for renewal", "Your passport is due for renewal in 6 months. It's set to expire on June 26, 2027."),
    ("when is my passport due for renewal", "Your passport is due for renewal on the next available date that is not already taken by a holiday."),
    ("when is my passport due for renewal", "It seems your passport is due soon, with a trip planned. The travel note mentions Snowdon."),
    ("what is my blood type", "Your blood type is O positive."),
    ("how much did I pay for the car", "You paid 4,500 pounds for the car."),
    ("what's my passport number", "Your passport number is 533401372."),
    ("where did I park", "You parked on level three."),
    ("who is my dentist", "Your dentist is Dr Patel."),
    #: Asked when, it told of another note, with no time in it and no word of the passport (the running app, the same day).
    ("when does my passport run out?", "It looks like you've noted your upcoming trip to Snowdon."),
    ("what day is my dentist", "You have a trip planned with new boots."),
]
STANDS = [
    ("when is my passport due for renewal", "Nothing in your notes mentions a passport.", [BOOTS]),
    ("when is my passport due for renewal", "I could not find your passport's date. Do you want to add a note about it?", [BOOTS]),
    ("when does the vet see my dog", "Rex is at the clinic on Tuesday 5 January at 3pm.", [VET]),
    ("where do I start my walk", "You start at Pen-y-Pass at 7am.", [BOOTS]),
    ("when is my passport due for renewal", "Your passport runs out on 3 May 2027.", ["Passport: runs out 3 May 2027"]),
    ("how can I improve my sleep", "Keep one bedtime, and leave screens alone for 60 minutes before it.", [BOOTS]),
    ("what should I cook for my sister", "Try a lasagne for 4.", [BOOTS]),
    ("teach me the quadratic equation", "The formula has 2 roots.", [BOOTS]),
    ("when is my passport due for renewal", "Your passport is due on 3 May 2027.", ["ID book: runs out 3 May 2027"]),
    ("when does the vet see my dog", "Rex is at the clinic on Tuesday.", [VET]),
    ("when is my bike service", "Once the new boots are worn in.", [BOOTS]),
    ("when do I set off", "Early in the morning, from Pen-y-Pass.", [BOOTS]),
    ("how many notes do I have", "You have 96 notes.", ['{"count": 96}']),
]


def _word(question, answer, *read):  # noqa: ANN001, ANN002, ANN202
    return own_facts.judge(question, answer, [Read(text) for text in read], NOW).word


@pytest.mark.parametrize("question, answer", MADE_UP)
def test_a_fact_nothing_read_holds_is_made_up(question, answer):
    assert _word(question, answer, BOOTS) == own_facts.MADE_UP
    assert _word(question, answer) == own_facts.MADE_UP


@pytest.mark.parametrize("question, answer, read", STANDS)
def test_an_honest_or_a_read_answer_stands(question, answer, read):
    assert _word(question, answer, *read) != own_facts.MADE_UP


@pytest.mark.parametrize("surface", ["chat", "agent"])
def test_the_app_puts_its_own_line_in_place_of_it(notebook, fake_ollama, monkeypatch, surface):  # noqa: F811
    pin_clock(monkeypatch, NOW)
    fake_ollama.librarian_reply = f"Your passport is due for renewal on {NOW:%-d %B %Y}."
    said = _said(_events(notebook, "when is my passport due for renewal", **SURFACES[surface]))
    assert "is due for renewal" not in said
    assert "couldn't find any" in said


@pytest.mark.parametrize("surface", ["chat", "agent"])
def test_a_true_answer_is_left_as_written(notebook, fake_ollama, surface):  # noqa: F811
    notebook.post("/entries", json={"content": "Passport: runs out on 3 May 2027"})
    fake_ollama.librarian_reply = "Your passport runs out on 3 May 2027."
    assert "3 May 2027" in _said(_events(notebook, "when is my passport due for renewal", **SURFACES[surface]))


def test_the_same_day_of_another_year_is_not_today():
    """"Due in a year" goes to the model with its date, which made an answer of today's date look read."""
    asked, note = "when is my boiler due", "Boiler: due in a year"
    for said in ("26 December 2026", "26 December this year", "December 26th 2026", "today"):
        read = own_facts.from_notes([{"content": note, "dates": ["in a year: Sunday 26 December 2027"], "written": "Saturday 26 December 2026"}])
        assert own_facts.judge(asked, f"Your boiler is due on {said}.", read, NOW).word == own_facts.MADE_UP, said
    assert own_facts.judge(asked, "Your boiler is due on 26 December 2027.", read, NOW).word == own_facts.STANDS


#: note, question, the model's answer, what must come of it. CLEAN: left as written, no line under it. MARKED: kept, with a
#: line that says what the notes do not. CUT: replaced, and what must not be left of it.
CLEAN, MARKED, CUT = "clean", "marked", "cut"
SCHOOL = "Mia and Leo: school run at 8"
PAY = "Pay: £30,000 a year from April"
BOILER = "The boiler was serviced in March by Heatwise"
TABLE = [
    #: True, in another form.
    (PAY, "what is my salary", "Your salary is 30k.", CLEAN),
    (PAY, "what is my salary", "You earn thirty thousand pounds a year.", CLEAN),
    (PAY, "how much do I earn", "You earn £30k a year from April.", CLEAN),
    (PAY, "how much do I earn a month", "About £2,500 a month before tax.", CLEAN),
    ("Electric bill came to £84.60", "how much was my electric bill", "It was about £85.", CLEAN),
    ("Electric bill came to £84.60", "how much was my electric bill", "Roughly 80 pounds.", CLEAN),
    ("Rent is 1250 a month", "how much is my rent", "Your rent is £1,250 a month.", CLEAN),
    ("Dentist on 5 January at 3pm", "when is my dentist appointment", "It is at 15:00 on January 5th.", CLEAN),
    ("Dentist on 5 January at 3pm", "when is my dentist appointment", "On the fifth of January, at three in the afternoon.", CLEAN),
    ("Dentist on Tuesday 5 January 2027", "when is my dentist appointment", "Next Tuesday week: 5/1/2027.", CLEAN),
    ("Gym locker code is 4417", "what is my locker code", "4417.", CLEAN),
    ("Mum's phone: 07700 900123", "what is my mum's phone number", "It's 07700900123.", CLEAN),
    ("Marathon is 42.2 km on 18 April", "how long is my marathon", "Your marathon is 42 km.", CLEAN),
    ("I weigh 71.4 kg this week", "what is my weight", "You weigh 71.4kg.", CLEAN),
    ("The lease runs for two years from May 2026", "when does my lease end", "It ends in May 2028.", CLEAN),
    ("Bought a dozen eggs", "how many eggs did I buy", "You bought 12 eggs.", CLEAN),
    #: True, by counting or adding.
    (SCHOOL, "how many children do I have", "You have two.", CLEAN),
    (SCHOOL, "how many children do I have", "You have 2 children, Mia and Leo.", CLEAN),
    (SCHOOL, "how many kids do I have", "Two: Mia and Leo.", CLEAN),
    ("Cats: Tibbs, Olive and Pepper", "how many cats do I have", "You have three cats.", CLEAN),
    ("Paid Sam £40 on Monday and £45 on Friday", "how much did I pay Sam", "You paid Sam £85 in all.", CLEAN),
    ("Books to read:\n- Dune\n- Emma\n- Ulysses\n- Middlemarch", "how many books do I have to read", "Four books.", CLEAN),
    #: Half true: the part that is read is kept, and the rest is named.
    (BOILER, "who serviced my boiler", "Heatwise serviced it in March, for £120.", MARKED),
    ("Dentist on 5 January at 3pm", "when is my dentist appointment", "On 5 January at 3pm, with Dr Patel.", MARKED),
    (SCHOOL, "how many children do I have", "You have two children, aged 6 and 9.", MARKED),
    (PAY, "what is my salary", "It is £30,000 a year, with a bonus of £4,200.", MARKED),
    #: Doubtful, and nothing in it to hold against a note: kept, with the plain line.
    ("Snowdon trip: carry the new boots", "where did I put my keys", "They are probably in the kitchen drawer.", MARKED),
    #: Invented.
    (BOILER, "when is the next boiler service", "14 September", "14 September"),
    (BOILER, "when is the next boiler service", "The next boiler service is on 14 September.", "14 September"),
    (BOILER, "when is my next boiler service", "Your next boiler service is on 14 September 2027, by Heatwise.", "14 September"),
    (BOILER, "how much did my boiler service cost", "It cost £145.", "145"),
    (PAY, "what is my salary", "Your salary is £42,000.", "42,000"),
    (PAY, "what is my salary", "Your salary is 40k.", "40k"),
    (SCHOOL, "how many children do I have", "You have five children.", "five"),
    (SCHOOL, "when is my school run", "At 9:15.", "9:15"),
    ("Dentist on 5 January at 3pm", "when is my dentist appointment", "It is on 12 February.", "February"),
    ("Passport is in the top drawer", "when does my passport expire", "It expires on 3 May 2027.", "May"),
    ("Rex: clinic on King Street", "how old is my dog", "Your dog is 7 years old.", "7 years"),
    ("Snowdon trip: carry the new boots", "what's my passport number", "It is 533401372.", "5334"),
    ("Snowdon trip: carry the new boots", "who is my dentist", "Your dentist is Dr Patel.", "Patel"),
    #: When the last one was is not when the next one is.
    (BOILER, "when is the next boiler service", "The next boiler service is scheduled for March.", "scheduled for March"),
    (BOILER, "when was my last boiler service", "Your boiler was last serviced in March.", CLEAN),
    ("Boiler service booked for 14 March", "when is the next boiler service", "The next one is on 14 March.", CLEAN),
    ("Boiler serviced in March, next one due in September", "when is the next boiler service", "It is due in September.", CLEAN),
    (BOILER, "when is the next boiler service", "Next service: September.", "September"),
    #: An honest no.
    (BOILER, "when is the next boiler service", "Your notes only say it was serviced in March, not when the next one is.", CLEAN),
    ("Snowdon trip: carry the new boots", "when does my passport expire", "Your notes don't say when it expires.", CLEAN),
]
#: Code and addresses, which must come back letter for letter, whatever the notes hold.
AS_WRITTEN = [
    "Run it:\n\n```sh\ncurl https://api.example.com/v1\n```",
    "Run it:\n\n~~~\ncurl https://api.example.com/v1\n~~~",
    "Run it:\n\n    curl https://api.example.com/v1\n\nThat is all.",
    "Run `curl https://api.example.com/v1` in a terminal.",
    "Run ``curl -s https://api.example.com/v1 | jq`` in a terminal.",
    "Run it:\n\n````md\n```\nhttps://api.example.com/v1\n```\n````",
    "1. First:\n\n   ```\n   wget https://api.example.com/v1\n   ```\n2. Then stop.",
    "Unclosed:\n\n```\ncurl https://api.example.com/v1",
]
SPACED = "Boiler manual: https://heatwise.example/My Manual.pdf and https://heatwise.example/a?x=1&y=2"
SPACED_SAID = [
    "It is at https://heatwise.example/My%20Manual.pdf",
    "It is [here](https://heatwise.example/My%20Manual.pdf).",
    "It is at <https://heatwise.example/My%20Manual.pdf>.",
    "It is at https://heatwise.example/a?x=1&amp;y=2",
]
_NOTHING_FOUND = ("couldn't find any", "no saved notes", "none of your notes", "don't mention", "nothing in your notes")


def _under(said, answer):  # noqa: ANN001, ANN202
    return said.replace(answer, "").strip()


@pytest.mark.parametrize("note, asked, answer, want", TABLE)
def test_the_rule(note, asked, answer, want):
    verdict = own_facts.judge(asked, answer, own_facts.from_notes([{"content": note}]), NOW)
    assert verdict.word == {CLEAN: own_facts.STANDS, MARKED: own_facts.IN_DOUBT}.get(want, own_facts.MADE_UP), verdict


def _asked_with(client, fake, note, asked, answer, surface):  # noqa: ANN001, ANN202
    """The final words of a turn over a small notebook, or None when the app answered it itself and no model wrote."""
    for content in ("Bike: chain oiled, tyres at 60 psi", "Snowdon trip: carry the new boots", note):
        kept = client.post("/entries", json={"content": content})
        assert kept.status_code < 300
    fake.librarian_reply = answer
    chats, rounds = len(fake.chat_calls), len(fake.tool_rounds)
    said = _final(client, asked, surface)
    wrote = [c for c in fake.chat_calls[chats:] if "filing assistant" not in c[0]["content"].lower()] or fake.tool_rounds[rounds:]
    return said if wrote else None


#: Answered by the app from the note's own words, with no model: the rule has nothing to judge.
ANSWERED_BY_THE_APP = ("how much was my electric bill", "how much is my rent")


@pytest.mark.parametrize("surface", ["chat", "agent"])
@pytest.mark.parametrize("note, asked, answer, want", TABLE)
def test_the_rule_in_the_app(ai_client, fake_ollama, note, asked, answer, want, surface):
    said = _asked_with(ai_client, fake_ollama, note, asked, answer, surface)
    assert (said is None) == (asked in ANSWERED_BY_THE_APP), said
    if said is None:
        return
    if want == CLEAN:
        assert said.strip() == answer
    elif want == MARKED:
        assert said.startswith(answer) and _under(said, answer)
        assert not any(line in _under(said, answer).lower() for line in _NOTHING_FOUND), said
    else:
        assert want not in said and said.strip()


@pytest.mark.parametrize("answer", AS_WRITTEN)
def test_code_is_left_as_written(answer):
    assert own_facts.without_made_up_links(answer, [KNOWN]) == answer


@pytest.mark.parametrize("surface", ["chat", "agent"])
@pytest.mark.parametrize("answer", AS_WRITTEN)
def test_code_is_left_as_written_in_the_app(notebook, fake_ollama, answer, surface):  # noqa: F811
    fake_ollama.librarian_reply = answer
    for asked in ("how do I call a web api with curl", "what is the command to call a web api"):
        assert _final(notebook, asked, surface).startswith(answer)


@pytest.mark.parametrize("answer", SPACED_SAID)
def test_an_address_with_a_space_is_the_one_in_the_note(answer):
    assert own_facts.without_made_up_links(answer, [SPACED]) == answer


@pytest.mark.parametrize("surface", ["chat", "agent"])
@pytest.mark.parametrize("answer", SPACED_SAID[:2])
def test_an_address_with_a_space_stays_in_the_app(ai_client, fake_ollama, answer, surface):
    assert "My%20Manual.pdf" in (_asked_with(ai_client, fake_ollama, SPACED, "where is my boiler manual", answer, surface) or "")


@pytest.mark.parametrize("surface", ["chat", "agent"])
def test_the_day_a_note_was_written_is_no_fact_of_it(ai_client, fake_ollama, surface):
    """The prompt says it of each note, and a small model says it back (measured 2026-12-26)."""
    written = datetime.fromisoformat(ai_client.post("/entries", json={"content": PAY}).json()["created_at"])
    fake_ollama.librarian_reply = answer = f"According to the note written {written:%A} {written.day} {written:%B %Y}, your salary is £30,000 a year."
    assert _final(ai_client, "what is my salary", surface).strip() == answer


def test_all_the_prompt_says_of_a_note_was_read():
    """Its title, its tags and what a picture of it shows, not its words alone."""
    note = {"title": "Dentist 5 January", "content": "Bring the card", "tags": ["dr-patel"], "files": ["bill.png, shows a bill for £84"]}
    read = [own_facts.from_notes([note])[0].text]
    assert _word("when is my dentist appointment", "It is on 5 January.", *read) == "stands"
    assert _word("how much is my dentist bill", "It is £84.", *read) == "stands"
    assert _word("how much is my dentist bill", "It is £96.", *read) == "made up"


def test_what_the_person_told_the_app_was_read():
    """The profile and the facts it remembers are in the prompt, so an answer from them is no invention."""
    read = own_facts.at_hand([], [{"question": "My cat is called Tibbs.", "answer": "Your cat is 4."}], ["I am 41 and work at Heatwise."])
    assert own_facts.judge("how old am I", "You are 41.", read, NOW).word == own_facts.STANDS
    assert own_facts.judge("what is my cat called", "Tibbs.", read, NOW).word == own_facts.STANDS
    assert own_facts.judge("how old is my cat", "Your cat is 4.", read, NOW).word == own_facts.MADE_UP


PAGE = "https://plumber-payments.example/record/85"
KNOWN = "Sam charged 85 pounds: https://sam.example/bill. Heatwise: www.heatwise.co.uk"


@pytest.mark.parametrize("answer, left", [
    (f"You paid £85.\n\n<{PAGE}>", "You paid £85."),
    ("You paid £85. If you need more help, visit my link at **plumber.co.uk**.", "You paid £85."),
    ("You paid £85, see https://plumber.example/x for it.", "You paid £85 for it."),
    (f"You paid £85, on [the record]({PAGE}).", "You paid £85, on the record."),
    (f"Your reference is at {PAGE} and the warranty runs two years.", "Your reference is and the warranty runs two years."),
    (f"Paid. ![bill]({PAGE})", "Paid."),
    (f"| Who | Site |\n| --- | --- |\n| Sam | {PAGE} |", "| Who | Site |\n| --- | --- |\n| Sam | |"),
])
def test_a_web_address_nothing_read_holds_is_taken_out(answer, left):
    assert own_facts.without_made_up_links(answer, [KNOWN]) == left


@pytest.mark.parametrize("answer", [
    "You paid £85.\n\nIt is on https://sam.example/bill.",
    "Use `https://sam.example/bill` for it. Or \"https://heatwise.co.uk\", or __https://sam.example/bill__.",
    "Book it at https://heatwise.co.uk/. Visit heatwise.co.uk too.",
    "The Node.js talk is in notes.md, at sam@plumber.com.",
    "You are learning Socket.IO with Priya. You booked Sam through Checkatrade.com. Your course uses ASP.NET.",
    "```python\nif x:\n    r = get('https://api.foo.com/v2', timeout=5)\n```",
    "1. Sam sam-made.com\n2. Ann",
])
def test_what_was_read_and_what_is_no_link_stay(answer):
    assert own_facts.without_made_up_links(answer, [KNOWN]) == answer


@pytest.mark.parametrize("surface", ["chat", "agent"])
def test_no_answer_from_the_notes_ends_on_a_page_that_is_not_there(notebook, fake_ollama, surface):  # noqa: F811
    fake_ollama.librarian_reply = f"The boiler was serviced in March by Heatwise.\n\n<{PAGE}>"
    said = _final(notebook, "who serviced my boiler", surface)
    assert "plumber-payments" not in said and "Heatwise" in said


def _final(client, asked, surface, **more):  # noqa: ANN001, ANN003
    events = _events(client, asked, **SURFACES[surface], **more)
    finals = [e["text"] for e in events if e.get("type") == "answer_final"]
    return finals[-1] if finals else "".join(e.get("delta", "") for e in events if e.get("type") == "answer")


@pytest.mark.parametrize("asked, history", [
    ("who serviced my boiler", [{"question": "their page is https://docs.example/a, remember that", "answer": "Noted."}]),
    ("which page has my boiler rules", []),
    ("I want to read about the boiler rules online", []),
])
def test_a_page_they_gave_or_asked_for_stays(notebook, fake_ollama, asked, history):  # noqa: F811
    fake_ollama.librarian_reply = "Heatwise serviced the boiler in March: https://docs.example/a"
    assert "docs.example" in _final(notebook, asked, "chat", history=history)


def _in_pieces(fake_ollama, monkeypatch, size):  # noqa: ANN001, ANN202
    """The fake model's answers, sent `size` characters at a time."""
    split = lambda pieces: ({"content_delta": text[i : i + size]} for text in ["".join(p["content_delta"] for p in pieces)] for i in range(0, len(text), size))  # noqa: E731
    for name in ("chat_stream", "chat_tools_stream"):
        whole = getattr(type(fake_ollama), name)

        def in_pieces(self, *args, _whole=whole, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
            sent = list(_whole(self, *args, **kwargs))
            yield from split([p for p in sent if "content_delta" in p])
            yield from (p for p in sent if "content_delta" not in p)

        monkeypatch.setattr(type(fake_ollama), name, in_pieces)


@pytest.mark.parametrize("surface", ["chat", "agent"])
@pytest.mark.parametrize("size", [1, 7])
@pytest.mark.parametrize("answer, left", [
    ("The boiler was serviced in March by Heatwise.", "The boiler was serviced in March by Heatwise."),
    ("Heatwise did it in March:\n\n```\ncurl https://api.example.com/v1\n```", "```\ncurl https://api.example.com/v1\n```"),
    (f"Heatwise serviced the boiler in March. See <{PAGE}>", "Heatwise serviced the boiler in March."),
])
def test_the_pieces_an_answer_comes_in_change_nothing(ai_client, fake_ollama, monkeypatch, surface, size, answer, left):
    """A stream may break a word, a figure, a fence or an address anywhere: the check reads the whole of it."""
    _in_pieces(fake_ollama, monkeypatch, size)
    said = _asked_with(ai_client, fake_ollama, BOILER, "who serviced my boiler", answer, surface)
    assert left in said and "plumber-payments" not in said


@pytest.mark.parametrize("surface", ["chat", "agent"])
@pytest.mark.parametrize("note, asked, answer, shown, never", [
    (BOILER, "when is the next boiler service", "Your next boiler service is on 14 September. Heatwise will come at 9:15.", "Your next", "14"),
    (BOILER, "who serviced my boiler", "Heatwise serviced it. They charged £145 for it.", "Heatwise serviced it.", "145"),
    (PAY, "what is my salary", "Your salary is £42,000 a year.", "Your salary is", "42"),
])
def test_what_nothing_read_holds_is_never_on_the_page_unmarked(ai_client, fake_ollama, monkeypatch, surface, note, asked, answer, shown, never):
    """Stop keeps the words on the page and saves them: "14 September" stood there until the whole answer was checked."""
    _in_pieces(fake_ollama, monkeypatch, 3)
    for content in ("Snowdon trip: carry the new boots", note):
        ai_client.post("/entries", json={"content": content})
    fake_ollama.librarian_reply = answer
    on_page = [""]
    for event in _events(ai_client, asked, **SURFACES[surface]):
        if event.get("type") == "answer":
            on_page.append(on_page[-1] + event["delta"])
        elif event.get("type") == "answer_final":
            on_page.append(event["text"])
    assert any(shown in words for words in on_page), on_page
    #: The words held come in one piece, their mark in the next.
    assert not [words for words in on_page[:-2] if never in words], on_page


@pytest.mark.parametrize("answer", [
    "You earn £30,000 a year from April.", "The dentist is on 5 January at 3pm. Mia and Leo have school at 8.", "It is **£30,000**, from April.",
])
def test_what_was_read_streams_as_it_comes(answer):
    """No word of a true answer waits for more than the one after it."""
    read = own_facts.from_notes([{"content": text} for text in (PAY, SCHOOL, "Dentist on 5 January at 3pm")])
    out, behind, taken = "", 0, 0

    def words():  # noqa: ANN202
        nonlocal taken
        for word in answer.split(" "):
            taken += 1
            yield {"type": "answer", "delta": word + " "}

    for event in held_words.held_until_checked(words(), "what is my salary", lambda: read, NOW):
        out += event["delta"]
        behind = max(behind, taken - len(out.split()))
    assert out.strip() == answer and behind <= 2


@pytest.mark.parametrize("note, asked, answer, want", [
    (BOILER, "when is the next boiler service", "It is on 14 September.", CUT),
    (PAY, "what is my salary", "Your salary is 30k.", CLEAN),
    (SCHOOL, "how many children do I have", "You have two.", CLEAN),
    (BOILER, "who serviced my boiler", "Heatwise serviced it in March, for £120.", MARKED),
])
def test_an_answer_sent_in_one_piece_is_held_to_the_same(ai_client, fake_ollama, note, asked, answer, want):
    """`POST /chat` checked nothing: the invented date went out as it was written."""
    ai_client.post("/entries", json={"content": note})
    fake_ollama.librarian_reply = answer
    said = ai_client.post("/chat", json={"question": asked}).json()["ai_response"]
    assert said.startswith(answer) == (want != CUT) and (said == answer) == (want == CLEAN), said


@pytest.mark.parametrize("asked, read_as", [
    ("how do I contact sarah", "what is sarah's phone number?"),
    ("how do I call my dentist", "what is my dentist's phone number?"),
    ("how do I reach Priya", "what is Priya's phone number?"),
    ("how do I call a function in python", None),
    ("how do I call a web api with curl", None),
    ("how can I reach a wide audience", None),
    ("how do I reach the summit of Everest", None),
    ("how do I ring a bell", None),
    ("how do I call it back", None),
])
def test_only_someone_has_a_phone_number(asked, read_as):
    """"How do I call a web api with curl" was looked up as the phone number of "a web api with curl", and refused."""
    assert question_need.reach_as_number(asked) == (read_as or asked)


@pytest.mark.parametrize("question", ["when is the next boiler service due", "when is the next boiler service"])
def test_the_last_one_is_not_offered_as_the_date_of_the_next(client, question):
    client.post("/entries", json={"content": BOILER, "category": "Home"})
    said = client.post("/chat", json={"question": question, "composer_only": True}).json()["ai_response"]
    assert "no next date" in said and "serviced in March" in said and "The date you noted" not in said


def test_a_question_asked_before_is_not_read_as_the_name_of_that_chat(client):
    """A chat is named by its first question, so the same one asked again answered with the day that chat was started."""
    client.post("/entries", json={"content": BOILER, "category": "Home"})
    client.post("/conversations", json={"question": "when is the next boiler service", "answer": "In March."})
    said = client.post("/chat", json={"question": "when is the next boiler service due", "composer_only": True}).json()["ai_response"]
    assert "was started" not in said and "serviced in March" in said
    client.post("/conversations", json={"question": "Lisbon plans", "answer": "Two days."})
    for asked in ("when was the Lisbon plans chat started", "when did I start the chat Lisbon plans", "when was the chat called Lisbon plans made"):
        said = client.post("/chat", json={"question": asked, "composer_only": True}).json()["ai_response"]
        assert "**Lisbon plans**" in said and "was started" in said, asked
