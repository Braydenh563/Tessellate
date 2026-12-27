"""Source text: the page's one check here (`test_every_surface_draws_the_source_and_sends_it_back`) reads the scripts,
since what each surface sends back needs a browser and four boxes; the rest asserts behaviour.

One box answers a question about the notes or about the app, and says which it used (L-general-3110).

Chat and the Guide each refused the other's question ("what is on Friday", "which model are you using"). The set and
the reading of an answer are in `tests/_onebox.py`; these hold the counts it reached, and the rules round it."""

from __future__ import annotations

import json
import re

import pytest

from tessellate.ai import commands, general_ask, help_chat, question_source, setting_asks
from tessellate.api import onebox, onebox_guide
from tessellate.entry import manager
from tests import _onebox as box
from tests._app_js import app_js_text
from tests._clock import SUITE_NOW, pin_clock

OPEN = [row for row in box.QUESTIONS if row["half"] == "open"]


@pytest.fixture
def notebook(client, session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    box.seed(session)
    return client


@pytest.fixture
def modelled(ai_client, session, fake_ollama, monkeypatch):
    """The app with a model up, and every prompt it is sent."""
    pin_clock(monkeypatch, SUITE_NOW)
    box.seed(session)
    prompts: list[str] = []
    for name in ("chat", "chat_stream"):
        real = getattr(fake_ollama, name)

        def recorded(model, messages, *args, _real=real, **kwargs):
            prompts.append(json.dumps(messages))
            return _real(model, messages, *args, **kwargs)

        monkeypatch.setattr(fake_ollama, name, recorded)
    return ai_client, prompts


@pytest.mark.parametrize("kind", ["notes", "app", "both", "neither", "follow", "typo"])
@pytest.mark.parametrize("surface", [box.chat, box.guide], ids=["chat", "guide"])
def test_either_box_answers_the_open_half_and_says_what_it_used(notebook, surface, kind):
    for row in (r for r in OPEN if r["kind"] == kind):
        got = box.ask(notebook, row, surface)
        assert box.right(row, got["text"]), (row["id"], row["ask"], got["text"][:300])
        assert got["used"] == row["used"], (row["id"], row["ask"], got["used"])
        assert got["source"]["label"] == onebox.LABELS[got["used"]]


#: What people ask a notebook every day. The fixed set held none of these, and 25 of the 61 went to the app's help
#: with a model up ("what is due this week"), since the help has a topic on each word.
OF_THE_NOTEBOOK = [
    "what is due this week", "what is due today", "what's overdue", "any reminders today", "what is on today", "what is on friday",
    "what's happening tomorrow", "anything due", "what did I write this week", "what did I write yesterday", "latest notes", "recent notes",
    "what is pinned", "what tasks are open", "open tasks", "what is left to do", "which tasks are done", "how many notes are there",
    "how many reminders this week", "which notes are tagged work", "what categories are there", "what tags are there",
    "which documents mention rent", "notes about bread", "what is the plan for the launch", "what is the wifi password", "who is Sam",
    "when is the meeting", "where is the key", "what is the budget", "what changed this month", "what meetings are next week",
    "birthdays this month", "show pinned notes", "what is in the bin", "which notes link to bread", "list my boards",
    "what boards are there", "what is on the timeline for march", "give me a quiz", "what goals are open", "what questions are open",
    "what was decided", "summary of last week", "is anything due on monday", "how long is the bread proving", "how do I make bread",
    "how should I start the essay", "what is the recipe", "which files are there", "what habits are there", "what did we agree",
    "how much did the boiler cost", "what is the code for the gate", "what is the tag for work notes", "when did the backup run",
    "what recordings are there", "what is the weather", "week plan", "plan my week", "what should I do next", "what should I focus on",
    "what is important", "what is unfinished",
]
OF_THE_APP = [
    "what is a space", "what is the graph", "what is agent mode", "how do I pin a note", "how does search work", "what is a review",
    "where are reminders", "what is the composer", "can I export to pdf", "does it work offline", "is there a dark mode", "what is a skill",
    "what are the shortcuts", "how are notes filed", "what is the timeline for", "how do reminders work", "can I sync to my phone",
]


@pytest.mark.parametrize("seeded", [False, True], ids=["empty", "seeded"])
def test_what_the_notebook_holds_now_is_never_the_apps_to_answer(client, session, seeded):
    if seeded:
        box.seed(session)
    assert [q for q in OF_THE_NOTEBOOK if question_source.choose(session, q).used == "app"] == []
    assert [q for q in OF_THE_APP if question_source.choose(session, q).used != "app"] == []


@pytest.mark.parametrize("question", ["what about running?", "why are they linked?", "what does the second one say", "can you turn them on"])
def test_words_for_what_was_shown_last_stay_with_the_notes(client, session, question):
    assert question_source.choose(session, question, "notes", "what did I write about the gym?").used == "notes"
    assert question_source.choose(session, question).used == "notes"


def test_what_chats_own_readers_count_stays_theirs_and_the_guides_stays_the_apps(client, session):
    for question, chat, guide in (("what is new", "notes", "app"), ("can I see more statistics", "notes", "app"), ("what's related", "notes", "app"),
                                  ("what's new in the app", "app", "app"), ("what are statistics", "app", "app")):
        used = [question_source.choose(session, question, lean=lean).used for lean in ("notes", "app")]
        assert used == [chat, guide], question


def test_the_price_line_of_the_help_leaves_a_price_in_a_note_to_the_note(client, session):
    """The help's one line on what the app costs reads "cost", "price" and "done?": plain words, which the notes held."""
    manager.create_entry(session, "Subscriptions: Netflix 10.99, Spotify 11.99 a month")
    manager.create_entry(session, "Pricing page: done, one free tier and one paid")
    for question in ("which subscription costs most?", "is the pricing page done?"):
        assert question_source.choose(session, question).used == "notes", question
    for question in ("does it cost anything", "can I use this on my phone?", "where is the setting for text size?"):
        assert question_source.choose(session, question).used == "app", question


def test_no_model_is_asked_to_make_up_the_weather(modelled):
    """A 1.5B model answered "partly cloudy, around 18 degrees" with no note and no web to read it from."""
    client, prompts = modelled
    said = box.chat(client, "what is the weather tomorrow?")
    assert said["text"].startswith("The weather is not something this app knows") and said["used"] == "neither"
    assert "#/settings/websearch" in said["text"] and not prompts


def test_a_model_running_right_now_is_read_from_the_settings():
    """The state of the model here, and not the help's line on which answers one writes."""
    asked = "is a model running right now?"
    assert setting_asks.names_one(asked)
    assert "A model is connected: Qwen" in setting_asks.events(asked, None, True, name="Qwen")[0]["delta"]


@pytest.mark.parametrize("typed", ["how much is the kichen budgt", "wen is mums brithday"])
def test_the_guides_turn_puts_a_slip_right_before_it_looks(modelled, typed):
    """Chat did, and the Guide's turn of Chat went round it."""
    client, prompts = modelled
    assert box.guide(client, typed)["used"] == "notes"
    assert re.search("kitchen budget|birthday", prompts[-1])


def test_a_pasted_list_keeps_its_lines(client, session):
    """The choice reads the words on one line; the turn reads them as typed."""
    said = box.chat(client, "make this a flowchart:\n1. Unplug the router\n2. Wait thirty seconds\n3. Plug it in")["text"]
    assert "flowchart TD" in said and "Wait thirty seconds" in said, said


def test_an_answer_from_the_settings_names_no_note_as_its_source(notebook):
    """The notebook holds a model railway, which the search behind the turn finds."""
    got = box.chat(notebook, "which model are you using?")
    assert got["used"] == "app"
    assert [e["raw_results"] for e in got["events"] if e["type"] == "meta"] == [[]]


def test_restore_one_after_a_backup_is_the_backup(notebook):
    first = box.guide(notebook, "how do I back up my notes?")
    assert "backup" in box.guide(notebook, "and how do I restore one?", first["history"])["text"].lower()


@pytest.mark.parametrize("question", ["hi", "thanks", "remind me to call mum tomorrow at 9", "12 * 7"])
def test_a_greeting_an_act_and_a_sum_name_no_source(notebook, question):
    assert box.chat(notebook, question)["used"] is None


def test_a_question_that_fits_either_offers_the_other(notebook):
    got = box.chat(notebook, "and how do I restore one?", [{"question": "how do I back up my notes?", "answer": "Export.", "used": "app"}])
    offers = [one for e in got["events"] if e.get("offer") for one in (e["offer"], *(e["offer"].get("also") or []))]
    asks = [ask for one in offers for ask in one.get("asks") or []]
    assert got["used"] == "app" and any(ask.endswith(f", {question_source.IN_NOTES}?") for ask in asks), asks


@pytest.mark.parametrize("surface", [box.chat, box.guide], ids=["chat", "guide"])
def test_the_source_can_be_named_outright(notebook, surface):
    assert surface(notebook, "what is the model, in my notes?")["used"] == "notes"
    assert surface(notebook, "how do backups work, in the app?")["used"] == "app"


def test_with_a_model_up_the_settings_answer_what_the_settings_hold(modelled):
    """The model was asked which model it is, and guessed; the app knows. Its words are not checked against notes."""
    client, prompts = modelled
    got = box.chat(client, "which model are you using?")
    meta = next(e for e in got["events"] if e["type"] == "meta")
    assert not prompts and "Settings, Models" in got["text"] and "Heads up" not in got["text"]
    assert meta["composed"] and meta["answered_by"] is None and meta["raw_results"] == []


@pytest.mark.parametrize("asked", ["which model are you using?", "do you send my notes anywhere?"])
def test_the_guide_answers_the_model_and_privacy_here_from_the_settings_too(modelled, asked):
    """The help has a topic on each, which says how it works in general and not what is set on this computer."""
    client, prompts = modelled
    said, chat = box.guide(client, asked), box.chat(client, asked)
    #: "do you send my notes anywhere" has no help topic in those words, and was labelled "From your notes".
    assert said["used"] == chat["used"] == "app", (said["used"], chat["used"])
    assert said["text"] == chat["text"] and not any("kitchen" in p.lower() for p in prompts), said["text"]


def test_a_question_in_the_guide_that_fits_either_offers_the_other(notebook):
    before = [{"role": "user", "content": "how do I back up my notes?"}, {"role": "assistant", "content": "Export.", "used": "app"}]
    done = box.guide(notebook, "and how do I restore one?", before)["events"][-1]
    assert done["asks_to"] == "guide" and done["asks"][0].endswith(f", {question_source.IN_NOTES}?"), done


def test_the_guide_names_the_model_that_wrote_its_answer(modelled):
    client, _ = modelled
    for question in ("when is the dentist?", "how do I back up my notes?"):
        done = box.guide(client, question)["events"][-1]
        assert not done.get("composed") and done["answered_by"]


@pytest.mark.parametrize("surface", [box.chat, box.guide], ids=["chat", "guide"])
def test_an_answer_about_the_app_carries_no_word_of_a_note(modelled, session, surface):
    """No note is searched or sent, and an answer from the notes just before it is left out of the prompt."""
    client, prompts = modelled
    manager.create_entry(session, "# Theme\n\nChange the theme of the Quillfeather party to masks.", category_name="Notes")
    session.commit()
    before = surface(client, "when is the dentist?")
    #: What the notes answered, as the page echoes it back.
    before["history"][-1]["answer" if surface is box.chat else "content"] = "The dentist is Dr Okafor on Friday 7 August."
    before["history"][-1]["used"] = "notes"
    prompts.clear()
    got = surface(client, "how do I change the theme?", before["history"])
    assert got["used"] == "app"
    assert prompts, "the model was not asked"
    sent = " ".join(prompts)
    assert "Quillfeather" not in sent and "Okafor" not in sent
    assert not any(e.get("raw_results") for e in got["events"])


def test_a_private_note_is_never_matched_or_sent(modelled, session):
    client, prompts = modelled
    note = manager.create_entry(session, "# Zanzibar\n\nThe Zanzibar vault code is 4417.", category_name="Notes")
    note.is_private = True
    session.commit()
    for surface in (box.chat, box.guide):
        for question in ("how do I back up my notes?", "how do I lock the app?"):
            got = surface(client, question)
            assert "4417" not in json.dumps(got["events"]) and got["used"] == "app"
    assert "4417" not in " ".join(prompts)


def test_the_guide_keeps_an_answer_from_the_notes_out_of_its_own_history():
    rows = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "from a note", "used": "notes"},
            {"role": "user", "content": "b"}, {"role": "assistant", "content": "help", "used": "app"}]
    assert [r["content"] for r in onebox_guide.app_turns(rows)] == ["b", "help"]


