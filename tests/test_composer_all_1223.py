"""The composer rows of 2026-12-23: a question the notes do not answer names what they lack, a reminder of the
name stands in for a missing note, and a first "test" is met with what to do next. Each row is asked in words its
ledger entry does not use. No model; a fixed clock."""

from __future__ import annotations

from datetime import datetime

import pytest

from tests import _seed_follow_1222 as base
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


@pytest.fixture
def ask(client, session, monkeypatch):
    """`ask(notes, *questions, seed=False, reminders=())`: the last question's event, each earlier one in its history."""
    from tessellate.core.database import Reminder
    from tessellate.entry import manager

    pin_clock(monkeypatch, base.NOW)

    def run(notes, *questions, seed=False, reminders=()):  # noqa: ANN001, ANN202
        if seed:
            base.seed(session)
        for text in notes:
            entry = manager.create_entry(session, text, category_name="General")
            entry.created_at = entry.updated_at = datetime(2026, 12, 10, 9)
        for text, due in reminders:
            session.add(Reminder(text=text, due_at=datetime.fromisoformat(due)))
        session.commit()
        history: list[dict] = []
        event: dict = {}
        for q in questions:
            event = _chat(client, q, history)
            frame = (event.get("frame") or [{}])[0].get("frame")
            titles = [str(r.get("content") or "").split("\n")[0].lstrip("# ")[:80] for m in event.get("meta", [])[-1:] for r in m.get("raw_results") or []]
            history.append({"question": q, "answer": event["text"], "objects": titles[:5], **({"frame": frame} if frame else {})})
        return event

    return run


NOTES = ["# Oil change\n\nThe garage did it in March.", "Make the change easy, then make the easy change.",
         "Hall paint is Skimming Stone. Bedroom paint is Pale Powder, a light blue.", "Bread needs 12 hours in the fridge."]


@pytest.mark.parametrize(("asked", "said"), [
    ("when is the dentist", "do not say when the dentist is"),
    ("where is the spare key", "do not say where the spare key is"),
    ("When does Jo's passport expire", "do not say when Jo's passport expires"),
    ("When does Jo's visa run out", "do not say when Jo's visa runs out"),
    ("When does my passport expire", "do not say when your passport expires"),
    ("when does the warranty expire", "do not say when the warranty expires"),
    ("what is the capital of France", "The capital of France is **Paris**.\n\n*General knowledge, not from your notes"),  # answered since 2026-12-26, and still said not to be the notes
])
def test_a_miss_on_a_thing_of_ones_own_says_what_the_notes_lack(ask, asked, said):
    text = ask(NOTES, asked)["text"]
    assert said in text, text


@pytest.mark.parametrize("asked", ["how often should I change the filter", "when did I last change the filter"])
def test_a_verb_alone_finds_no_note(ask, asked):
    assert "easy change" not in ask(NOTES, asked)["text"]


def test_how_often_is_asked_of_the_note_that_names_the_thing(ask):
    text = ask(NOTES, "how often should I change my oil")["text"]
    assert "easy change" not in text and "The garage did it in March" in text, text


@pytest.mark.parametrize("asked", ["What colour is the bathroom paint", "what colour is the kitchen paint?"])
def test_another_rooms_paint_is_the_closest_note_and_not_the_answer(ask, asked):
    text = ask(NOTES, asked)["text"]
    assert text.startswith("Your notes do not say what colour the ") and "Skimming Stone" in text, text


@pytest.mark.parametrize("asked", ["tell me about the boiler", "what do I know about the boiler", "boiler", "do I have anything on the boiler?", "find boiler", "search for boiler"])
def test_a_reminder_of_the_name_is_said_when_no_note_has_it(ask, asked):
    text = ask(["Bread needs 12 hours in the fridge."], asked, reminders=[("Boiler service", "2027-01-12T09:00:00")])["text"]
    assert text == "No note on “boiler”, but you have a reminder: “Boiler service”, due 12 January 2027 at 9am."


