"""Answers with no model to a blind set of misses, by class (L-chat-8402, 26 Dec)."""

import pytest

from tests.test_composer_route_688 import _ask

LISTS = [
    "Reading pile\n- [x] Middlemarch\n- [ ] The Dispossessed\n- [ ] Silas Marner",
    "Films to watch\n- [x] Paddington\n- [ ] Stalker",
    "Camping\n- [ ] tent pegs\n- [ ] gas canister\n- [x] head torch",
    "Garden jobs\n- [ ] Order compost\n- [ ] Draft the planting plan\n- [x] Oil the shears",
    "Committee\nRosa wants the planting plan draft by 3 May.",
]


def _notes(client, notes):
    for note in notes:
        client.post("/entries", json={"content": note})


@pytest.mark.parametrize(
    "ask, has, lacks",
    [
        ("which reading pile books haven't I read yet", ["Dispossessed", "Silas Marner"], ["Middlemarch"]),
        ("which films havent i watched", ["Stalker"], ["Paddington"]),
        ("what films have I not seen yet", ["Stalker"], ["Paddington"]),
        ("what's left on my garden jobs list", ["Order compost", "planting plan"], ["shears", "Stalker"]),
        ("what do I still need for camping", ["tent pegs", "gas canister"], ["head torch", "compost"]),
        ("what do i still need to pack for camping", ["tent pegs", "gas canister"], ["head torch"]),
        ("which films are left to watch", ["Stalker"], ["Paddington"]),
        ("what have I still got to do on the garden jobs", ["Order compost", "planting plan"], ["shears"]),
    ],
)
def test_the_unticked_items_of_the_list_named(client, session, ask, has, lacks):
    _notes(client, LISTS)
    said = _ask(client, ask)["text"].lower()
    for word in has:
        assert word.lower() in said, said
    for word in lacks:
        assert word.lower() not in said, said


@pytest.mark.parametrize("ask", ["which plays haven't I seen", "what do i still need for the wedding", "which bills haven't i paid"])
def test_a_list_no_note_holds_is_not_answered_with_another(client, session, ask):
    _notes(client, LISTS)
    said = _ask(client, ask)["text"]
    assert "compost" not in said and "tent pegs" not in said and "Stalker" not in said, said


@pytest.mark.parametrize("wish", ["Rosa wants the planting plan draft by 3 May.", "Rosa needs the draft planting plan next week."])
def test_somebody_wanting_a_thing_is_no_record_that_it_was_done(client, session, wish):
    _notes(client, [LISTS[3], f"Committee\n{wish}"])
    said = _ask(client, "what's left on my garden jobs list")["text"].lower()
    assert "planting plan" in said and "as done" not in said, said


ROTA = [
    "Staff\nDana Whitlock is the branch manager. She signs off leave.",
    "Outgoings\nI pay £152 council tax and £40 water each month.",
    "Allotment\nThe allotment waiting list is run by the parish clerk.",
    "Heating\nThe plumber is coming about the radiator on Friday.",
    "Harbour walk\nThe lantern festival starts at the harbour.",
]


@pytest.mark.parametrize(
    "ask, has",
    [
        ("who's my manger", "Dana Whitlock"),
        ("whos the manger", "Dana Whitlock"),
        ("how much is councel tax", "£152"),
        ("what do i pay for councl tax", "£152"),
        ("when is the plumper coming", "Friday"),
        ("what about the allotmant list", "parish clerk"),
        ("where does the lantarn festival start", "harbour"),
    ],
)
def test_one_slip_from_a_word_of_the_notebook_is_that_word(client, session, ask, has):
    _notes(client, ROTA)
    said = _ask(client, ask)["text"]
    assert has in said, said


@pytest.mark.parametrize(
    "word, vocabulary",
    [
        ("manage", {"manager"}),  # an everyday word is left alone
        ("managers", {"manager"}),  # the same word with an ending
        ("plumber", {"plumber", "number"}),  # held as typed
        ("mango", {"manger", "mango"}),
        ("lantarn", {"lantern", "lantarm"}),  # two it could be: no guess
    ],
)
def test_a_word_that_is_not_a_slip_is_left_as_typed(word, vocabulary):
    from tessellate.ai import typo_context

    assert typo_context.notebook_word(word, frozenset(vocabulary)) is None


DATED = [
    "Car\nThe car's MOT is booked on 18 March 2027 at 10am at Kwik garage.",
    "Errand tasks\n- [ ] Draft the report\n- [x] Send invoice",
]


