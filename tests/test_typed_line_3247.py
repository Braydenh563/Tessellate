"""A mistyped line is read once, before any reader, and says so (L-chat-3247, `api/typed_line.py`)."""

from __future__ import annotations

import contextvars

import pytest

from tessellate.api import typed_line
from tessellate.api.chat_request import ChatRequest
from tests import _anything_eval as ev
from tests import _typo_lines as lines


@pytest.fixture(scope="module")
def book(tmp_path_factory):  # noqa: ANN001, ANN201
    client, session, close = lines.notebook(tmp_path_factory.mktemp("typed"))
    yield client, session
    close()


def _asks(events: list[dict]) -> list[str]:
    offers = [e["offer"] for e in events if e.get("type") == "offer"]
    return [a for o in offers for x in (o, *(o.get("also") or [])) if x.get("kind") == "ask" for a in x["asks"]]


def _text(events: list[dict]) -> str:
    return "".join(e.get("delta", "") for e in events if e.get("type") == "answer")


@pytest.mark.parametrize(("typed", "line"), [
    ("what causes the double tides in the Solent", "what causes the double tides in the Solent"),
    ("what is the capital of Frnace", "what is the capital of France"),
    ("What Is The Captial Of Spain", "What Is The capital Of Spain"),
])
def test_a_word_typed_as_a_name_is_only_read_as_a_name(book, typed: str, line: str) -> None:  # noqa: ANN001
    assert typed_line.read(typed, book[1]).line == line


#: One of each shape, and the readers that looked at the words as typed: the router of general knowledge, the
#: converter, the counts, the Guide.
@pytest.mark.parametrize(("typed", "clean"), [
    ("what is thewifi passsword", "what is the wifi password"),
    ("whhen is thestats exam", "when is the stats exam"),
    ("do I have any reminders for thee edntist", "do I have any reminders for the dentist"),
    ("hw many documents doI have", "how many documents do I have"),
    ("gvie me an overview of my jaan notes", "give me an overview of my japan notes"),
    ("whichflat is cheape", "which flat is cheaper"),
    ("add brread to my shopping lits", "add bread to my shopping list"),
    ("covert 5 milesto km", "convert 5 miles to km"),
    ("how do I chsnge thetheme", "how do I change the theme"),
])
def test_the_answer_is_the_clean_lines(book, typed: str, clean: str) -> None:  # noqa: ANN001
    client, _ = book
    assert lines.same(lines.ask(client, clean), lines.ask(client, typed))


def test_a_follow_on_reads_the_line_before_it_too(book) -> None:  # noqa: ANN001
    client, _ = book
    clean = lines.ask(client, "where is the router", "what is the wifi password")
    assert lines.same(clean, lines.ask(client, "were is therouter", "what is thewifi passsword"))


def test_it_says_how_it_was_read_once_with_one_press_to_ask_as_typed(book) -> None:  # noqa: ANN001
    client, _ = book
    typed = "who ownsthe Andrroid build"
    events = ev.stream(client, typed)
    assert _text(events).count("who owns the Android build") == 1
    assert _text(events).split("\n\n")[0].endswith("“who owns the Android build”.")
    assert _asks(events)[0] == f"As typed: {typed}"
    clean = ev.stream(client, "who owns the Android build")
    assert "“who owns" not in _text(clean) and not any(a.startswith("As typed") for a in _asks(clean))


def test_the_answer_in_one_piece_is_read_and_said_too(book) -> None:  # noqa: ANN001
    """`POST /chat`, the ask with no stream."""
    client, _ = book
    typed = "who ownsthe Andrroid build"
    said, clean = (client.post("/chat", json={"question": q}).json() for q in (typed, "who owns the Android build"))
    assert said["ai_response"].split("\n\n")[0].endswith("“who owns the Android build”.")
    assert said["ai_response"].endswith(clean["ai_response"].split("\n\n")[-1])
    assert said["asks"][0] == f"As typed: {typed}" and clean["asks"] == []


