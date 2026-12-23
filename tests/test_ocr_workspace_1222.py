"""Source text: the widths, the one row and the saves are measured in a running browser by
scratchpad/ui-sweeps/ocr1222.js; there is no browser in the test run.

The OCR workspace's layout (the owner, 2026-12-22: "I think the ocr workspace needs a bit of a
visual ui/ux upgrade and redesign").

Measured with scratchpad/ui-sweeps/ocr1222.js. Before: the text had 31% of the room at 1440 (416 px
beside 769), a second row of actions with a second kebab under it, a card of 101 to 167 px round
every paragraph, and a word corrected in place was lost on closing. Now: the picture and its text
share the room (592 and 592), one tool row at every width, one kebab, one filled action, and a
correction saves itself. The numbers are the sweep's; these tests pin what gives them, and run the
word pairing in node.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
SURFACE = (FRONTEND / "surfaces" / "ocr.html").read_text(encoding="utf-8")
CSS = (FRONTEND / "css" / "ocr-lazy.css").read_text(encoding="utf-8")


def _js(name: str) -> str:
    return (FRONTEND / "js" / name).read_text(encoding="utf-8")


def test_the_picture_and_its_text_share_the_room() -> None:
    """Source text: widths are only measured in a running browser (the sweep); this pins the columns that give them."""
    panes = re.search(r"\n\.ocr-panes \{([^}]*)\}", CSS)
    assert panes, "the two panes lost their rule"
    assert "grid-template-columns: minmax(0, 1fr) minmax(0, 1fr)" in panes.group(1)


def test_one_tool_row_with_one_kebab_holds_every_action() -> None:
    dock = SURFACE[SURFACE.index('id="ocr-dock"') : SURFACE.index('class="ocr-panes"')]
    for control in ("ocr-files", "ocr-zoom", "ocr-view", "ocr-regions", "ocr-reader-menu", "ocr-read-page", "ocr-copy-all", "ocr-to-chat", "ocr-to-note", "ocr-tools-more"):
        assert f'id="{control}"' in dock, f"{control} is not in the one tool row"
    assert SURFACE.count("dock-more") == 1, "a second kebab is back"
    assert "ocr-regions-foot" not in SURFACE, "the second row of actions under the text is back"


def test_every_word_of_the_old_foot_is_still_offered() -> None:
    """Nothing the second bar and its kebab did may be harder to find than one press on the kebab or Save's caret."""
    actions = _js("library-ocr-actions.js")
    for row in ("Read one part of the page", "Edit all the text", "Clean up repeated lines", "Undo my corrections", "Manage readers in Settings",
                "Delete this reading", "Save as a new note", "Save as a document", "Add to an existing note"):
        assert row in actions, f"{row!r} is offered nowhere"


