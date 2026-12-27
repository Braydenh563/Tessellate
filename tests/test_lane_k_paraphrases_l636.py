"""L-chat-636, 642 and 643 as the owner would say them: at least eight wordings of each ask answer exactly what was
asked, model and none alike (CHAT_PLAN decision 75: with a model up the same reader's rows are the model's facts, so
they are in its prompt; with none they are the answer). Fixed clock."""

from __future__ import annotations

import datetime as dt
import json
import re

import pytest

from tests._clock import pin_clock
from tests.test_parity_1110 import prompt_of, stream


@pytest.fixture(params=["model", "none"])
def ask(request, session, monkeypatch):
    """A Chat turn as a function: with a model up, the answer text plus what the model was handed; with none, the answer."""
    pin_clock(monkeypatch, dt.datetime(2026, 12, 13, 10, 0))
    if request.param == "model":
        fake = request.getfixturevalue("fake_ollama")
        request.getfixturevalue("fake_embeddings")
        client = request.getfixturevalue("ai_client")
        return lambda q: stream(client, q, use_tools=True)["text"] + "\n" + prompt_of(fake)
    client = request.getfixturevalue("client")
    return lambda q: _with_cards(stream(client, q, use_tools=True))


def _with_cards(got: dict) -> str:
    """The answer as the person reads it: its text and the rows of a ranked count's cards ("Work (3)"), which
    since L-chat-717 carry the per-name counts the lead sentence no longer lists."""
    cards = [f"{r['label']} ({r['count']})" for e in got.get("panel", []) if e.get("panel") == "ranking" for r in e["rows"]]
    return got["text"] + ("\n" + "\n".join(cards) if cards else "")


def _boards(client) -> None:
    for name, kind, cards in (("Roadmap", "board", 2), ("Trip ideas", "map", 1), ("Empty plan", "board", 0)):
        board = client.post("/whiteboard/boards", json={"name": name, "type": kind}).json()
        for i in range(cards):
            entry = client.post("/entries", json={"content": f"card {name} {i}"}).json()
            client.post("/whiteboard/nodes", json={"board_id": board["id"], "entry_id": entry["id"], "x": 40.0 * i, "y": 90.0})


def _has(said: str, wanted: tuple[str, ...], unwanted: tuple[str, ...]) -> None:
    for w in wanted:
        assert w in said, (w, said)
    for u in unwanted:
        assert u not in said, (u, said)


ALL_BOARDS = ("Roadmap", "Trip ideas", "Empty plan", "2 items", "1 item", "0 items")


@pytest.mark.parametrize("question", [
    "my boards", "show me my boards", "list my boards", "what boards do I have", "which boards have I made",
    "boards I made in December", "show all my boards", "give me a list of my boards", "boards I have", "all my boards",
])
def test_every_board_is_listed_with_its_kind_and_items(ask, client, question):
    _boards(client)
    _has(ask(question), ALL_BOARDS + ("mind map", "whiteboard"), ("with over", "no boards", "notes"))


@pytest.mark.parametrize(("question", "said"), [
    ("how many boards do I have", "You have 2 boards and 1 mind map."), ("how many boards have I made", "You have 2 boards and 1 mind map."),
    ("number of boards", "You have 2 boards and 1 mind map."), ("how many boards are there", "You have 2 boards and 1 mind map."), ("count my boards", "You have 2 boards and 1 mind map."),
    ("how many mind maps do I have", "You have 1 mind map."), ("how many mind maps have I made", "You have 1 mind map."),
    ("how many whiteboards do I have", "You have 2 boards."), ("how many whiteboards have I made", "You have 2 boards."),
])
def test_a_count_of_boards_says_the_kind_asked(ask, client, question, said):
    # The sentence is the Statistics page's (owner, 2026-12-22: one number in both boxes): every kind the word holds.
    _boards(client)
    _has(ask(question), (said,), ())


@pytest.mark.parametrize("question", [
    "my boards as a table", "show my boards as a table", "boards in a table", "put my boards in a table",
    "a table of my boards", "list my boards in a table", "my boards in table form", "tabulate my boards",
])
def test_boards_as_a_table_have_the_kind_and_item_columns(ask, client, question):
    _boards(client)
    _has(ask(question), ("| Board | Kind | Items |", "| 2 |", "| mind map |", "Roadmap"), ())