def test_a_long_answer_from_the_notes_does_not_refuse_the_next_question():
    """The Guide's page sends no more of an answer than the route takes."""
    assert f"content: content.slice(0, {help_chat.MAX_HISTORY_TURN_CHARS})" in app_js_text()


def test_the_ask_box_keeps_an_answer_about_the_app(modelled):
    client, _ = modelled
    box.chat(client, "how do I change the theme?", notes_only=True)
    assert "how do I change the theme?" in json.dumps(client.get("/ask-history").json())


def test_every_surface_draws_the_source_and_sends_it_back():
    js = app_js_text()
    assert js.count("onSource:") == 3  # Chat, Ask and the popup agent
    assert "used: result.source?.used" in js  # the Guide
    assert "sourceUsed = (message) => message.by?.source?.used" in js  # a reopened chat


#: The classes behind the misses the held-back half showed on its one blind run (2026-12-26: 31 of 36).
@pytest.mark.parametrize("ask", [box.chat, box.guide], ids=["chat", "guide"])
def test_what_the_held_back_half_showed(client, session, ask):
    box.seed(session)
    for question in ("how do I change a tyre?", "will it rain on Saturday?", "who won the world cup in 2006?"):
        got = ask(client, question)
        assert got["used"] == "neither", (question, got)
    first = ask(client, "how do I turn on dark mode?")
    then = ask(client, "where is that?", first["history"])
    assert then["used"] == "app" and "Appearance" in then["text"], then


