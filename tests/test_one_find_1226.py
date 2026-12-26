"""Source text: the wiring needs a browser, so the markup and file shape are read; one Find box (L-general-8506).

The order is one function (`findOrder`, find-order.js), run here in node as the other JS tests are.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from tests._app_js import app_js_text

import pytest

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def order(query: str, commands: list[dict] | None = None, hits: list[dict] | None = None, **opts) -> list[dict]:
    script = (
        (JS / "find-order.js").read_text(encoding="utf-8")
        + "\nconst a = JSON.parse(process.argv[1]); console.log(JSON.stringify(findOrder(a.q, a.c, a.h, a.o)));"
    )
    args = json.dumps({"q": query, "c": commands or [], "h": hits or [], "o": opts})
    out = subprocess.run(["node", "-e", script, args], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


def cmd(label: str, score: int = 3, **more) -> dict:
    return {"label": label, "score": score, "group": more.pop("group", "Everywhere"), **more}


def note(i: int, title: str | None = None) -> dict:
    return {"kind": "note", "id": i, "title": title or f"Seed note {i}"}


def titles(rows: list[dict]) -> list[str]:
    return [r.get("special") or r.get("title") or r.get("label") for r in rows]


def test_the_notebook_is_above_every_command_that_only_mentions_the_word():
    commands = [cmd("See the contacts web", 1, loose=True), cmd("View background", 1, loose=True), cmd("Seed the graph", 3)]
    rows = order("seed", commands, [note(1), note(2)])
    assert [r["section"] for r in rows][:2] == ["notebook", "notebook"]
    do = [r for r in rows if r["section"] == "do"]
    assert titles(do) == ["Seed the graph", "new", "ask"], "a row that only mentions the word is not offered beside the notebook"


def test_a_place_named_in_full_and_an_act_come_first():
    commands = [cmd("Seed library", 2), cmd("Go to Graph", 5, place=True), cmd("Remind you: x", 0, told=True, group="Do it")]
    rows = order("graph", commands, [note(1, "Graph theory")])
    assert titles(rows)[:3] == ["Go to Graph", "Remind you: x", "Graph theory"]
    assert rows[0]["section"] == "top"


def test_a_learned_pick_goes_first():
    rows = order("se", [cmd("Settings", 4, picked=2)], [note(1)])
    assert titles(rows)[0] == "Settings"


def test_six_notebook_rows_then_show_all_and_five_commands():
    commands = [cmd(f"Seed command {i}") for i in range(9)]
    rows = order("seed", commands, [note(i) for i in range(1, 11)], total=22)
    book = [r for r in rows if r["section"] == "notebook"]
    assert [r.get("special") for r in book].count("room") == 1
    assert len([r for r in book if not r.get("special")]) == 6
    assert book[1]["special"] == "room", "right under the first row, so Enter still opens the best match"
    assert book[-1]["special"] == "all" and book[-1]["total"] == 22
    do = [r for r in rows if r["section"] == "do"]
    assert len([r for r in do if not r.get("special")]) == 5
    assert [r.get("special") for r in do][-2:] == ["new", "ask"]


def test_show_all_lists_every_hit():
    rows = order("seed", [], [note(i) for i in range(1, 11)], all=True, total=10)
    book = [r for r in rows if r["section"] == "notebook" and not r.get("special")]
    assert len(book) == 10
    assert "all" not in titles(rows)


@pytest.mark.parametrize("query", ["what is a seed swap?", "how do I plant seeds", "tag:garden", "#seed", "seed " * 20])
def test_no_room_row_for_a_question_an_operator_or_a_long_line(query):
    rows = order(query, [], [note(1)])
    assert "room" not in titles(rows)


def test_with_nothing_in_the_notebook_the_commands_stand_and_the_two_offers_close():
    rows = order("flux", [cmd("Flux capacitor", 1, loose=True)], [])
    assert titles(rows) == ["Flux capacitor", "new", "ask"]


def test_a_question_the_guide_answers_is_the_one_ask_row():
    rows = order("how do I export?", [cmd("Ask Atlas: how do I export?", 0, ask=True)], [note(1)])
    assert [r.get("special") for r in rows if r["section"] == "do"] == [None, "new"]


def test_a_command_prefix_and_nothing_typed_list_commands_only():
    commands = [cmd("New note", group="Recent"), cmd("Go to Graph")]
    for query in ("", ">new"):
        rows = order(query, commands, [note(1)])
        assert [r["section"] for r in rows] == ["Recent", "Everywhere"]


def test_a_kind_chip_lists_that_kind_only():
    rows = order("seed", [cmd("Seed command")], [note(1)], kind="note")
    assert [r["section"] for r in rows] == ["notebook"]


def test_one_box_only():
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert 'id="palette-overlay"' not in html and 'id="palette-input"' not in html
    assert 'id="finder-overlay"' in html
    for name in ("app-palette.js", "palette-utility.js", "palette-notes.js", "quickadd.js", "whiteboard-commands.js"):
        source = (JS / name).read_text(encoding="utf-8")
        assert "palette-input" not in source and "palette-overlay" not in source, name
    assert not (JS / "palette-objects.js").exists(), "the palette's own second search of the notebook is gone"


def test_a_commands_only_line_is_learned_without_its_mark_and_is_not_a_past_search():
    js = app_js_text()
    assert '$("finder-input").value.replace(/^\\s*>/, "").trim().toLowerCase()' in js
    assert '!text.startsWith(">")) prefs.setJSON(searchRecent.key(scope)' in js
