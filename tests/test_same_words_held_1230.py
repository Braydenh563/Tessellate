"""Source text: which of two overlapping calendar reads paints last is a race inside one lazy file, read here as its order.

What a review of the one search found (L-general-10653): long and spaced-out words, words that only leave things out,
a set made from a note now private, and an answer that comes late."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests._app_js import app_js_text
from tests._clock import SUITE_NOW, cpu_now
from tests.test_same_words_same_things_10653 import library, notebook  # noqa: F401

from tessellate.api import bounds
from tessellate.core import deps
from tessellate.core.database import AuditLog, Document, Entry
from tessellate.search import query

ROOT = Path(__file__).resolve().parent.parent
PAGES = ("/search", "/library", "/timeline", "/documents")


def _things(body) -> list:
    if isinstance(body, list):
        return body
    return next((body[key] for key in ("hits", "items", "rows", "documents") if key in body), [])


@pytest.mark.parametrize("words", ["boiler " * 1100, " ".join(f"boiler{n}" for n in range(1100))], ids=["one", "many"])
def test_a_pasted_passage_is_answered_on_every_page(notebook, words):  # noqa: F811
    for page in PAGES:
        assert notebook.get(page, params={"q": words}).status_code == 200, page


def test_a_word_said_twice_is_one_word(notebook):  # noqa: F811
    assert library(notebook, "boiler " * 1100)[0] == library(notebook, "boiler")[0]


def test_the_record_of_what_was_done_holds_a_long_searchs_words(notebook):  # noqa: F811
    with deps.get_db().session() as s:
        s.add(AuditLog(action="created", entity_type="goal", entity_id=1, detail=" ".join(f"plum{n}" for n in range(60))))
        s.commit()
    items = notebook.get("/library", params={"q": " ".join(f"plum{n}" for n in range(60))}).json()["items"]
    assert [i["kind"] for i in items] == ["activity"]


@pytest.mark.parametrize("gap", [" ", "\t", "\n", " \n"])
@pytest.mark.parametrize("words", ["notes{}about", "in{}the", "the last{}x"])
def test_a_long_gap_between_words_costs_nothing_to_read(words, gap):
    """A stretch such as "in the last week" was looked for from every space of the gap: 9,000 took 15 seconds."""
    began = cpu_now()
    query.typed(words.format(gap * 9000))
    assert cpu_now() - began < 1


def test_a_gap_changes_nothing_that_is_read():
    asked, plain = query.typed("boiler     last     week"), query.typed("boiler last week")
    assert (asked.subject, asked.since, asked.until) == (plain.subject, plain.since, plain.until)
    assert query.undated("boiler     last     week", asked) == query.undated("boiler last week", plain) == "boiler"


def test_the_bound_on_a_boxs_words_is_held():
    """FastAPI drops a type's own validator beside `= Query(...)`: the bound was on eight routes and held on none."""
    app = FastAPI()

    @app.get("/box")
    def box(q: bounds.SearchWords = "") -> int:
        return len(q)

    @app.get("/maybe")
    def maybe(q: bounds.SearchWords | None = None) -> int:
        return len(q or "")

    page = TestClient(app)
    assert [page.get(path, params={"q": "x" * 900}).json() for path in ("/box", "/maybe")] == [bounds.SEARCH_WORDS_MAX] * 2
    assert page.get("/box").json() == 0
    written = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "src/tessellate/api").glob("*.py"))
    assert not re.findall(r"SearchWords(?: \| None)? = Query", written)


@pytest.mark.parametrize("words", ["-boiler", "-boiler -lisbon", "-tag:work"])
def test_words_that_only_leave_things_out_find_the_same_nothing_and_say_why(notebook, words):  # noqa: F811
    for page in PAGES:
        body = notebook.get(page, params={"q": words}).json()
        assert _things(body) == [], page
        if page != "/documents":
            assert any("Add a word" in said for said in body["notices"]), page


def test_a_filter_nobody_can_answer_is_said_on_every_page(notebook):  # noqa: F811
    said = [notebook.get(page, params={"q": "boiler has:banana"}).json()["notices"] for page in PAGES[:3]]
    assert said[0] and said[0] == said[1] == said[2]


def _set_from_a_private_note(when: str) -> None:
    with deps.get_db().session() as s:
        note = Entry(content="The zircon answer", is_private=True)
        s.add(note)
        s.flush()
        made = Document(title="Cards", content="Q: zircon?\nA: zircon", properties=json.dumps({"study": {"kind": "deck", "notes": [note.id]}}))
        setattr(made, when, SUITE_NOW)
        s.add(made)
        s.commit()


@pytest.mark.parametrize("when", ["archived_at", "deleted_at"])
def test_a_set_made_from_a_note_now_private_cannot_be_probed_out_of_the_way_or_in_the_bin(client, when):
    _set_from_a_private_note(when)
    assert not [i for i in client.get("/library", params={"q": "zircon"}).json()["items"] if i["kind"] in ("shelved", "archived")]
    listed = client.get("/library").json()["items"]
    assert "zircon" not in json.dumps(listed)


def test_a_late_answer_does_not_write_over_the_newer_ones_line():
    js = app_js_text()
    fetch = js[js.index("async function timelineCalFetch(") : js.index("function timelineCalTail(")]
    paint = js[js.index("async function paintTimelineCalendar(") : js.index("function timelineCalDraw(")]
    assert "timelineCal.beside" not in fetch
    assert paint.index("render !== timelineCal.renders") < paint.index("timelineCal.beside = read.beside")


@pytest.mark.parametrize(("backend", "asked"), [("ollama:nomic-embed-text", 0), ("fake:meaning", 1)])
def test_no_page_waits_on_ollama_for_its_search(notebook, monkeypatch, backend, asked):  # noqa: F811
    """Each settled key press asks for the query's vector: 4 ms from the built-in model, an HTTP call from Ollama."""
    made = []
    embeddings = deps.get_embeddings()
    monkeypatch.setattr(embeddings, "is_ready", lambda: True, raising=False)
    monkeypatch.setattr(embeddings, "backend_id", lambda: backend, raising=False)
    monkeypatch.setattr(embeddings, "embed_text", lambda text: made.append(text), raising=False)
    for page in PAGES[1:]:
        assert _things(notebook.get(page, params={"q": "boiler"}).json()), page
    assert bool(made) == bool(asked)