@pytest.mark.parametrize(
    "ask, hour",
    [
        ("remind me the night before the MOT", "8pm"),
        ("remind me about the MOT the night before", "8pm"),
        ("remind me about the MOT the evening before", "8pm"),
        ("set a reminder for the night before the car's MOT", "8pm"),
        ("remind me the morning of the MOT", "9am"),
        ("remind me the day before the MOT", "9am"),
    ],
)
def test_a_reminder_counted_from_an_event_in_a_note_takes_its_day(client, session, ask, hour):
    _notes(client, DATED)
    said = _ask(client, ask)["text"]
    assert "your Car note" in said and hour in said, said
    day = "Thursday 18 March" if "morning of" in ask else "Wednesday 17 March"
    assert f"What time on {day}" in said, said



@pytest.mark.parametrize(
    "ask",
    ["add ring the vet to my errand tasks", "add 'book the venue' to my Errand tasks list", "put 'post the form' on my errand tasks",
     "add call Ola to errand tasks", "add email Ines to the errand tasks please", "stick 'order ink' on my errand tasks"],
)
def test_a_line_for_a_named_task_list_is_offered(client, session, ask):
    _notes(client, DATED)
    said = _ask(client, ask)["text"]
    assert "Errand tasks" in said and "could not tell" not in said, said


@pytest.mark.parametrize("ask", ["add bin day to my reminders", "add milk to my open tasks", "what do I add to my errand tasks"])
def test_not_every_tasks_is_a_note(client, session, ask):
    _notes(client, DATED)
    said = _ask(client, ask)["text"]
    assert "end of “Errand tasks”" not in said, said


def _general(ask):
    from datetime import date

    from tessellate.ai import composer_general

    made = composer_general.answer(ask, date(2026, 12, 26), "s")
    return made.text if made else ""


@pytest.mark.parametrize(
    "ask, has",
    [
        ("python reverse a string", "[::-1]"),
        ("python to reverse a string", "[::-1]"),
        ("SELECT title FROM books WHERE year < 1990", "`year` is less than 1990"),
        ("explain select * from orders order by total desc limit 3", "largest or latest"),
        ("SELECT id FROM pets", "every row comes back"),
        ("5k at 5 min per km how long", "25 minutes"),
        ("at 9:30 per mile how long will 3 miles take", "28 minutes"),
        ("how long to run a marathon at 6 min per km", "4 hours 13 minutes"),
        ("marathon in km", "42.195 km"),
        ("30 biscuits between 7 kids, how many each", "4 each, with 2 left over"),
        ("18 stickers, 3 children, how many does each get", "6 stickers each"),
        ("write a joke about owls", "Not from your notes"),
        ("my exam is on monday and i'm freaking out", "nerves"),
        ("screenshot on android", "**Android:**"),
        ("how do i take a screenshot on windows", "**Windows:**"),
    ],
)
def test_a_general_ask_is_answered_by_its_own_writer(ask, has):
    assert has in _general(ask), _general(ask)


def test_naming_one_device_gives_that_device_alone():
    assert "**Windows:**" not in _general("sending a screenshot on a mac")
    both = _general("how do i take a screenshot")
    assert "**Mac:**" in both and "**Windows:**" in both


@pytest.mark.parametrize("ask", ["python reverse the decision in my notes", "how long is my 10k plan", "6 friends came, how many notes mention each"])
def test_an_ask_of_the_notebook_is_not_taken(ask):
    said = _general(ask)
    assert "per km" not in said and "each**" not in said and "[::-1]" not in said, said


@pytest.mark.parametrize("ask", ["python code to reverse a string", "python reverse a string"])
def test_code_is_answered_over_a_notes_reader(client, session, ask):
    _notes(client, ["Decisions\nWe decided to reverse the discount."])
    assert "[::-1]" in _ask(client, ask)["text"]


@pytest.mark.parametrize("ask", ["what can i make with eggs spinach and feta", "what could I cook with feta, eggs and spinach"])
def test_ingredients_named_give_a_dish_using_all_of_them(client, session, ask):
    said = _ask(client, ask)["text"]
    assert "uses all of it" in said, said


DAYS = [
    "Family\nPriya swims on Mondays and Fridays.\nBen has piano on Wednesdays at 4pm.",
    "Holiday money\nHoliday budget: 1,200",
    "Gran\nGran can't stand coriander and is allergic to nuts.",
    "Passport\nPassport expires 3 February 2028.",
    "Peru\nPeru trip is in early April 2028 for two weeks.",
    "Passport forms\nCheck renewal: it costs about 90 by post.",
    "Lisbon\nLisbon weekend is 12-14 May 2027.",
    "Oslo\nOslo visit in December 2027.",
]