def test_two_reminders_of_a_name_are_counted_and_listed_soonest_first(ask):
    text = ask([], "plumber", reminders=[("Pay the plumber", "2027-01-08T15:30:00"), ("Call the plumber", "2027-01-05T09:00:00")])["text"]
    assert "two reminders" in text and text.index("Call the") < text.index("Pay the"), text


@pytest.mark.parametrize(("name", "said"), [("Marek Nowak", "a contact called “[Marek Nowak](#/library/contacts/"), ("Learn the cello", "a goal called “[Learn the cello](#/notes/goals/")])
def test_a_bare_name_of_a_contact_or_a_goal_is_that_item(ask, session, name, said):
    from tessellate.core.database import Goal
    from tessellate.core.database_contacts import Contact

    session.add_all([Contact(name="Marek Nowak"), Goal(title="Learn the cello")])
    text = ask(["Bread needs 12 hours in the fridge."], name)["text"]
    assert said in text, text


def test_a_short_note_is_found_by_its_title(ask):
    assert "Plant garlic" in ask(["# Garden\n\nPlant garlic."], "garden")["text"]


@pytest.mark.parametrize("asked", ["test", "second test", "this is a test", "one more test"])
def test_a_test_message_is_met_as_one_with_the_next_steps(ask, asked):
    event = ask(["Bread needs 12 hours in the fridge.", "Test the backup on Friday."], asked)
    asks = [a for o in event.get("offer", []) for a in o["offer"].get("asks") or []]
    assert "search?" in event["text"] and "backup" not in event["text"], event["text"]
    assert asks[:3] == ["Show my notes about test", "Show my newest notes", "What can you do?"], asks


@pytest.mark.parametrize("asked", ["test", "is this working"])
def test_a_ping_no_note_mentions_still_offers_two(ask, asked):
    asks = [a for o in ask(["Bread needs 12 hours."], asked).get("offer", []) for a in o["offer"].get("asks") or []]
    assert "Show my newest notes" in asks and "Show my notes about test" not in asks, asks


@pytest.mark.parametrize("ahead", ["a month before", "2 weeks before", "three weeks before that"])
def test_a_reminder_counted_back_to_a_past_day_says_which_day_that_was(ask, ahead):
    text = ask([], "when is mum's birthday", f"remind me {ahead}", seed=True)["text"]
    assert "counting back from 3 January 2027" in text and "remind me the day before" in text, text


@pytest.mark.parametrize("asked", ["how much of the harbor budget is left", "how much is left for harbor", "what is left of the budget"])
def test_what_is_left_is_the_budget_less_what_was_spent(ask, asked):
    assert ask([], asked, seed=True)["text"].startswith("$52,800 left: “Spent $31,200 of $84,000")


@pytest.mark.parametrize("asked", ["how much have we spent on Harbor", "what have we spent on harbor so far"])
def test_a_comma_in_a_figure_ends_no_clause(ask, asked):
    text = ask([], asked, seed=True)["text"]
    assert "$31,200" in text and "$31 " not in text and "$31:" not in text, text


def test_two_budgets_leave_the_bare_question_to_the_other_readers(ask):
    text = ask(["# Kitchen\n\nSpent $200 of $900 so far."], "what is left of the budget", seed=True)["text"]
    assert "52,800" not in text and "$700" not in text, text


#: Told in the piece beside the others; the count over them went with the owner's "no stock lines" (L-chat-8503).
@pytest.mark.parametrize("asked", ["what do I know about harbor", "tell me about the harbor"])
def test_a_note_that_names_the_topic_is_told_with_the_rest_and_not_loose(ask, asked):
    text = ask(["The harbor wall walk takes an hour at low tide."], asked, seed=True)["text"]
    assert "harbor wall walk takes an hour" in text and "Priya Shah: PM on Harbor" in text and "loosely" not in text, text


