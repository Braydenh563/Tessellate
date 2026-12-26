"""Source text: the drive is a browser's (named below); here node runs what stands alone, and the wiring is read.

Read mode is a place to act (the owner, 2026-12-22: "I want to be able to tick checkboxes and do similar actions in
the documents read mode"). A box ticks its own line, found by position; the whole drive is
`tests-e2e/specs/read-mode.spec.js`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.core import runtable
from tests._app_js import JS_DIR

CSS_DIR = Path(__file__).resolve().parents[1] / "frontend" / "css"
RUN_ASSETS = CSS_DIR.parents[1] / "src" / "tessellate" / "api" / "run_sandbox_assets"
node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _js(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _node(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _tasks(body: str):
    return _node(
        f"const renderMarkdown = {{}};\n{_js('read-tasks.js')}\nconst t = renderMarkdown.tasks;\nconsole.log(JSON.stringify((() => {{ {body} }})()));"
    )


@node
def test_a_lines_marks_are_the_ones_the_page_draws():
    """Runs the shipped code in node: list, ordered, quoted and table marks count; code, a link and a remark do not."""
    lines = [
        "- [ ] a",
        "2. [x] b",
        "> - [ ] c",
        "| one | [ ] | [x]|",
        "Inline `[ ]` and [ ] here",
        "[x](url) [x]y",
        "- [ ] a %%[ ] no%%",
        "- **[x]** bold",
    ]
    assert _tasks(f"return {json.dumps(lines)}.map((l) => t.marksIn(l).map((m) => [m.at, m.done]));") == [
        [[3, False]], [[4, True]], [[5, False]], [[9, False], [15, True]], [[18, False]], [], [[3, False]], [[5, True]],
    ]  # fmt: skip


@node
def test_ticks_made_over_newer_words_land_on_them_or_say_no():
    """Two windows: this one ticked, the other wrote. Ticks alone move over; a real edit, or a line that can't be told apart, asks."""
    base = "- [ ] milk\n- [ ] eggs\n\nEnd"
    ticked = "- [ ] milk\n- [x] eggs\n\nEnd"
    newer = "# New heading\n\n- [x] milk\n- [ ] eggs\n\nEnd, and more words"
    ask = "return t.rebase(...{});"
    assert _tasks(ask.format(json.dumps([base, ticked, newer]))) == newer.replace(
        "- [ ] eggs", "- [x] eggs"
    )
    assert _tasks(ask.format(json.dumps([base, ticked + "!", newer]))) is None
    assert _tasks(ask.format(json.dumps([base, ticked, "- [ ] eggs\n- [ ] eggs"]))) is None
    twins = ["- [ ] milk\n- [ ] milk", "- [ ] milk\n- [x] milk", "- [x] milk\n- [ ] milk"]
    assert _tasks(ask.format(json.dumps(twins))) == "- [x] milk\n- [x] milk"


@node
def test_a_remark_that_takes_a_line_says_which():
    """A remark alone on its line goes whole; every line under it is one further down in the document than on the page."""
    text = _js("documents-comments.js")
    parse = text[text.index("  // DOC-COMMENT-BEGIN") : text.index("  // DOC-COMMENT-END")]
    source = "one\n\n%%alone%%\n\ntwo %%beside%% it\n%%again%%\nthree"
    gone, out = _node(
        f"{parse}\nconst gone = []; const out = docCommentStrip({json.dumps(source)}, gone); console.log(JSON.stringify([gone, out]));"
    )
    page, lines = out.split("\n"), source.split("\n")

    def back(line: int) -> int:
        for cut in gone:
            line += cut["count"] if line >= cut["line"] else 0
        return line

    assert gone and [
        lines[back(page.index(word))].split(" ")[0] for word in ("one", "two it", "three")
    ] == ["one", "two", "three"]


