"""Source text: the wiring needs a browser, so the markup and file shape are read; one Find box (L-general-8506).

The order is one function (`findOrder`, find-order.js), run here in node as the other JS tests are.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from sqlalchemy import text

from tests._app_js import app_js_text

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
    commands = [cmd("See the contacts web", 2), cmd("View background", 1), cmd("Seed the graph", 3, held=True)]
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
    commands = [cmd(f"Seed command {i}", held=True) for i in range(9)]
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


def call(expression: str, *args):
    """One of find-order.js's pure helpers, on `args`."""
    script = (JS / "find-order.js").read_text(encoding="utf-8") + f"\nconsole.log(JSON.stringify({expression}(...JSON.parse(process.argv[1]))) ?? 'null');"
    out = subprocess.run(["node", "-e", script, json.dumps(args)], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


def test_a_command_holds_the_words_only_from_the_first_letter_of_a_word():
    """"seed" listed See the contacts web (a slip), and a mid-word match is no better."""
    js = (JS / "app-palette.js").read_text(encoding="utf-8")
    at = js.index("  function paletteStarts(")
    cut = js[at : js.index("\n  }\n", at) + 4]
    typed = ["seed", "graph", "dark", "print", "shelf", "priya", "plan", "note"]
    cases = [(f"open the {w}s page", [w]) for w in typed] + [(f"x{w} see the contacts web", [w]) for w in typed]
    cases += [("toggle light/dark", ["dark"]), ("view background", ["ground"])]
    script = r"const escapeForFind = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');" "\n"
    script += f"{cut}console.log(JSON.stringify({json.dumps(cases)}.map(([t, w]) => paletteStarts(t, w))))"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(out.stdout) == [True] * 8 + [False] * 8 + [True, False]
    assert "held: paletteStarts(paletteNamed(row), words)" in js


def test_the_second_line_says_why_only_where_it_surprises():
    for plain in ("matched the title", "matched your words", "matched the first line", "matched the text", "matched a tag", "matched your filters"):
        assert call("findOrder.why", [plain]) == "", plain
    assert call("findOrder.why", ["matched your words", "similar meaning"]) == "", "the words are on the row"
    assert call("findOrder.why", ["similar meaning"]) == "similar meaning"
    assert call("findOrder.why", ["matched its caption or text"]) == "matched its caption or text"
    assert call("findOrder.why", ["in the bin", "matched the title"]) == "in the bin"


def test_a_page_that_is_kept_is_offered_before_one_that_is_not_yet_made():
    names = [{"name": "Seedlings"}, {"name": "Seed library"}, {"name": "Priya", "aliases": ["Pri Nair"]}]
    assert call("findOrder.kept", "seed", names) == "Seed library", "a whole word first"
    assert call("findOrder.kept", "Seed Library", names) == "Seed library"
    assert call("findOrder.kept", "pri nair", names) == "Priya"
    assert call("findOrder.kept", "seedl", names) == "Seedlings"
    assert call("findOrder.kept", "hinge", names) == ""
    assert call("findOrder.kept", "seed", [*names, {"name": "seed"}]) == "seed", "a page of exactly these words wins"


def test_a_pointer_at_rest_lights_nothing():
    """The first event after a draw only says where the pointer is."""
    assert call("findOrder.stirred", None, {"clientX": 5, "clientY": 5}) is False
    assert call("findOrder.stirred", {"clientX": 5, "clientY": 5}, {"clientX": 5, "clientY": 5}) is False
    assert call("findOrder.stirred", {"clientX": 5, "clientY": 5}, {"clientX": 6, "clientY": 5}) is True
    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert "button.finder-row:hover,\n.finder-row.is-active" not in css, "one lit row: the hover does not light a second"


def test_the_drag_grip_has_its_own_gutter_and_sort_shares_the_counts_line():
    drag = (JS / "obj-drag.js").read_text(encoding="utf-8")
    assert 'next.matches(".finder-row")' in drag and 'classList.toggle("is-inside", next.matches' in drag
    css = ROOT / "frontend" / "css"
    assert ".obj-grip.is-inside {\n  inline-size: var(--space-7);" in (css / "objmove-lazy.css").read_text(encoding="utf-8")
    assert "padding-inline-start: var(--space-8);" in (css / "search-lazy.css").read_text(encoding="utf-8")
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    line = html[html.index('class="finder-countline"') :][:900]
    assert 'id="finder-summary"' in line and 'id="finder-sort"' in line


def test_a_name_typed_in_full_puts_its_page_first():
    """A tester typed "seed library" and saw no way to everything about it (L-general-8506)."""
    names = [{"name": "Seed library"}, {"name": "Priya", "aliases": ["Pri Nair"]}]
    for typed in ("seed library", "Seed Library", "pri nair"):
        rows = order(typed, [], [note(1), note(2)], names=names)
        assert rows[0].get("special") == "room", typed
    assert [r.get("special") for r in order("seed", [], [note(1), note(2)], names=names)][:2] == [None, "room"]
    assert order("seed library", [], [], names=names)[0].get("special") == "room", "a kept page needs no other hit"


def test_a_due_date_is_said_as_reminders_says_it():
    now = 1798300000000  # 2026-12-26 in every zone
    say = lambda hit: call("findOrder.due", hit, now)  # noqa: E731
    assert say({"due": "2026-12-20T10:00:00+00:00"}) == {"lead": "Was due", "late": True}
    assert say({"due": "2027-01-04T10:00:00+00:00"}) == {"lead": "Due", "late": False}
    assert say({"due": "2026-12-20", "done": True}) == {"lead": "Done", "late": False}
    assert say({"written": "2026-12-20"}) is None


def test_a_dated_row_reads_its_date_from_the_record_and_not_the_index(client, session):
    """The index keeps the day it was written under; a row written past the ORM kept saying Jan 4 of one due Dec 25."""
    made = client.post("/reminders", json={"text": "pay the quokka keeper", "due_at": "2099-01-04T10:00:00Z"}).json()
    goal = client.post("/goals", json={"title": "quokka fence", "target_date": "2099-02-01"}).json()
    session.execute(text("UPDATE reminders SET due_at = '2098-12-25 10:00:00' WHERE id = :id"), {"id": made["id"]})
    session.execute(text("UPDATE goals SET target_date = '2098-11-01' WHERE id = :id"), {"id": goal["id"]})
    session.commit()
    hits = {hit["kind"]: hit for hit in client.get("/search?q=quokka").json()["hits"]}
    assert hits["reminder"]["due"].startswith("2098-12-25T10:00:00") and hits["reminder"]["written"] == "2098-12-25"
    assert hits["goal"]["due"] == hits["goal"]["written"] == "2098-11-01"


def test_words_that_are_an_act_have_no_page_of_their_own():
    act = [cmd("Remind you: Dentist", 0, told=True, group="Do it")]
    assert "room" not in titles(order("remind me friday 9 dentist", act, [note(1)]))
    assert "room" in titles(order("friday dentist", [], [note(1)])), "a name with no act still has one"


def test_a_kept_name_typed_in_full_is_not_quoted():
    source = (JS / "find-box.js").read_text(encoding="utf-8")
    assert "Everything about ${kept || `“${q}”`}" in source, "quotes mark words nobody keeps a page of"