@pytest.mark.parametrize("asked", ["summarize my running notes", "summarise my notes on running", "summarise everything about running"])
def test_the_plan_leads_a_summary_of_its_topic(ask, session, asked):
    from tessellate.entry import manager

    base.seed(session)
    manager.create_entry(session, "# Running shoes\n\nBought the blue pair for 120.", category_name="Health", tags=["running"])
    text = ask([], asked)["text"]
    assert text.index("Marathon training plan") < text.index("Running shoes") < text.index("Ran 5 km"), text


@pytest.mark.parametrize("asked", ["what do I know about Lisbon and flights and food", "what do I know about Lisbon and food"])
def test_each_heading_holds_the_notes_the_lead_counts_for_it(ask, asked):
    text = ask(["# Lisbon\n\nLisbon flights leave at 7.", "The best food in Lisbon was at the market.", "Bread needs 12 hours."], asked)["text"]
    sections = {part.split("**")[0]: part.count("\n- ") for part in text.split("\n\n**")[1:]}
    assert text.startswith("Two notes mention Lisbon") and sections["Lisbon"] == 2 and sections["Food"] == 1, text
    assert sections.get("Flights", 1) == 1 and "under Food" in text, text


@pytest.mark.parametrize(("asked", "note"), [("who is Priya?", "Priya Shah: PM on Harbor"), ("who is Sam?", "Sam Lee: your manager. He wants"), ("who is Maya?", "Maya is the lead designer")])
def test_who_is_leads_with_the_note_titled_for_them(ask, asked, note):
    assert note in ask([], asked, seed=True)["text"].split("\n\n")[0]


HARBOR = "tell me about the Harbor project"


@pytest.mark.parametrize(("questions", "said"), [
    ((HARBOR, "who is on it?"), ("Priya", "Maya", "Tom Becker")),
    ((HARBOR, "who's involved?"), ("Priya", "Maya", "Tom Becker")),
    (("who is on the harbor project",), ("Priya", "Maya", "Tom Becker")),
    (("what is project orion", "who is working on it?"), ("Sam Lee",)),
])
def test_who_is_on_it_names_the_people_the_notes_give_a_part(ask, questions, said):
    text = ask([], *questions, seed=True)["text"]
    assert all(name in text for name in said) and "comes up once" not in text, text


def test_who_else_leaves_out_who_was_named(ask):
    text = ask([], HARBOR, "who else is on it?", seed=True)["text"]
    assert text.startswith("Tom Becker: ") and "Priya" not in text, text


def test_who_is_on_a_thing_that_names_nobody_says_so(ask):
    assert ask([], "tell me about the Japan trip", "who is on it?", seed=True)["text"].startswith("Your notes name nobody on it")


FINISHED = ["Shipped the export fix on Friday.", "Finished the tax return and posted it.", "Family plan: ship the oven back.",
            "Almost finished the garden wall.", "Finished half of the essay.", "The login page went live on Monday."]


@pytest.mark.parametrize(("asked", "yes"), [
    ("Is the export fix done", True), ("did the export fix ship?", True), ("have I finished the export fix", True),
    ("is the export fix ready", True), ("is the tax return done?", True), ("is the login page live", True), ("is the login page finished", True),
    ("is the oven shipped", False), ("is the garden wall finished", False), ("is the essay done", False), ("is the tax return shipped", False),
])
def test_a_finished_thing_is_a_yes_and_a_plan_or_a_part_is_not(ask, asked, yes):
    text = ask(FINISHED, asked)["text"]
    assert text.startswith("Yes") is yes, text


def test_a_later_line_that_takes_the_finish_back_wins(ask, session):
    from tessellate.entry import manager

    ask(FINISHED, "is the export fix done")
    manager.create_entry(session, "The export fix is not done, it broke again.", category_name="General").created_at = datetime(2026, 12, 11, 9)
    session.commit()
    assert ask([], "is the export fix done")["text"].startswith("No")


