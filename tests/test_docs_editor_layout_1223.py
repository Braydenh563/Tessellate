"""Source text: what sits where in the markup and the menu is decided in files no Python call runs. The document
editor's controls after DOCUMENTS_PLAN 29: one row for a finding met many times, the panel beside the
text, the menu in the order of the work. The parts that can run are run in node; the rest reads the source."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
HTML = (ROOT / "frontend" / "surfaces" / "documents.html").read_text(encoding="utf-8")


def _js(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _function(source: str, name: str) -> str:
    """One function of a file whose functions are indented two spaces."""
    start = source.index(f"  function {name}(")
    return source[start : source.index("\n  }\n", start) + 4]


def _node(script: str):
    node = shutil.which("node")
    if not node:  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not available")
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_same_finding_in_many_places_is_one_run():
    """ "very very" written 28 times was 28 rows, and 28 presses to put right."""
    body = _function(_js("documents-prose-check.js"), "docProseRuns")
    found = [
        {"rule": "repeat", "text": text, "message": "m", "replacement": fix, "start": at}
        for at, (text, fix) in enumerate([("very very", "very"), ("alot", "a lot"), ("Very very", "very"), ("alot", None)])
    ]
    runs = _node(f"{body};process.stdout.write(JSON.stringify(docProseRuns({json.dumps(found)}).map((r) => r.map((f) => f.start))))")
    assert runs == [[0, 2], [1], [3]], "one run for a rule, its words in any case and its answer, in the order first met"


def test_changing_every_place_is_one_step_from_the_back():
    body = _function(_js("documents-prose-check.js"), "docProseFixEach")
    script = """
class Event {}
const box = { value: "very very a very very b", dispatchEvent() {} };
let steps = 0;
const docSurface = () => box, docUndoBreak = () => (steps += 1);
const toast = () => {}, voiceLine = () => "", chordLabel = (keys) => keys, markDocDirty = () => {}, renderDocProse = () => {};
"""
    apply = _function(_js("documents-prose-check.js"), "docProseApply")
    finds = [{"start": s, "end": s + 9, "text": "very very", "replacement": "very"} for s in (0, 12)]
    out = _node(
        f"{script}{apply}{body}"
        f"docProseFixEach({json.dumps(finds)});process.stdout.write(JSON.stringify([box.value, steps]))"
    )
    assert out == ["very a very b", 1]


def test_a_side_the_writer_chose_wins_over_the_room():
    source = _js("documents-findings.js")
    choice = _function(source, "docProseDockChoice")
    run = "const DOC_PROSE_DOCK_KEY='k';let kept=null;const prefs={get:()=>kept};const docProseRoomSide={side:'right'};" + choice
    out = _node(run + ";const o=[];for(kept of [null,'bottom','right'])o.push(docProseDockChoice());process.stdout.write(JSON.stringify(o))")
    assert out == ["right", "bottom", "right"]
    opened = source.index("docProseRoomSide(), applyDocProseDock();")
    assert opened < source.index('panel.classList.toggle("hidden", !open);', opened), "measured before the panel takes its width"


def test_find_is_in_the_header_and_the_menu_is_in_the_order_of_the_work():
    actions = HTML[HTML.index('doc-actions') :]
    #: With the icons at the end, after the view: test_dock_grammar.py's one trailing group.
    assert actions.index("doc-view-cluster") < actions.index('id="doc-find-toggle"') < actions.index('id="doc-dock-menu"')
    assert HTML.count('id="doc-find-toggle"') == 1
    kind = _js("documents-file-kind.js")
    for name in ("Page and toolbar", "While you write", "Text tools", "Organise"):
        assert name in kind, name
    for old in ("Editor and layout", '"ph:folder-simple This document"'):
        assert old not in kind, old


def test_an_unset_goal_is_a_menu_row_and_not_a_status_bar_control():
    assert re.search(r'#doc-word-goal\[aria-pressed="false"\] \{\s*display: none', CSS)
    assert '"doc-word-goal"' in _js("documents-file-kind.js")


def test_the_selection_bar_starts_with_the_block_and_can_comment():
    bar = _js("editor-selection-bar.js").split("const SELECTION_BAR_ACTIONS = [", 1)[1].split("];", 1)[0]
    order = [bar.index(mark) for mark in ("turn: true", 'md: "bold"', 'md: "annotate"', "note: true", "ask: true", "inlineAi: true")]
    assert order == sorted(order)


def test_the_slash_menu_has_the_lists_before_the_small_headings():
    rows = _js("editor.js").split("function editorBlockRows(", 1)[1]
    order = [rows.index(f'id: "{row}"') for row in ("h1", "heading", "h3", "bullets", "numbered", "checklist", "quote", "divider", "h4", "h5", "h6")]
    assert order == sorted(order)


def test_moving_a_document_to_the_bin_asks_nothing_and_can_be_undone():
    ops = _js("documents-export-ops.js")
    body = ops.split("async function deleteCurrentDocument()", 1)[1].split("\n  }\n", 1)[0]
    assert "confirmDialog" not in body and "deleteDocumentWithUndo(currentDoc)" in body


def test_a_place_a_suggestion_shows_gets_no_formatting_bar():
    """The press on a row selects its words to show them, and the bar lay over the row (audited at 1440 and 390)."""
    bar = _js("editor-selection-bar.js")
    shown = bar[bar.index("function selectionIsShown") : bar.index("\n}\n", bar.index("function selectionIsShown")) + 2]
    run = "const window={docShownRange:'4:9'},document={querySelector:()=>null};" + shown
    run += ";process.stdout.write(JSON.stringify([[4,9],[4,12],[4,9]].map(([a,b])=>!!selectionIsShown({selectionStart:a,selectionEnd:b}))))"
    assert _node(run) == [True, False, False], "and the writer's own selection, once made, has its bar"
    assert "window.docShownRange = `${finding.start}:${finding.end}`" in _js("documents-prose-check.js")


def test_a_dialog_opened_from_more_gives_the_focus_back():
    """History closed with Escape left the focus on the page's body."""
    kind = _js("documents-file-kind.js")
    assert '["doc-history-dialog", "doc-word-goal-dialog"].includes(event.target.id) && docMenuDone(), true)' in kind


