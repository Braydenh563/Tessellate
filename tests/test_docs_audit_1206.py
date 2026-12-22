"""Source text: each row is a rendered-UI or keyboard behaviour that needs a browser, so these tests pin the source lines that fixed it.

Small fixes from the documents audit of 2026-12-06 (rows 8 to 21; L-documents-132 to 145).

Each test names its row and the measured line it replaced; sweeps are in
`scratchpad/d1206docs/` (untracked).
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


@needs_node
def test_undo_and_redo_say_what_they_did():
    """L-documents-132 (row 8): `.dgm-live` kept "Renamed to Second." through four undos and four redos.
    undoprobe.js at 1440 after: "Undone.", "Nothing to undo.", "Redone.", "Nothing to redo." seen and heard,
    on a flowchart and a sequence diagram."""
    kindbar = _read("diagram-kindbar.js")
    hist = kindbar[kindbar.index("  function hist(S, say) {") :]
    hist = hist[: hist.index("\n  }\n") + 4]
    script = (
        hist
        + """
const said = [];
let at = 1;
const io = { undo: () => at > 0 && ((at -= 1), true), redo: () => at < 1 && ((at += 1), true) };
const S = { io };
hist(S, (_, text) => said.push(text));
hist(S, (_, text) => said.push("twice"));
io.undo(); io.undo(); io.redo(); io.redo();
console.log(JSON.stringify(said));
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout) == ["Undone.", "Nothing to undo.", "Redone.", "Nothing to redo."]
    builder = _read("diagram-builder.js")
    assert "if (S) diagramModel.kindbar.hist(S, say);" in builder


def test_every_diagram_copy_confirms():
    """L-documents-134 (row 10): Copy as Mermaid and Copy as SVG reached the clipboard with no toast and no
    live message; Copy as picture toasted. Each text copy now goes through `copyText`, which confirms."""
    embed = _read("diagram-embed.js")
    out = embed[embed.index("async function out(how, source") :]
    out = out[: out.index("\n  }\n")]
    assert "copyToClipboard(" not in out
    assert 'copyText(source, "Mermaid source")' in out and 'copyText(svg, "SVG")' in out
    copy = embed[embed.index("const copyText = async (text, what) =>") :]
    assert "toast(" in copy[: copy.index("\n")]