def test_the_picture_mark_and_the_unsure_words_say_what_the_reader_said() -> None:
    link = _js("library-ocr-link.js")
    assert re.search(r"const OCR_SURE = \d+;", link)
    assert 'aria-keyshortcuts="F8"' in SURFACE


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_corrected_word_keeps_its_place_in_the_picture() -> None:
    """The printed words are paired with the text as it now is: one for one, then from both ends inwards round a change."""
    link = _js("library-ocr-link.js")
    tokens = link[link.index("  const tokensOf =") : link.index("  //: Which run of characters")]
    fn = link[link.index("  const maps = new WeakMap();") : link.index("  const textOf =")]
    script = tokens + fn + """
      const words = "The roof is to be replacod before autumn".split(" ").map((text) => ({ text }));
      const pair = (text) => { const link = linkOf({ text, words }); return link.toToken.map((t) => link.tokens[t]?.text ?? null); };
      console.log(JSON.stringify({
        same: pair("The roof is to be replaced before autumn"),
        joined: pair("The roof is to be put back before autumn"),
        cut: pair("The roof is before autumn"),
      }));
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    pairs = json.loads(out.stdout)
    assert pairs["same"] == "The roof is to be replaced before autumn".split()
    assert pairs["joined"][5] == "put" and pairs["joined"][6:] == ["before", "autumn"]
    assert pairs["cut"] == ["The", "roof", "is", None, None, None, "before", "autumn"]


def test_a_failed_save_waits_for_the_server_and_says_so() -> None:
    correct = _js("library-ocr-correct.js")
    assert 'addEventListener("server-back", () => state.failed && flush())' in correct
    pages = _js("library-ocr-pages.js")
    body = pages[pages.index("function ocrSayNotOpened(") :][:900]
    assert "ocrUi.readNote" in body and '"server-back"' in body, "a page that could not open waits for a press after the server is back"


def test_a_saved_readings_link_leads_back_to_where_it_was_read() -> None:
    """The link in a saved note opened the gallery and pointed at nothing (a PDF), or a bare picture in another tab."""
    peek = _js("citation-peek.js")
    body = peek[peek.index("async function openUpload(") :][:1000]
    assert 'await ensureModule("library")' in body, "isImageUrl and mediaHasBeenRead are the library bundle's"
    assert "openOcrWorkspace(row, [], page ? page[1] - 1 : undefined)" in body, "a saved page's link opens that page"
    assert 'if (word === "image") return () => openUpload(id, label);' in peek


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_notes_picture_named_by_its_words_still_opens_beside_its_text() -> None:
    """`![minutes](/media/x.jpg)`: the viewer knows it as "minutes", and offered no way into the workspace."""
    read = _js("lightbox-read.js")
    line = next(one for one in read.splitlines() if "lb.canOpenBeside = " in one)
    script = "const lb = { mediaId: (item) => item.id };" + line + """
      const at = (filename, url, id = 1) => lb.canOpenBeside({ id, filename, getUrl: () => url });
      console.log(JSON.stringify([at("minutes", "/media/x.jpg?token=1"), at("a.png", "blob:x"), at("words", "/media/x.svg"), at("a.png", "/media/a.png", 0), lb.canOpenBeside({ attachmentId: 3, filename: "a.png", getUrl: () => "/files/3" })]));
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout) == [True, True, False, False, True]
    assert "lb.openBeside()" in _js("lightbox-info.js"), "the viewer's text has no button to correct it beside the picture"


def test_a_pasted_picture_is_kept_and_undone_and_words_stay_the_texts() -> None:
    wire = _js("library-ocr-wire.js")
    body = wire[wire.index("async function pasted(") : wire.index("  Object.assign(window")]
    assert 'getData("text/plain")' in body, "pasting words into a section would be taken for a picture"
    assert "pushUploadUndo(" in body and "openOcrWorkspace(row, [])" in body


def test_a_picture_in_a_document_has_the_pictures_own_menu() -> None:
    findings = _js("documents-findings.js")
    assert 'event.target.matches("img")) return false' in findings[findings.index("function docEditorMenuAtPoint(") :][:500]
    assert "See text on the page" in _js("attachment-actions.js")


def test_marks_on_the_paper_do_not_take_the_themes_lightness() -> None:
    """Source text: the sweep measures 5.8:1 light and 5.6:1 dark; the theme's own accent was 1.5:1 on paper in the dark."""
    for colour in ("oklch(from var(--accent-text) min(l, 0.5) c h)", "oklch(from var(--warn) min(l, 0.48) c h)"):
        assert colour in CSS, colour
    box = re.search(r"button\.ocr-box \{([^}]*)\}", CSS)
    assert box and "border: 1px solid currentcolor" in box.group(1)


def test_a_pdf_opens_at_the_page_it_was_left_on() -> None:
    assert "page ?? ocrPageLeft(image)" in _js("library-ocr-workspace.js")
    assert "tessellate.ocr.places" in _js("library-ocr-pages.js")