def test_every_item_carries_its_line_at_every_depth():
    """Source text: a callout, a quote with a list and a column pass their first line down, so a box names its own."""
    nav, md = _js("navigation.js"), _js("markdown.js")
    assert "function renderMarkdown(container, text, depth = 0, base = 0) {" in nav
    assert "li.dataset.srcLine = blockLine;" in nav
    assert "mdCalloutElement(quoted, depth, blockLine)" in nav and "depth + 1, line + 1);" in md
    assert 'renderMarkdown(host, body.join("\\n"), depth + 1, blockLine)' in nav
    assert "renderMarkdown(spare, text, 0, lineBase)" in _js("documents-preview.js")


def test_a_wrapped_item_hangs_under_its_words():
    """Measured by the sweep (0px between an item's lines, was 25); the words' indent is given back to the box and to lists under it."""
    css = (CSS_DIR / "01-forms-settings.css").read_text(encoding="utf-8")
    rule = css.split("\n.md-task {")[1].split("}")[0]
    assert "padding-inline-start: 1.6em;" in rule
    #: One line each: `:where(x):is(x, …)` is that child itself.
    pulled = ",\n".join((
        ".md-task > :where(input:first-child):is(input:first-child, .cm-md-task-hit:first-child)",
        ".md-task > .cm-md-task-hit:first-child",
        ".md-task > :where(ul):is(ul, .cm-md-task-hit:first-child)",
        ".md-task > :where(ol):is(ol, .cm-md-task-hit:first-child)",
    ))
    assert "margin-inline-start: -1.6em;" in css.split(pulled + " {")[1].split("}")[0]


@node
def test_a_double_clicked_word_is_found_by_its_count_not_its_first_spelling():
    """The third "word" of a line opens the editor at the third, and a word the source spells otherwise at the line's start."""
    source = _js("read-acts.js")
    start = source.index("  function wordAt(")
    body = source[start : source.index("\n  }\n", start) + 5]
    line = "word one word two word **three**"
    calls = [
        [line, "word", 2],
        [line, "three", 0],
        [line, "word", 9],
        [line, "absent", 0],
        [line, "", 0],
    ]
    got = _node(
        f"{body}\nconsole.log(JSON.stringify({json.dumps(calls)}.map((c) => wordAt(...c))));"
    )
    assert got == [18, 25, 18, 0, 0]


def test_a_tick_from_a_note_or_a_save_never_writes_over_newer_words():
    """Source text: a note's tick is rebased on the note as it is now, and a refused document save tries the ticks before it asks."""
    tasks, save = _js("read-tasks.js"), _js("documents-save.js")
    note = tasks[tasks.index("  function note(") :]
    assert "rebase(" in note and "base_hash" in note and "pushUndo(" in note
    resolve = save[save.index("function docResolveConflict(") :]
    assert "docMergeTicks(current)" in resolve[:900]
    assert "renderMarkdown.tasks.rebase(" in save
    assert "renderMarkdown.tasks.box(pane)" in _js("wiring.js").split("function setNoteSource(")[1]


def test_a_notes_card_drawn_whole_ticks_by_its_pieces_lines():
    """Source text: every piece with a box says its lines, a clamped card stays a preview, and one handler does the tick."""
    late, tasks = _js("notes-list-late.js"), _js("read-tasks.js")
    draw = late[late.index("function renderNoteText(") : late.index("\n}\n", late.index("function renderNoteText("))]
    assert draw.count("notePiece(element, ") == 5, "a task, a quote, a callout, a table or fence, and columns"
    assert "renderMarkdown.tasks.card(content, entry)" in late
    card = tasks[tasks.index("  function card(") :][:700]
    assert 'classList.contains("entry-clamped")' in card and "endsWith(content.noteText)" in card
    assert "note(content, entry, null," in card


def test_a_document_put_away_is_read_only_and_says_so():
    """Source text: archived or binned draws no live box, freezes the editor, and the line above it has the way back."""
    acts = _js("read-acts.js")
    preview = _js("documents-preview.js")
    assert "locked: Boolean(currentDoc?.archived_at || currentDoc?.binned)" in preview
    assert (
        "is archived, so it is read-only." in acts and "is in the bin, so it is read-only." in acts
    )
    assert "EditorState.readOnly.of(true)" in acts
    #: `readOnly` stops the keyboard alone; a Live box and a spelling fix write by dispatch (the blind test, 2026-12-22).
    assert "EditorState.changeFilter.of(saved)" in acts
    assert "acts.recheck()" in _js("documents-save.js")
    assert "An earlier version, read-only." in _js("documents-history.js")
    assert "Read-only until restored." in _js("library-cards.js")