def test_escape_closes_suggestions_from_a_row():
    keys = _function(_js("documents-prose-check.js"), "docProseRowKeys")
    assert 'event.key === "Escape"' in keys and '$("doc-prose").focus()' in keys


# --- the blind test (2026-12-23) ---------------------------------------------------------------------------------


def test_a_whole_line_command_keeps_the_caret_in_the_words():
    """Heading or List with a bare caret left the line selected, so the next key replaced it."""
    out = _node(
        _function(_js("documents-md-actions.js"), "mdKeepCaret")
        + """
const at = (start, end, lineStart, length, lineEnd) => {
  let said; mdKeepCaret({ setSelectionRange: (...a) => (said = a) }, { start, end }, lineStart, length, lineEnd); return said;
};
// "Buy seeds" -> "## Buy seeds": caret at the end, in the middle, on an empty line; the marker taken off; a real selection.
console.log(JSON.stringify([at(9, 9, 0, 12, 9), at(4, 4, 0, 12, 9), at(0, 0, 0, 3, 0), at(1, 1, 0, 9, 12), at(0, 9, 0, 12, 9)]));
"""
    )
    assert out == [[12, 12], [7, 7], [3, 3], [0, 0], [0, 12]]


def test_a_toast_stands_above_a_phones_formatting_bar_and_comes_back_when_the_focus_goes():
    """At 390 the bin's Undo lay unseen on Heading and Bold: the menu row it had stepped aside for was gone, the class stayed."""
    js = _js("toast-place.js")
    assert 'rect(document.getElementById("doc-phone-bar"))' in js
    out = js[js.index('addEventListener("focusout"') :]
    assert "!event.relatedTarget && asked(event)" in out[:200] and "soon();" in js.split("const asked = ")[1].split("};")[0]


def test_the_selection_bar_waits_while_the_find_panel_has_the_focus():
    assert 'document.activeElement?.closest(".cm-search")' in _js("editor-selection-bar.js").split("function selectionIsShown(")[1].split("\n}\n")[0]


def test_an_ignored_word_stays_ignored():
    """After a reload, and from the grammar checker's list once the spelling rule's finding was put away."""
    panel = _js("documents-suggest-panel.js")
    start = panel.index("  const DOC_IGNORED_KEY")
    block = panel[start : panel.index("  function docProseKey", start)]
    out = _node(
        "const kept = {}; const sessionStorage = { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; } };\n"
        + "const load = () => { " + block + " return docProseIgnored; };\n"
        + 'const one = load(); one.add("1:spelling:alot"); one.add("1:repeat:very"); one.delete("1:repeat:very");\n'
        + "console.log(JSON.stringify([...load()]));"
    )
    assert out == ["1:spelling:alot"]
    assert 'rule: "spelling" }' in _js("documents-prose-grammar.js").split("function docProseExtras(")[1].split("\n}\n")[0]
    #: The keys hold words of the document, so a lock takes them: test_lock_loads_afresh.py's `HOLDS_WORDS`.


def test_a_recent_rows_facts_are_drawn_whole():
    """The live word count wrote over the row's last piece, the "ago" span: "0 words · just now · 2 words · just now"."""
    assert "meta.replaceChildren(...docItemFacts(entry));" in _js("documents-scroll-status.js")
    assert "meta.append(...docItemFacts(doc));" in _function(_js("documents-surface.js"), "renderDocList")


def test_a_card_shows_no_comment():
    from tessellate.api.routes_documents import _preview
    from tessellate.core.docexport import without_comments

    assert without_comments("A ==water butt== %%Check it%% by the shed. %%And this%%") == "A water butt by the shed. "
    assert without_comments("`%%kept%%` in code") == "`%%kept%%` in code"
    assert "%%" not in _preview("Fill the ==water butt== %%Check it still holds water%% first.")
