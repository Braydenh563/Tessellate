"""L-chat-8502: told a fact that changes an older note, Chat names that note and offers to update it or to save a new one
linked to it; two facts are offered as two notes. No model anywhere: the notes and the messages are invented."""

import re

import pytest

from tessellate.ai import told_facts

from tests import _seed_r9_1109 as r9

NOTES = {
    "dinner": "Priya's graduation dinner is on 14 January at the harbour restaurant, table for six.",
    "omar": "Omar is moving to Leeds in February, he needs boxes.",
    "van": "The van is booked with Halden Hire for 3 January, 9am, £85.",
    "dentist": "Dentist on 8 January at 2pm with Dr Kemp.",
    "pottery": "Pottery class is Tuesdays 7pm at the arts centre.",
    "museum": "Priya and I met in 2019. She works at the museum now, mostly on weekends.",
    "home": "Address book\n\nMy address is 12 Oak Street.\nLandlord: Tom Reed",
    "diary": "Went to the pottery class on 3 December and it was lovely.",
}


@pytest.mark.parametrize("said, want", [
    ("Priya's graduation dinner moved to 21 January and Omar is moving to York instead", ["Priya's graduation dinner moved to 21 January", "Omar is moving to York instead"]),
    ("The van costs 95 now. Pottery class moved to Thursdays", ["The van costs 95 now", "Pottery class moved to Thursdays"]),
    ("btw my landlord is called Bea", ["my landlord is called Bea"]),
    ("Fish and chips is on the menu tonight", ["Fish and chips is on the menu tonight"]),
    ("I've switched to oat milk", ["I've switched to oat milk"]),
    ("The cost of works is now £40", ["The cost of works is now £40"]),
    ("the work is finished", ["the work is finished"]),
])
def test_a_message_is_read_as_the_facts_it_tells(said, want):
    assert told_facts.facts(said) == want


@pytest.mark.parametrize("said", [
    "when is the dentist?", "when is the dentist", "what do I know about Priya", "remind me to call Sam on Friday", "I'm so tired", "you are great", "that is wrong",
    "it is lovely", "wait are you an AI", "today's date is what", "longest run of days with a note", "wen is mums brithday", "waht is the rent", "the van service is when exactly", "so is he coming", "pottery class", "priya", "open the van note", "the van note is wrong", "thanks", "what's on today", "the second one is better", "do the thing", "I miss Priya",
    "is the dentist at 3", "show me what is due", "your answer is too long", "find notes that are about Priya", "the notes about Priya are missing",
    "number of work notes", "count my work notes", "total of my paint costs note",
])
def test_a_question_an_order_or_small_talk_tells_nothing(said):
    assert told_facts.facts(said) == []


@pytest.fixture
def notebook(client, monkeypatch):
    r9.fix_clock(monkeypatch)
    ids = {name: client.post("/entries", json={"content": text}).json()["id"] for name, text in NOTES.items()}

    def ask(question, history=None):
        out = r9.ask(client, question, history=history)
        return out["text"], out["events"]

    def text_of(name):
        return client.get(f"/entries/{ids[name]}").json()["content"]

    def everything():
        rows = client.get("/entries", params={"limit": 100}).json()
        return [r["content"] for r in (rows["entries"] if isinstance(rows, dict) else rows)]

    ask.ids, ask.text_of, ask.everything, ask.client = ids, text_of, everything, client
    return ask


def _asks(events):
    return [a for e in events if e.get("type") == "offer" for a in e["offer"].get("asks") or []]


def _then(ask, said, reply):
    text, _events = ask(said)
    return ask(reply, [{"question": said, "answer": text}])


