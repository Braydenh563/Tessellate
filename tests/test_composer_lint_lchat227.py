"""Source text: the underline mirror is page JS and CSS that needs a browser to lay out over the field, so the test pins the source that paints it.

L-chat-227 (VC1): Harper underlines on the chat composer and the Ask box.

The lint, the findings filter and the fix popover are the documents' own (documents-prose.js);
composer-lint.js adds only a mirror that paints the underlines over the field, with the text
transparent, and the click that opens the popover."""
import json
import subprocess
from pathlib import Path
from tests._app_js import with_pieces

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
SRC = (JS / "composer-lint.js").read_text(encoding="utf-8")
PROSE = with_pieces("documents-prose.js")


def _segments(text, findings):
    script = (
        "const w={__composerLintTest:{}};global.window=w;global.document={addEventListener(){},activeElement:null};"
        + SRC
        + f";console.log(JSON.stringify(w.__composerLintTest.segments({json.dumps(text)},{json.dumps(findings)})))"
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def _f(start, end, text):
    return {"start": start, "end": end, "text": text}


def test_the_mirror_splits_the_text_around_each_finding_in_order():
    text = "this are a test and and more"
    segs = _segments(text, [_f(5, 8, "are"), _f(20, 23, "and")])
    assert "".join(s["text"] for s in segs) == text
    assert [s["text"] for s in segs if s["index"] is not None] == ["are", "and"]
    assert [s["index"] for s in segs if s["index"] is not None] == [0, 1]


def test_a_finding_that_no_longer_matches_the_text_or_overlaps_is_dropped():
    text = "this are fine"
    segs = _segments(text, [_f(5, 8, "xyz"), _f(5, 8, "are"), _f(6, 9, "re ")])
    assert [s["text"] for s in segs if s["index"] is not None] == ["are"]
    assert "".join(s["text"] for s in segs) == text


def test_a_trailing_newline_keeps_its_line_in_the_mirror():
    segs = _segments("one\n", [])
    assert "".join(s["text"] for s in segs).endswith("\n ")


def test_it_reuses_the_documents_lint_and_popover_and_adds_no_global():
    assert "docGrammarAsk(" in SRC and "docGrammarFindings(" in SRC and "docProseRemap(" in SRC
    assert "noteGrammarMenu(" in SRC
    assert "docGrammarEnabled()" in SRC
    #: The library bundle (documents-prose.js) is fetched on the first check, not at boot.
    assert 'ensureModule("library")' in SRC
    assert SRC.lstrip().startswith("//") and "(() => {" in SRC and SRC.rstrip().endswith("})();")
    assert "#chat-input" in SRC and "#question" in SRC
    assert ".style.cssText" not in SRC and "setAttribute(\"style\"" not in SRC


def test_the_popover_takes_a_host_so_a_textarea_can_use_it():
    """noteGrammarMenu no longer reaches into the CodeMirror view directly: the editor and
    the composer each hand it three things (read the text, replace a span, redraw)."""
    body = PROSE.split("function noteGrammarMenu(", 1)[1].split("\n}\n", 1)[0]
    assert "view.noteHost ||" in body
    assert "host.replace(" in body and "host.text()" in body and "host.refresh()" in body
    assert "view.dispatch" not in body.split("const host", 1)[1].split("const items", 1)[1]


def test_it_rides_the_quick_note_bundle():
    entries = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    assert '"/js/composer-lint.js"' in entries
    from tests._app_js import LAZY_PIECES
    assert "composer-lint.js" in LAZY_PIECES


def test_the_lint_waits_for_a_pause_and_only_runs_on_prose():
    assert "COMPOSER_LINT_DEBOUNCE_MS" in SRC
    #: Under three words there is nothing to check, and a slash command or a code fence is not prose.
    assert "words" in SRC and '"/"' in SRC and "```" in SRC


def test_quick_note_and_the_transcript_are_underlined_too_and_the_desk_is_not_doubled():
    """L-ui-modernisation-410: the same mirror on the other prose fields; grammar kinds only (the speller owns typos).

    The writing desk's draft is a live note surface, so its CodeMirror view underlines it; a mirror there drew twice."""
    boxes = SRC.split("COMPOSER_LINT_BOXES = ")[1].split(";")[0]
    assert "#draft-text" not in boxes
    assert '"draft-text": { size: "box", live: true }' in (JS / "documents-wiring.js").read_text(encoding="utf-8")
    for box in ("#quick-note-text", "#meeting-transcript"):
        assert box in boxes
        assert f'id="{box[1:]}"' in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


def test_the_capture_card_is_underlined_and_the_desk_thoughts_by_their_own_editor():
    """L-chat-848: the capture card's body (built by capture-card.js, so no id in index.html) gets
    the same mirror and fix popover as Quick note. The writing desk's thoughts box is an editor view
    over a hidden textarea, so a mirror on the textarea drew its marks above the box (audit b3:
    y 110 against text at y 291): the view runs the grammar plugin itself."""
    boxes = SRC.split("COMPOSER_LINT_BOXES = ")[1].split(";")[0]
    assert "#capture-card-body" in boxes and "#draft-thoughts" not in boxes
    assert 'id: "capture-card-body"' in (JS / "capture-card.js").read_text(encoding="utf-8")
    wiring = (JS / "documents-wiring.js").read_text(encoding="utf-8")
    assert "[docLiveExtensions(CM), CM.language.codeFolding(), noteGrammarPlugin(CM)] : [noteGrammarPlugin(CM)]" in wiring