@pytest.mark.parametrize("question", [
    "my mind maps", "what mind maps have I made", "show me my mind maps", "list my mind maps", "which mind maps do I have",
    "mind maps I made in December", "do I have any mind maps", "all my mind maps",
])
def test_mind_maps_leave_the_boards_out(ask, client, question):
    _boards(client)
    _has(ask(question), ("Trip ideas",), ("Roadmap", "Empty plan"))


@pytest.mark.parametrize(("question", "named"), [
    ("the biggest board", "Roadmap"), ("which board has the most items", "Roadmap"), ("which board has the most cards", "Roadmap"),
    ("my board with the most items", "Roadmap"), ("the board with the most things on it", "Roadmap"),
    ("what is my smallest board", "Empty plan"), ("the board with the fewest items", "Empty plan"),
    ("my newest board", "Roadmap"), ("my latest board", "Roadmap"), ("my oldest board", "Roadmap"),
])
def test_one_board_is_named_by_what_was_asked(ask, client, question, named):
    _boards(client)
    said = ask(question)
    asked = "cards" if "cards" in question else "items"  # counted in the unit asked for
    assert named in said and asked in said and "note" not in said.lower().replace("notes", "x").split("roadmap")[0], said


@pytest.mark.parametrize("question", [
    "boards with more than 1 item", "boards with over 1 item", "boards with more than one item", "boards with at least 1 item",
    "boards that have more than 1 item", "which boards have more than 1 item", "show boards with more than 1 item"
])
def test_an_item_filter_keeps_the_boards_over_it(ask, client, question):
    _boards(client)
    said = ask(question)
    assert "Roadmap" in said and "Empty plan" not in said and "1 items" not in said, said


@pytest.fixture
def runs(session):
    from tests._seed_runs_1213 import seed

    seed(session)


@pytest.mark.parametrize("question", [
    "runs over 10 km", "runs longer than 10 km", "runs further than 10 km", "runs farther than 10 km", "runs above 10 km",
    "runs more than 10 km", "which runs were over 10 km", "what runs did I do over 10 km", "list my runs over 10 km",
    "show me runs over 10 km", "my runs over 10 km",
])
def test_a_distance_filter_keeps_the_runs_over_it(ask, runs, question):
    said = ask(question)
    _has(said, ("21.1km",), ("[**10km**]", "[**8k**]", "with over", "nothing mentions"))


@pytest.mark.parametrize("question", [
    "how long was my last run", "how long was my latest run", "how long was my most recent run", "how long did my last run take",
    "how long was the last run I did", "how long was my last run in minutes", "how far was my last run",
    "what was my last run", "tell me about my last run",
])
def test_how_long_was_my_last_run_names_the_latest_run(ask, runs, question):
    _has(ask(question), ("6 December", "3.1 miles"), ("Knee", "nothing mentions"))


@pytest.mark.parametrize("question", [
    "tell me about my runs", "what can you tell me about my runs", "show me all my runs", "list all my runs", "what runs have I done",
    "my runs", "give me my runs", "what have my runs been like", "go through my runs",
])
def test_tell_me_about_my_runs_lists_every_run(ask, runs, question):
    _has(ask(question), ("6 September", "18 October", "6 December", "21.1km"), ("nothing mentions", "Knee"))


@pytest.fixture
def filed(session):
    from tessellate.core.database import Category, Entry

    cats = [Category(name=n) for n in ("Work", "Home", "Health", "Uni")]
    session.add_all(cats)
    session.commit()
    for i in range(12):
        session.add(Entry(content=f"Note number {i} about things", category_id=cats[i % 4].id, tags=json.dumps(["work"] if i % 2 else ["home", "gym"])))
    session.commit()


@pytest.mark.parametrize("question", [
    "how many notes in each category", "notes per category", "how many notes are in each category", "count my notes by category",
    "number of notes per category", "notes by category", "how many notes do I have in each category", "how many notes are there in each category",
    "how many notes are in every category",
])
def test_notes_per_category_are_counted_for_every_category(ask, filed, question):
    said = ask(question)
    for category in ("Work", "Home", "Health", "Uni"):
        assert re.search(rf"{category}\W+3\b", said), (category, said)  # "Work (3)" or "| Work | 3 |"
    #: Never the category-count answer ("You have 4 categories."); the sentence counts each one out and the ranking cards (L-chat-717) draw them.
    _has(said, (), ("no notes", "nothing mentions", "You have 4 categories"))