#: A slip in a word of the asking only: nothing that is looked up changed, so nothing is said.
@pytest.mark.parametrize(("typed", "line"), [("helo", "hello"), ("wht is the wifi password", "what is the wifi password")])
def test_a_slip_in_a_small_word_is_read_and_not_mentioned(book, typed: str, line: str) -> None:  # noqa: ANN001
    client, session = book
    assert typed_line.read(typed, session).line == line
    events = ev.stream(client, typed)
    assert "“" + line not in _text(events) and not any(a.startswith("As typed") for a in _asks(events))


def test_as_typed_is_asked_with_the_words_as_typed(book) -> None:  # noqa: ANN001
    client, session = book
    body = ChatRequest(question="As typed: who ownsthe Andrroid build")
    assert contextvars.copy_context().run(typed_line.begin, body, session) is None  # a request has a context of its own
    assert body.question == "who ownsthe Andrroid build"
    #: No later reader, and not the search, takes a word for another either: nothing is saved about a "wfii".
    asked = "what is the wfii pasword"
    assert "plumtree42" in _text(ev.stream(client, asked))
    for said in (_text(ev.stream(client, f"As typed: {asked}")), client.post("/chat", json={"question": f"As typed: {asked}"}).json()["ai_response"]):
        assert "plumtree42" not in said
    assert "plumtree42" in _text(ev.stream(client, asked)), "the turn after is read again"


def test_an_act_shows_the_name_it_guessed_and_changes_nothing(book) -> None:  # noqa: ANN001
    client, _ = book
    before = client.get("/entries")
    events = ev.stream(client, "add bresd to my shopping list")
    assert "Bread" in str([e for e in events if e.get("type") == "act"])
    assert "As typed: add bresd to my shopping list" in _asks(events)
    after = client.get("/entries")
    assert after.json() == before.json()


#: A title's word, a note's word, words in quotes and links, a paste, a command, slang: none is a slip.
@pytest.mark.parametrize("line", [
    "what did I say about plumtree42", "open the “boler” note", 'find "recieve" in my notes', "what links to [[Wfi]]", "/fnd the wfii note",
    "```\nteh cod\n```", "what is on tmrw", "add oat milk to my packing list", "what did Fushimi say", "summarise my Kyoto ideas",
])
def test_words_that_are_meant_stay(book, line: str) -> None:  # noqa: ANN001
    _, session = book
    assert typed_line.read(line, session).line == line


def test_a_question_asked_before_is_not_the_notebooks_word(tmp_path) -> None:  # noqa: ANN001
    """Chat saves each question as the chat's title: its slips were the notebook's own words from then on, so the
    same question was never read again, and in the app (which saves it as it is asked) not the first time either."""
    client, _, close = lines.notebook(tmp_path)
    try:
        typed = "what is the wfii pasword"
        client.post("/conversations", json={"question": typed, "answer": "Nothing."}).raise_for_status()
        events = ev.stream(client, typed)
        assert "plumtree42" in _text(events) and _asks(events)[0] == f"As typed: {typed}"
        assert _text(events).split("\n\n")[0].endswith("“what is the wifi password”.")
    finally:
        close()


@pytest.mark.parametrize(("typed", "word"), [
    ("Add the tag blindtest to my bread note", "blindtest"),
    ("tag my bread note as blindtest", "blindtest"),
    ("create a category called Blindtest", "Blindtest"),
])
def test_a_name_being_given_is_kept_letter_by_letter(book, typed: str, word: str) -> None:  # noqa: ANN001
    """"blindtest" was proposed, and tagged, as "blindest" (blind test 1222)."""
    _, session = book
    assert word in contextvars.copy_context().run(typed_line.read, typed, session).line


def test_a_tag_only_looked_up_is_still_put_right(book) -> None:  # noqa: ANN001
    assert not list(typed_line._NAMED.finditer("show my notes with the tag recipies"))  # noqa: SLF001