def test_a_reopened_chat_still_says_what_a_reply_drew_on(client):
    """The page sent it with the turn and the save dropped it, so a reload lost the words and what a follow-on keeps to."""
    def saved(source) -> dict:
        body = {"question": "how do I back up", "answer": "Settings, Backup.", "by": {"composed": True, "model": "", "source": source}}
        made = client.post("/conversations", json=body).json()
        return client.get(f"/conversations/{made['id']}").json()["messages"][1]["by"]

    assert saved({"used": "app", "label": "Anything"})["source"] == {"used": "app", "label": onebox.LABELS["app"]}
    for wrong in ({"used": "elsewhere"}, "app", {"used": ["app"]}, None):
        assert "source" not in saved(wrong), wrong


def test_an_answer_that_says_no_note_is_behind_it_has_no_second_line_saying_so(modelled):
    """ "This is general knowledge from the model, not from your notes." and a chip "Not from your notes or the app"
    stood under one answer; the line stays, since a copied or saved answer carries it."""
    client, _ = modelled
    for asked in ("explain recursion", "teach me the quadratic equation", "write a poem about the sea"):
        got = box.chat(client, asked)
        assert got["text"].rstrip().endswith(general_ask.NONE_USED), got["text"]
        assert got["source"] == {"type": "source", "used": "neither", "label": ""}, (asked, got["source"])
    body = {"question": "explain recursion", "answer": "It calls itself.", "by": {"composed": False, "model": "m", "source": got["source"]}}
    made = client.post("/conversations", json=body).json()
    kept = client.get(f"/conversations/{made['id']}").json()["messages"][1]
    assert kept["by"]["source"] == {"used": "neither", "label": ""}