def test_a_copy_button_waits_for_its_section_where_there_is_no_pointer() -> None:
    """Invisible to the eye and still under the finger, it copied when the end of a line was tapped."""
    touch = CSS[CSS.index("@media (hover: none)") :]
    assert re.search(r"\.ocr-region-copy[^{]*\{[^}]*visibility: hidden", touch)


def test_an_unread_page_keeps_its_number_in_the_files_row(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pages 2 and 4 read: the row's preview called them Page 1 and Page 2."""
    from contextlib import nullcontext
    from types import SimpleNamespace as Row

    from tessellate.api import routes_files_ocr as rf

    rows = [Row(source_id=7, page=1, text="Planting plan"), Row(source_id=7, page=2, text=" "), Row(source_id=7, page=3, text="Letters")]
    monkeypatch.setattr(rf.deps, "get_db", lambda: Row(session=lambda: nullcontext(None)))
    monkeypatch.setattr(rf.page_reads_repo, "for_sources", lambda *_: rows)
    parts = [part.strip() for part in rf._page_read_text_map("upload", [7])[7].split("\f")]
    assert parts == ["", "Planting plan", "", "Letters"]
    preview = _js("library-readings.js")
    assert "if (!pageText) return;" in preview and "Page ${index + 1}" in preview


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_range_that_names_no_page_is_asked_again() -> None:
    """ "9-2, abc" read four pages of five and never said what it had skipped."""
    source = _js("library-ocr-tools.js")
    start = source.index("  function notAPage(")
    body = source[start : source.index("\n  }\n", start) + 5]
    asked = ["1-5", "1, 4-5", "3", "9-2, abc", "2, abc", "0", "6", "2-"]
    out = subprocess.run(["node", "-e", f"{body};console.log(JSON.stringify({json.dumps(asked)}.map((s) => notAPage(s, 5) ?? null)))"],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [None, None, None, "9-2", "abc", "0", "6", "2-"]


def test_reading_again_over_a_correction_can_be_undone_and_says_so() -> None:
    """Source text: the round trip needs a browser. The undo compared the new reading with the page as it was last loaded, so a
    correction typed since was replaced with nothing on the undo stack to bring it back."""
    actions = _js("library-ocr-actions.js")
    assert "if (done.corrected || after !== before[kind].trim()) {" in actions
    assert "Your corrections were replaced." in actions and "performUndoNow()" in actions


def test_a_stopped_read_leaves_a_read_page_as_it_was() -> None:
    """Source text: stopping "Read every page" said "Page 1 hasn't been read" over page 1's own text, and took its boxes."""
    assert "if (!ocrUi.reading.canUse) ocrUi.setAside.add(" in _js("library-ocr-live.js")


def test_back_off_a_link_closes_what_the_link_opened() -> None:
    """Source text: a note's link to a picture is an address of its own over the same tab entry; Back changed it and left the reader up."""
    assert "if (to >= 0 && !delta && routerCloseTopOverlay()) return true;" in _js("router-overlays.js")


def test_the_reader_is_named_by_its_file_and_words_stand_once() -> None:
    """Every file opened under "OCR workspace", a note and a table too, and a text file's words stood twice, side by
    side. The file's name is the title; a file that is words already takes the one pane."""
    head = SURFACE[SURFACE.index('class="dialog-head') : SURFACE.index('id="ocr-dock"')]
    assert re.search(r"<h2[^>]*ocr-headline[^>]*>.*id=\"ocr-file\"", head) and ">OCR workspace" not in head
    pages = _js("library-ocr-pages.js")
    assert 'pictureName(image) || "Read text"' in pages
    assert "ocr-text-view" not in pages + CSS, "the second copy of the words is back"
    assert 'panes.classList.toggle("is-words", text)' in pages
    assert re.search(r"\.ocr-panes\.is-words \{\s*grid-template-columns: minmax\(0, 1fr\);", CSS)
    assert re.search(r"\.is-words > \.ocr-page \{\s*display: none;", CSS)