@pytest.mark.parametrize(
    "ask, has",
    [
        ("when does Priya swim", "Mondays and Fridays"),
        ("what days does Priya swim", "Mondays and Fridays"),
        ("what day does Priya swim", "Mondays"),
        ("when is Ben's piano", "Wednesdays"),
        ("whats my holiday budget", "1,200"),
        ("how much is the holiday budget", "1,200"),
        ("what should I avoid giving Gran", "allergic to nuts"),
        ("anything I shouldn't cook for Gran", "coriander"),
        ("is there anything I should not buy for Gran", "coriander"),
        ("is my passport ok for Peru", "before the Peru trip (early April 2028)"),
        ("will my passport still be valid for the Peru trip", "No."),
        ("is my passport in date for Lisbon", "Yes on the dates"),
        ("is my passport good for Oslo", "Only just"),
    ],
)
def test_days_and_limits_are_said_from_the_note(client, session, ask, has):
    _notes(client, DAYS)
    said = _ask(client, ask)["text"]
    assert has in said, said
    assert not any(sign in said for sign in "£$€") or "90 by post" in said, said


@pytest.mark.parametrize("ask", ["is my passport ok for Chile", "is my visa ok for Peru", "what should I avoid giving Ben"])
def test_what_no_note_holds_gets_no_verdict(client, session, ask):
    _notes(client, DAYS)
    said = _ask(client, ask)["text"]
    assert not said.startswith(("No.", "Yes", "Only just")) and "allergic" not in said, said


@pytest.mark.parametrize(
    "ask, has",
    [
        ("fix the grammar: we was going to booked it but she didnt had cash", "We were going to book it but she didn't have cash."),
        ("fix the grammar: they wants to planned a trip", "to plan a trip"),
        ("fix the grammar: he didnt went and i need to sent it", "didn't go and I need to send it"),
        ("make this more polite: send the invoice by Monday or there will be trouble", "send the invoice by Monday?"),
        ("rewrite politely: return my drill tonight or else", "return my drill tonight?"),
        ("make this nicer: pay me by the 3rd or i'll have to report you", "pay me by the 3rd?"),
        ("write an out of office for 4-5 march", "away from 4 to 5 March and will be back on Monday 8 March"),
        ("write an out of office from 12 to 13 april", "back on Wednesday 14 April"),
        ("write a text cancelling lunch because the car broke down", "Sorry, I need to cancel lunch because the car broke down."),
        ("write a message cancelling drinks as i have a cold", "cancel drinks because I have a cold"),
        ("write a thank you note to uncle raj for the atlas", "Dear Uncle Raj"),
        ("write a message asking Sara for the 30 pounds", "Hi Sara,"),
        ("write an email to Ms Adler saying the shower has stopped working", "Repair request"),
        ("write a birthday poem for my gran who loves knitting", "knitting"),
        ("write a birthday poem for my gran who loves knitting", "way it lights your face"),
    ],
)
def test_a_rewrite_or_a_piece_says_what_the_ask_gives(ask, has):
    assert has in _general(ask), _general(ask)


@pytest.mark.parametrize(
    "ask, keeps",
    [
        ("rewrite politely: call the bank or post the form", "or post the form"),
        ("fix the grammar: i want to bed early", "to bed"),
        ("write a letter cancelling my dinner club membership", "membership"),
    ],
)
def test_what_is_no_threat_or_plan_is_left_alone(ask, keeps):
    assert keeps in _general(ask), _general(ask)


OWED = ["Lending\nOmar owes me £18 for the train. I owe Mei £5.", "Gran\nGran loves crosswords and hates fuss."]


def test_the_sum_and_the_reason_come_from_the_note(client, session):
    _notes(client, OWED)
    said = _ask(client, "write a message asking omar for the money he owes me")["text"]
    assert "Hi Omar," in said and "£18 for the train" in said, said


def test_nothing_is_filled_that_no_note_says(client, session):
    _notes(client, OWED)
    said = _ask(client, "write a message asking mei for the money she owes me")["text"]
    assert "[amount]" in said and "£" not in said, said


def test_a_poem_takes_what_they_like_from_a_note(client, session):
    _notes(client, OWED)
    assert "crosswords" in _ask(client, "write a birthday poem for gran")["text"]


def test_a_time_word_leaves_the_verb_after_didnt_alone():
    said = _general("fix the grammar: sam and i was going to booked it yesterday but we didnt had cash")
    assert "going to book it" in said and "didn't have cash" in said, said


def test_re_before_a_word_is_not_joined_to_it():
    from tessellate.ai import spelling

    assert spelling.rejoin("email mei re annual leave".split())[2:4] == ["re", "annual"]
