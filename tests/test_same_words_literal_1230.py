"""Letters that hold no word the index keeps ("c++", "5", "the") are looked for as typed, on every page (L-general-10653).

The Library and the Timeline showed the whole notebook for them, and Find showed only spaces."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text
from tests._clock import SUITE_NOW as NOW
from tests.test_same_words_held_1230 import PAGES, _things
from tests.test_same_words_same_things_10653 import find, library, notebook, timeline  # noqa: F401

from tessellate.core import deps
from tessellate.core.database import Document, Entry, Reminder, Space
from tessellate.search import query


@pytest.fixture
def signs(client):
    with deps.get_db().session() as s:
        s.add(Space(id="attic", name="Attic", hidden_from_all=True))
        s.add_all([
            Entry(content="Learn C++ templates", created_at=NOW),
            Entry(content="C++ on a budget", created_at=NOW),
            Entry(content="Plum jam: 15 jars, $4 each, 20% off", created_at=NOW),
            Entry(content="Zinc", created_at=NOW),
            Entry(content="Attic c++ secret $ % 5", workspace_id="attic", created_at=NOW),
            Entry(content="Private c++ secret $ % 5", is_private=True, created_at=NOW),
            Entry(content="Binned c++ note", is_deleted=True, deleted_at=NOW, created_at=NOW),
            Document(title="Compiler flags", content="How c++ is built", created_at=NOW),
            Document(title="main.cs", content="// c# entry\n", file_type="cs", created_at=NOW),
            Reminder(text="Renew the c++ licence", due_at=NOW),
            Entry(content="Zinc oxide", tags=json.dumps(["c++ things"]), created_at=NOW),
        ])
        s.commit()
    client.headers["X-Workspace-Id"] = "all"
    return client


def _titles(client, page, q):
    return sorted((i.get("title") or i.get("preview") or i.get("text") or "") for i in _things(client.get(page, params={"q": q, "limit": 50, "days": 0}).json()))


@pytest.mark.parametrize(("words", "count"), [
    ("c++", 5), ("C++", 5), ("c#", 1), ("$", 1), ("%", 1), ("5", 1), ("the", 1), ("c++ -budget", 4), ("% -plum", 0), ('"c++"', 5), ("c++ OR c#", 6),
    ("x = 1", 0), ("will it", 0), ("%_", 0),
])
def test_what_was_typed_is_what_is_found(signs, words, count):
    got = find(signs, words)
    listed = [h for h in got["hits"] if h["kind"] in ("note", "document", "code", "reminder")]
    assert len(listed) == len({(h["kind"], h["id"]) for h in listed}) == count, [h["title"] for h in listed]
    assert got["total"] == len(got["hits"])
    line = timeline(signs, words)
    kinds = {"note", "document", "reminder"}
    assert len({k for k in line[0] if k[0] in kinds}) == count, line[0]
    held = {(("document" if h["kind"] == "code" else h["kind"]), h["id"]) for h in listed}
    assert {k for k in library(signs, words)[0] if k[0] in ("note", "document")} == {k for k in held if k[0] != "reminder"}
    documents = {i["id"] for i in _things(signs.get("/documents", params={"q": words}).json())}
    assert documents == {i for kind, i in held if kind == "document"}


def test_a_space_kept_out_of_everything_and_a_private_note_stay_out(signs):
    for words in ("c++", "$", "%", "5", "r", "the"):
        for page in PAGES:
            assert "secret" not in json.dumps(signs.get(page, params={"q": words, "days": 0}).json()), (page, words)


def test_a_space_is_found_by_the_signs_in_its_name_not_by_a_letter_of_them(signs):
    spaces = lambda q: {h["title"] for h in find(signs, q)["hits"] if h["kind"] == "space"}  # noqa: E731
    with deps.get_db().session() as s:
        s.add_all([Space(id="cooking", name="Cooking"), Space(id="cpp", name="C++ course")])
        s.commit()
    assert spaces("c++") == {"C++ course"}


def test_a_letter_in_most_of_a_notebook_is_counted_whole(client):
    with deps.get_db().session() as s:
        s.add_all([Entry(content=f"Row {n} ore", created_at=NOW) for n in range(320)])
        s.commit()
    got = find(client, "r")
    assert got["found"]["note"] == library(client, "r")[1]["everywhere"] == 320


def test_the_line_shown_is_the_one_that_says_it(signs):
    with deps.get_db().session() as s:
        s.add(Entry(content="Languages\n" + "Vitamin c and more. " * 40 + "Then c++ at the end.", created_at=NOW))
        s.commit()
    hit = next(h for h in find(signs, "c++")["hits"] if h["title"] == "Languages")
    assert "c++" in hit["snippet"]
    card = next(i for i in library(signs, "c++")[1]["items"] if i["title"] == "Languages")
    assert "c++" in json.dumps(card)


def test_a_tag_is_found_by_its_signs(signs):
    assert [i["title"] for i in library(signs, "c++")[1]["items"] if i["kind"] == "tag"] == ["c++ things"]
    assert not [i for i in library(signs, "c#")[1]["items"] if i["kind"] == "tag"]


@pytest.mark.parametrize("page", ["/library", "/timeline", "/documents"])
def test_only_an_empty_box_lists_everything(signs, page):
    everything = _titles(signs, page, "")
    assert _titles(signs, page, "   ") == everything
    assert len(_titles(signs, page, "zz")) == len(_titles(signs, page, "#!")) == 0 < len(everything)


@pytest.mark.parametrize(("words", "letters"), [
    ("c++", "c++"), ("% -budget", "%"), ("how do i", "how do i"), ("tag:work the", ""), ("tag:work c++", "c++"),
    ("what did I save last week", ""), ("boiler c++", ""), ("-boiler", ""), ("", ""), ('"the"', ""),
])
def test_the_letters_are_what_is_left_when_no_word_is(words, letters):
    asked = query.typed(words, NOW)
    assert asked.letters == letters
    assert asked.only_leaves_out == (words == "-boiler")


def test_words_that_only_leave_things_out_are_not_a_title_said_wrongly(notebook):  # noqa: F811
    got = find(notebook, "-boiler")
    assert got["nearest"] is None and got["notices"]


@pytest.mark.parametrize("words", ["recordings about the boiler", "reminders about the lisbon", "documents about boiler", "lisbon september", "meetings about the boiler"])
def test_how_the_words_were_read_is_said_on_every_page(notebook, words):  # noqa: F811
    said = find(notebook, words)["notices"]
    assert said
    assert library(notebook, words)[1]["notices"] == timeline(notebook, words)[1]["notices"] == said


def test_a_meeting_is_a_note_tagged_so_not_any_note(client):
    with deps.get_db().session() as s:
        s.add(Entry(content="Plum jam"))
        s.commit()
    assert find(client, "meetings about plum")["notices"] == ["No meetings say that, so this is everything."]
    with deps.get_db().session() as s:
        s.add(Entry(content="Plum sync", tags=json.dumps(["meeting"])))
        s.commit()
    got = find(client, "meetings about plum")
    assert got["notices"] == ["Only meetings."] and [h["title"] for h in got["hits"]] == ["Plum sync"]


def test_a_note_called_what_was_typed_does_not_make_the_kind_missing(client):
    with deps.get_db().session() as s:
        s.add_all([Entry(content="Documents for the visa\nPassport, photo"), Document(title="Visa letter", content="visa")])
        s.commit()
    assert find(client, "documents for the visa")["notices"] == []


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_timelines_empty_list_names_find_only_when_find_has_some():
    js = frontend_text("timeline.js")
    said = js[js.index("const timelineNothing =") : js.index("//: Everything that is true of both views")]
    run = "const timelineRenders = {}, part = (kind) => ({ matches: (sel) => sel === kind });\n" + said + """
    const out = [timelineNothing(""), timelineNothing("boiler")];
    timelineRenders.beside = () => [part(".search-says")]; out.push(timelineNothing("-boiler"));
    timelineRenders.beside = () => [part(".search-says"), part(".things-in-find")]; out.push(timelineNothing("boiler"));
    process.stdout.write(JSON.stringify(out));"""
    got = json.loads(subprocess.run(["node", "-e", run], capture_output=True, text=True, check=True, timeout=20).stdout)
    assert got == ["Nothing matches", "Nothing matches “boiler”", "Nothing matches “-boiler”", "Nothing shown here matches “boiler”"]