#: Asked of anyone: 25 of these went to the notes or the app's help from Chat, and 22 from the Guide.
OF_THE_WORLD = [
    "teach me the quadratic equation", "explain the quadratic formula", "what is the capital of France", "explain how a graph database works",
    "what is a binary search tree", "how does a search engine rank pages", "write a python function that reverses a list", "what is photosynthesis",
    "explain the theme of Macbeth", "who wrote Hamlet?", "what are the themes in Romeo and Juliet", "how do vaccines work", "what is a linked list",
    "explain recursion", "how do I sort a list in python", "what is the difference between a virus and a bacterium",
    "how do I solve x^2 + 5x + 6 = 0", "teach me how to play chess", "explain supply and demand", "how does a bill become law",
    "what is a balance sheet", "what is the timeline of the first world war", "how do I write a cover letter",
    "help me with my homework: factorise x^2 + 7x + 12", "what is an import tax", "explain the water cycle", "what is a whiteboard made of",
    "how do I calculate the area of a circle", "how do I export goods to Canada", "explain git branches", "how do I boil an egg",
    "what causes the seasons", "translate good morning into french", "write a poem about the sea", "what is machine learning",
    "what is a vector in maths", "how do I convert fractions to decimals",
]
#: The same words of asking, of the app: they stay its own.
OF_THE_APPS_PARTS = [
    "teach me how to use tags", "explain the graph view", "explain agent mode", "how do I use the equation editor", "how do I write an equation in a note",
    "how do I draw a mind map", "how do I export a note", "how does the calculator work", "what is the difference between chat and ask",
    "how do I change the theme", "how do I lock a note", "how do I import my notes", "how do I search by tag", "how do I turn on web search",
    "how do I link two notes", "how do I add a formula", "how do I translate a note", "what is a private note", "how do I back up my notes",
]