DECIDED = ["# Decision: Postgres over Mongo\n\nWe picked it for the reporting joins.", "Bread needs 12 hours in the fridge."]


@pytest.mark.parametrize("asked", ["What did I decide about the database", "which database did we choose", "what database did we go with?"])
def test_a_decision_is_found_by_the_kind_of_thing_chosen(ask, asked):
    assert "Your decision about the database was on 10 December: Postgres over Mongo" in ask(DECIDED, asked)["text"]


@pytest.mark.parametrize("asked", ["what did I decide about the car", "which bank did I pick"])
def test_a_decision_of_another_kind_is_not_offered(ask, asked):
    assert "Postgres" not in ask(DECIDED, asked)["text"]


READING = "what is on my reading list"


@pytest.mark.parametrize(("questions", "item"), [
    (("tell me about The Second Sleep",), "“The Second Sleep” is number 2 of 3"), (("what do I know about Piranesi",), "“Piranesi” is number 1 of 3"),
    ((READING, "the second one"), "“The Second Sleep” is number 2 of 3"), ((READING, "tell me about the first one"), "“Piranesi” is number 1 of 3"),
    ((READING, "what about the last one"), "“Middlemarch” is number 3 of 3"),
])
def test_a_line_of_a_list_asked_about_is_that_line(ask, questions, item):
    text = ask([], *questions, seed=True)["text"]
    assert text.startswith(item) and "Reading list" in text, text


def test_a_list_line_another_note_tells_of_is_that_notes(ask):
    text = ask(["# Piranesi\n\nA man lives alone in a house of statues."], "tell me about Piranesi", seed=True)["text"]
    assert "house of statues" in text, text
    assert "You wrote more of it" in ask([], READING, "the first one")["text"]


def test_a_title_with_its_own_quote_marks_is_quoted_once(ask):
    text = ask(['The poster "Never let me go" is on the landing.'], "is the poster on the landing")["text"]
    assert "“The poster ‘Never let me go’ is on the landing”" in text, text


@pytest.mark.parametrize(("line", "said"), [
    ("Put ““Never let” poster” on the whiteboard", "Put “‘Never let’ poster” on the whiteboard"),
    ('Take “"Never let"” off the whiteboard', "Take “Never let” off the whiteboard"),
    ("Connect “A” to “B” on the whiteboard", "Connect “A” to “B” on the whiteboard"),
    ("Change “a” on the whiteboard to “half a “quote”", "Change “a” on the whiteboard to “half a “quote”"),
    ('Move “the 5" pipe” left', 'Move “the 5" pipe” left'),
])
def test_an_act_line_quotes_a_name_once(line, said):
    from tessellate.ai import quote_marks

    assert quote_marks.nested(line) == said


def test_an_act_on_a_note_titled_with_quotes_reads_once(session):
    from tessellate.ai import acts
    from tessellate.entry import manager

    manager.create_entry(session, '# "Never let me go" poster\n\nOn the landing.', category_name="General")
    planned = acts.preview(session, acts.parse("pin the never let me go poster note", base.NOW))
    line = planned["line"] + str((planned.get("card") or {}).get("label"))
    assert "Never let me go" in line and "““" not in line and '“"' not in line, line


@pytest.mark.parametrize("note", ["Shipped the export fix today.", "Yesterday we shipped the export fix.", "The export fix was shipped on Monday."])
def test_the_day_a_thing_was_shipped_is_not_part_of_its_name(ask, note):
    text = ask([note], "did the export fix ship")["text"]
    assert text.startswith("Yes."), text


def test_a_day_named_with_the_thing_is_not_the_thing(ask):
    text = ask(["Make the change easy to see."], "when should I change the filter tomorrow")["text"]
    assert "“filter”" in text and "tomorrow" not in text, text