@pytest.mark.parametrize("said, note, was, now, after", [
    ("Priya's graduation dinner moved to 21 January", "dinner", "14 January", "21 January", "Priya's graduation dinner is on 21 January at the harbour restaurant, table for six."),
    ("Priya's dinner is now on 21 January", "dinner", "14 January", "21 January", "Priya's graduation dinner is on 21 January at the harbour restaurant, table for six."),
    ("the dinner for Priya got moved from 14 January to 21 January at 7pm", "dinner", "14 January", "21 January at 7pm",
     "Priya's graduation dinner is on 21 January at 7pm at the harbour restaurant, table for six."),
    ("Omar is moving to York instead", "omar", "Leeds", "York", "Omar is moving to York in February, he needs boxes."),
    ("The van costs 95 now", "van", "£85", "£95", "The van is booked with Halden Hire for 3 January, 9am, £95."),
    ("The dentist is at 3pm now", "dentist", "2pm", "3pm", "Dentist on 8 January at 3pm with Dr Kemp."),
    ("Pottery class moved to Thursday", "pottery", "Tuesdays", "Thursdays", "Pottery class is Thursdays 7pm at the arts centre."),
    ("Priya works at the gallery now", "museum", "the museum", "the gallery", "Priya and I met in 2019. She works at the gallery now, mostly on weekends."),
    ("my address is 4 Birch Road", "home", "12 Oak Street", "4 Birch Road", "Address book\n\nMy address is 4 Birch Road.\nLandlord: Tom Reed"),
    ("my landlord is now Bea Holt", "home", "Tom Reed", "Bea Holt", "Address book\n\nMy address is 12 Oak Street.\nLandlord: Bea Holt"),
])
def test_a_fact_that_changes_an_older_note_names_it_and_a_yes_updates_it(notebook, said, note, was, now, after):
    text, events = notebook(said)
    assert f"(#/notes/{notebook.ids[note]})" in text and was in text and now in text and text.endswith("?"), text
    assert _asks(events) == ["Update that note", "Save a new one linked to it"]
    _text, events = notebook("yeah sure", [{"question": said, "answer": text}])
    act = next(e for e in events if e.get("type") == "act")
    assert act["done"] and act["undo"]
    assert notebook.text_of(note) == after
    assert len(notebook.everything()) == len(NOTES)


def test_undo_puts_the_older_note_back(notebook):
    _text, events = _then(notebook, "The dentist is at 3pm now", "yes")
    act = next(e for e in events if e.get("type") == "act")
    done = notebook.client.post("/chat/command/run", json={"steps": act["undo"], "skipped": []}).json()
    assert done["ok"] and notebook.text_of("dentist") == NOTES["dentist"]


@pytest.mark.parametrize("reply", ["Save a new one linked to it", "no, a new note", "the second", "save it as a new note please"])
def test_the_other_choice_saves_a_new_note_linked_to_the_older_one(notebook, reply):
    _text, events = _then(notebook, "Omar is moving to York instead", reply)
    act = next(e for e in events if e.get("type") == "act")
    assert act["done"] and notebook.text_of("omar") == NOTES["omar"]
    new = [t for t in notebook.everything() if t not in NOTES.values()]
    assert new == ["Omar is moving to York instead"]
    linked = notebook.client.get(f"/entries/{notebook.ids['omar']}/connections").json()
    assert "York" in str(linked), linked


def test_a_no_changes_nothing_and_says_so(notebook):
    text, _events = _then(notebook, "Omar is moving to York instead", "no thanks")
    assert text == "Left as it is." and sorted(notebook.everything()) == sorted(NOTES.values())


def test_a_thing_called_off_is_added_to_its_note(notebook):
    text, events = notebook("The pottery class is cancelled")
    assert f"(#/notes/{notebook.ids['pottery']})" in text and _asks(events) == ["Add it to that note", "Save a new one linked to it"], text
    _then(notebook, "The pottery class is cancelled", "ok")
    assert re.fullmatch(re.escape(NOTES["pottery"]) + r"\n\nUpdate, \d+ \w+: The pottery class is cancelled\.", notebook.text_of("pottery"))


def test_a_note_that_already_says_it_is_named_and_nothing_is_offered(notebook):
    text, events = notebook("The dentist is at 2pm")
    assert "already says" in text and f"(#/notes/{notebook.ids['dentist']})" in text and not _asks(events)