@pytest.mark.parametrize("lean", ["notes", "app"], ids=["chat", "guide"])
def test_what_anyone_could_teach_is_neither_the_notes_nor_the_apps(client, session, lean):
    box.seed(session)
    used = {q: question_source.choose(session, q, lean=lean).used for q in (*OF_THE_WORLD, *OF_THE_APPS_PARTS)}
    assert {q: u for q, u in used.items() if u != ("neither" if q in OF_THE_WORLD else "app")} == {}


def test_a_note_on_the_thing_is_still_looked_in_first(client, session):
    manager.create_entry(session, "# Recursion\n\nMy lecture notes. A call stack grows until the base case.", category_name="Notes")
    session.commit()
    assert question_source.choose(session, "explain recursion").used == "notes"


def test_the_guides_turn_says_how_it_read_a_slip_and_offers_the_words_as_typed(notebook):
    """Chat opens an answer with the word it read for a slip and offers the line as typed; its turn for the Guide did too."""
    typed = "how much is the kichen budgt"
    got = box.guide(notebook, typed)
    assert got["used"] == "notes"
    assert "how much is the kitchen budget" in got["text"].split("\n")[0].lower(), got["text"]
    assert "As typed: " + typed in got["events"][-1]["asks"], got["events"][-1]


def test_a_line_asked_again_as_typed_keeps_its_spelling_in_the_guide(modelled):
    client, prompts = modelled
    box.guide(client, "As typed: how much is the kichen budgt")
    assert "kichen budgt" in prompts[-1]


@pytest.mark.parametrize(
    ("asked", "says"),
    [
        #: Each of these was "Not sure what you mean", "I am not sure how to do that one", or a shopping list.
        ("teach me the quadratic equation", "general knowledge"),
        ("teach me about photosynthesis", "general knowledge"),
        ("what is a linked list", "general knowledge"),
        ("solve 2x + 3 = 11", "write or work out"),
        ("how do I boil an egg", "How to boil an egg is general knowledge"),
        ("give me ideas for a birthday party", "write or work out"),
        ("help me with my homework: factorise x^2 + 7x + 12", "write or work out"),
        ("can you help me with my homework", "write or work out"),
        ("best way to learn guitar", "general knowledge"),
        ("how many calories in a banana", "general knowledge"),
    ],
)
def test_with_no_model_a_general_question_is_told_what_would_answer_it(notebook, asked, says):
    for extra in ({}, {"notes_only": True}):
        got = box.chat(notebook, asked, **extra)
        assert says in got["text"] and "[Connect a model](#/settings/models)" in got["text"], (asked, got["text"][:200])
        assert got["used"] == "neither"


def test_a_question_back_names_no_source(notebook):
    got = box.chat(notebook, "yeet")
    assert "yeet" in got["text"] and not got["used"], got


@pytest.mark.parametrize("asked", ["write code to reverse a list", "write a function to sort a list", "add a macro to number a list"])
def test_what_code_is_for_is_not_the_name_of_a_list(client, session, asked):
    """ "Write code to reverse a list" offered a note called "Reverse a list" with "Code" on it."""
    assert commands.parse(asked, SUITE_NOW) is None
    assert commands.parse("write milk on my shopping list", SUITE_NOW).args["intent"] == "append"


def test_reversing_a_list_is_no_reversed_decision(notebook):
    for asked in ("write code to reverse a list", "how do I reverse a list in python"):
        assert "decision" not in box.chat(notebook, asked)["text"]
    assert "reversed decision" in box.chat(notebook, "which decisions did I reverse")["text"]


def test_a_cv_is_not_a_csv(notebook):
    assert "csv" not in box.chat(notebook, "improve my cv")["text"]
