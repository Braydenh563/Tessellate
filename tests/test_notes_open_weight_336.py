"""Source text: the Notes tab and capture card open light (L-ui-modernisation-336); the filter's fold cache runs in node, the paging and focus shape are browser timing a unit test cannot see.

Measured at 4x CPU on 500 notes (CHANGELOG): the first filter key's long tasks 341 ms (max 187) to 119 (max 62),
the Notes press 232 ms to 176, the first /entries page 200 rows to 50.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text, with_pieces

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _source() -> str:
    text = with_pieces("notes-list.js") + with_pieces("notes-list-load.js")
    out = []
    for name in ("LIVE_QUERY_RE", "ENGINE_QUERY_RE", "TAG_COUNT_RE", "_noteFolds", "_noteQueryParsed"):
        m = re.search(rf"^const {name} =.*?;\n", text, re.M | re.S)
        assert m, name
        out.append(m.group(0))
    for name in ("foldText", "parseNoteQuery", "noteQueryIsEmpty", "noteFold", "warmNoteFilterIndex", "matchesTagCount", "matchesSearch"):
        m = re.search(rf"^function {name}\(.*?^\}}\n", text, re.M | re.S)
        assert m, name
        out.append(m.group(0))
    return "\n".join(out)


def _run(body: str):
    script = f"""
let noteSearch = "";
const NOTE_FLAGS = [];
const noteEngine = {{ bodyIds: () => null }};
const noteSemanticLoaded = () => false;
const noteSortName = (e) => e.title || "";
{_source()}
{body}
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@needs_node
def test_the_fold_follows_an_edit_and_the_query_is_parsed_once_a_search():
    out = _run("""
const rows = [{ id: 1, content: "Apple pie", tags: [] }, { id: 2, content: "Pear", tags: ["Fruit"] }];
warmNoteFilterIndex(rows);
let parses = 0;
const parse = parseNoteQuery;
parseNoteQuery = (raw) => { parses += 1; return parse(raw); };
noteSearch = "apple";
const first = rows.filter(matchesSearch).map((e) => e.id);
rows[0].content = "Plum";          // edited in place: the kept fold is stale and must not answer
rows[1].tags.push("apple");        // a tag added in place counts too
const second = rows.filter(matchesSearch).map((e) => e.id);
noteSearch = "fruit";
const third = rows.filter(matchesSearch).map((e) => e.id);
process.stdout.write(JSON.stringify({ first, second, third, parses }));
""")
    assert out["first"] == [1]
    assert out["second"] == [2]
    assert out["third"] == [2]
    assert out["parses"] == 2  # once for "apple", once for "fruit", not once a note


def test_the_first_page_is_a_screenful_and_the_rest_waits_for_idle():
    load = frontend_text("notes-list-load.js")
    assert "const ENTRIES_FIRST_PAGE = 50;" in load
    assert "const want = first ? ENTRIES_FIRST_PAGE :" in load
    assert "if (!first) await notesListIdle();" in load
    assert "warmNoteFilterIndex(allEntries)" in load


def test_the_capture_card_focus_does_not_scroll():
    card = frontend_text("capture-card.js")
    body = card.split("function focusCaptureCard() {")[1].split("function captureCardDraft")[0]
    assert body.count("focus({ preventScroll: true })") == 2
    assert ".focus();" not in body
    assert body.index("setSelectionRange") < body.index("body.focus(")