# --- several facts -----------------------------------------------------------

BOTH = "Priya's graduation dinner moved to 21 January and Omar is moving to York instead"


def test_two_facts_that_change_two_notes_are_offered_together_and_a_yes_does_both(notebook):
    text, events = notebook(BOTH)
    assert all(f"(#/notes/{notebook.ids[n]})" in text for n in ("dinner", "omar")), text
    assert _asks(events) == ["Do both", "Save them as two new notes"]
    _text, events = notebook("yes please", [{"question": BOTH, "answer": text}])
    assert "21 January" in notebook.text_of("dinner") and "York" in notebook.text_of("omar")
    assert len(next(e for e in events if e.get("type") == "act")["undo"]) == 2


@pytest.mark.parametrize("reply, changed", [("only the first", "dinner"), ("just the Omar one", "omar"), ("yes but not the first", "omar"), ("the second one", "omar")])
def test_one_of_two_can_be_picked(notebook, reply, changed):
    _then(notebook, BOTH, reply)
    assert [n for n in ("dinner", "omar") if notebook.text_of(n) != NOTES[n]] == [changed]


def test_two_new_facts_are_offered_as_two_notes(notebook):
    said = "Bea is allergic to walnuts and the allotment opens at 8"
    text, events = notebook(said)
    assert "two notes" in text and _asks(events) == ["Save two notes", "Save it as one note"], text
    _text, events = notebook("go on", [{"question": said, "answer": text}])
    new = [t for t in notebook.everything() if t not in NOTES.values()]
    assert sorted(new) == ["Bea is allergic to walnuts", "The allotment opens at 8"]
    assert len(next(e for e in events if e.get("type") == "act")["undo"]) == 2


def test_two_new_facts_can_be_one_note(notebook):
    said = "Bea is allergic to walnuts and the allotment opens at 8"
    _then(notebook, said, "Save it as one note")
    assert [t for t in notebook.everything() if t not in NOTES.values()] == [said]


def test_one_new_fact_is_offered_as_a_note(notebook):
    text, events = notebook("Bea is allergic to walnuts")
    assert text.endswith("Save it as a note?") and _asks(events) == ["Save it as a note"], text


def test_an_entry_that_changes_an_older_note_offers_both(notebook):
    said = "Had a long day at work today and felt worn out. Priya's graduation dinner moved to 21 January."
    text, _events = notebook(said)
    assert f"(#/notes/{notebook.ids['dinner']})" in text, text
    notebook("yes", [{"question": said, "answer": text}])
    assert "21 January" in notebook.text_of("dinner") and said in notebook.everything()


def test_a_diary_line_and_a_day_gone_by_are_never_rewritten(notebook):
    text, _events = notebook("The pottery class was on 4 December")
    assert f"(#/notes/{notebook.ids['diary']})" not in text


def test_a_question_about_the_same_thing_still_reads_the_notes(notebook):
    text, _events = notebook("when is the dentist?")
    assert "8 January" in text and "Update it" not in text


@pytest.mark.parametrize("said", ["cycled to the lighthouse today and saw a heron, felt great", "had the best soup last night", "I met Priya yesterday"])
def test_a_short_entry_about_the_day_is_offered_as_a_note(notebook, said):
    text, events = notebook(said)
    assert text.endswith("note?") and _asks(events) == ["Save it as a note"], text


@pytest.mark.parametrize("asked", ["completed tasks today", "notes from yesterday", "what did I do today", "finished tasks yesterday", "had lunch with priya today?"])
def test_a_search_for_a_day_is_not_an_entry(asked):
    assert not told_facts.tells(asked)


@pytest.mark.parametrize("no", ["no thanks", "no", "nah", "no thank you"])
def test_a_no_with_nothing_offered_searches_nothing(notebook, no):
    before = [{"question": "yeah go on then", "answer": "Done. Created “went to the pottery class today…” in Uncategorised."}]
    text, events = notebook(no, before)
    assert not any(e.get("raw_results") for e in events) and "pottery" not in text, text