def test_the_kept_reading_place_holds_no_words():
    """Source text: beside the editor's offsets, a line number; the words are looked up on the page when it is offered."""
    acts = _js("read-acts.js")
    kept = acts[acts.index("  function remember()") : acts.index("  function hush(")]
    assert "kept.read = renderDocCrumbs.read.line();" in kept and "textContent" not in kept
    surface = _js("documents-surface.js")
    assert "{ head, top, read, hushed, folds, at: Date.now() }" in surface, (
        "a keystroke in the editor drops Read's place"
    )


@node
def test_a_run_is_over_after_its_last_timer_has_run_not_before():
    """The sandbox said `idle` as the last timer fired, before its words were printed: Read ended the run with "Nothing was
    printed", and a chain of timers was over at its first."""
    page = (RUN_ASSETS / "sandbox_page.html").read_text(encoding="utf-8")
    timers = page[
        page.index("    var timers = ") : page.index("    //: The harness is evaluated from a string")
    ]
    out = _node(
        "const heard = []; globalThis.self = globalThis; self.__mmFlush = () => {};"
        "globalThis.postMessage = (m) => heard.push(m.t);"
        + timers
        + """(0, eval)(timers);
        setTimeout(() => { heard.push("first"); setTimeout(() => heard.push("second"), 5); }, 5);
        __mmDone();
        process.on("exit", () => console.log(JSON.stringify(heard)));"""
    )
    assert out == ["done", "first", "second", "idle"]


def test_a_folded_section_is_kept_with_the_place_past_a_reload():
    """L-documents-3281: in the stored map, as numbers, and the editor's own write keeps them."""
    acts = _js("read-acts.js")
    assert "const folded = new Map()" not in acts and "kept.folds = set.size" in acts
    assert "head, top, read, hushed, folds, at" in _js("documents-surface.js")


def test_a_block_that_draws_or_asks_runs_in_read_too():
    """L-documents-3282: a page stands under its block; input() gets a line in the output."""
    acts = _js("read-acts.js")
    #: The list of kinds is the served table's `block` now (`core/runtable.py`), the one source the editor's Run reads too.
    assert "const way = docRunWay(ext);" in acts and "if (!way.page || !way.block) continue;" in acts
    for ext in ("js", "ts", "sql", "py", "html", "css", "svg"):
        assert runtable.row(ext)["page"] and runtable.row(ext)["block"], ext
    assert 'type: "reply", mmRun: 1, value: { line }' in acts and "Run it as a code document" not in acts


def test_a_python_block_with_no_runner_offers_the_runner():
    """L-documents-3286: the line that says so carries the same button the code panel's does."""
    acts = _js("read-acts.js")
    assert "docRunOfferPython(out)" in acts and "needs the Python runner, in Settings" not in acts


def test_a_date_written_in_words_is_a_date_too():
    """L-documents-3287: day and month, either way round; with no year, the nearest one to the fixed day."""
    acts = _js("read-acts.js")
    block = acts[acts.index("  const MONTH ="):acts.index("  const dayOf =")]
    out = _node(
        block + """
        const now = new Date(2026, 11, 23);
        const said = "30 December, 5 January, 1st of June, Dec 24, March 3, 2025, 2026-12-30, 31 April, December 2026, may 3";
        console.log(JSON.stringify([...said.matchAll(DATE)].map((found) => [found[0], dayKey(found, now)])));
        """
    )
    assert out == [
        ["30 December", "2026-12-30"], ["5 January", "2027-01-05"], ["1st of June", "2027-06-01"], ["Dec 24", "2026-12-24"],
        ["March 3, 2025", "2025-03-03"], ["2026-12-30", "2026-12-30"], ["31 April", ""],
    ]