def test_the_rename_field_takes_the_builders_font():
    """L-documents-139 (row 15): the rename field on the picture was the browser's 13.33 px Arial, 152x21.
    fontprobe.js at 1440 after: 14.72 px system-ui like the builder, 152x30; the builder's other inputs
    (search, value fields) already had the app's font."""
    css = (JS.parent / "css" / "diagram-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index(".dgm-rename {") :]
    assert "font: inherit;" in rule[: rule.index("}")]


def test_the_find_panel_speaks_the_apps_words_and_refuses_a_bad_pattern():
    """L-documents-140 and 141 (rows 16, 17): CodeMirror's panel said "next", "match case", "regexp", "by word"
    and a bare 24x24 "×"; "(alpha" with Regexp said nothing and set no aria-invalid. findprobe.js at 1440 after:
    "Next | Previous | All | Match case | Regular expression | Whole word | ... | Replace all", the close button
    "Close find" 28x28, and "Not a valid pattern" with aria-invalid="true" until the pattern parses."""
    cm = _read("documents-find-panel.js")
    #: The words are the compact panel's own labels now (docFindPanel), no longer the library's phrase table.
    panel = cm[cm.index("function docFindToggles(") : cm.index("function docFindPanel(")] + cm[cm.index("function docFindPanel(") :]
    for word in ('"Aa", "Match case"', '".*", "Regular expression"', '"ab", "Whole word"', '"close", "Close find"'.replace('"close", ', 'docFindButton("close", ')):
        assert word in panel, word
    replace = (JS.parent / "index.html").read_text(encoding="utf-8")
    for label in ("Regular expression", "Match case", "Whole word"):
        assert f"<span>{label}</span>" in replace  # the every-document dialog uses the same words
    count = panel
    assert 'if (!query.valid) return "Not a valid pattern";' in cm
    assert 'search.setAttribute("aria-invalid", "true")' in count and 'search.removeAttribute("aria-invalid")' in count
    css = (JS.parent / "css" / "library-lazy.css").read_text(encoding="utf-8")
    close = css[css.index(':is(.doc-editor, .note-surface) .cm-search button[name="close"] {') :]
    close = close[: close.index("}")]
    assert "min-width: var(--target-min);" in close and "24px" not in close


def test_the_replace_in_all_confirm_reads_as_a_sentence():
    """L-documents-142 (row 18): "19 matches in 5 documents change. Press again to replace; Undo takes it all back." """
    replace = _read("documents-replace.js")
    assert '`This changes ${nounCount(total, "match", "matches")} in ${nounCount(after.length, "document")}. Press again to replace. Undo takes it all back.`' in replace
    assert "change. Press again" not in replace


def test_a_slash_word_that_matches_nothing_says_so():
    """Row 21: "/zzzz" closed the menu silently. It now stays open on one disabled row until Escape or a space."""
    src = (JS / "editor.js").read_text(encoding="utf-8")
    #: L-ui-modernisation-476 widened the guard: the `[[` menu keeps its empty row too. The row's words are `editorMenuNote`'s.
    note = src[src.index("function editorMenuNote()"):]
    note = note[: note.index("\n}\n")]
    assert 'if (items.length || (trigger !== "[[" && !(trigger === "/" && query))) return null;' in note
    body = src[src.index("function editorRenderMenu()"):]
    body = body[: body.index("\n}\n")]
    assert "editorMenuNote()" in body and "return editorCloseMenu();" in body
    body += note
    assert '"No command matches"' in body and '"No notes yet"' in body and '"No match"' in body and 'said.setAttribute("aria-disabled", "true");' in body
    design = (JS.parents[1] / "docs" / "DESIGN.md").read_text(encoding="utf-8")
    assert "`.editor-menu-empty` row" in design


def test_a_diagram_hint_names_the_builder_keys():
    """Row 12: under a diagram the hint named Ctrl+J and Ctrl+Shift+Enter, which do nothing there."""
    html = (JS.parent / "index.html").read_text(encoding="utf-8")
    line = html[html.index('<p class="muted doc-hint doc-hint-diagram">'):]
    line = line[: line.index("</p>")]
    assert "<kbd>Insert</kbd>" in line and "<kbd>J</kbd>" not in line and "<kbd>Enter</kbd> renames" in line
    css = (JS.parent / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert "#tab-documents.doc-is-code:not(.doc-is-diagram) .doc-hint-code," in css
    assert "#tab-documents.doc-is-diagram .doc-hint-diagram {" in css


def test_diagram_announcements_name_the_item_and_say_connector():
    """Row 20: "Added lost.", "Deleted First with 1 join." and a Gantt row heard as
    "Milestone, task, milestone, milestone, 0d"."""
    kinds = (JS / "diagram-kinds.js").read_text(encoding="utf-8")
    assert 'const said = tile.said || `${/^[aeiou]/i.test(tile.name) ? "an" : "a"} ${tile.name.toLowerCase()}`;' in kinds
    assert 'said: "a lost message"' in kinds and "kit.commit(S, `Added ${said}${where}" in kinds
    builder = (JS / "diagram-builder.js").read_text(encoding="utf-8")
    assert '"connector" : "connectors"' in builder and '"join" : "joins"' not in builder
    more = (JS / "diagram-kinds-more.js").read_text(encoding="utf-8")
    assert 'return { meta: when || (mile ? "no length" : n.spec), show: n.spec, kind };' in more


def test_a_finding_with_one_answer_offers_change_and_fix_all_says_its_share():
    """Row 19: "Did you mean …?" and a grammar finding with one wording offered only Ignore; "Fix all 5" over 9 listed."""
    src = (JS / "documents-prose-check.js").read_text(encoding="utf-8")
    #: The one-answer pick moved into docProseOneAnswer (L-documents deep audit 1212, tested there); the spelling hint still follows it.
    assert "docProseOneAnswer(finding.alternatives) ?? (docSpellGuesses.hint(finding) || null)" in src
    assert "docProseFix({ ...finding, replacement: one })" in src
    assert '`Fix ${fixable.length.toLocaleString("en")} of ${n.toLocaleString("en")}`' in src
    fix_all = src[src.index("function docProseFixAll()"):]
    assert ".filter((f) => f.replacement !== null && !DOC_FIX_ALL_NEVER.has(f.rule))" in fix_all[:600]
