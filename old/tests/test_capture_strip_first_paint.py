"""Capture's formatting strip is the shape it ends up in from its first paint.

At 390 the strip drew expanded (two rows, 104px) and then, when the Library
bundle landed and `applyDocToolbarCollapsed` ran, folded to the one-row
collapsed bar (54px): a 50px shift under the reader's thumb, caused by the
fold, the "Formatting" name and the tools group (More, layout, line numbers,
the chevron) all living in that bundle. The collapsed shape is the default
(`docToolbarCollapsed`: collapsed unless the saved choice is "0"), so it is the
markup's, and boot code undoes it for a saved "0". The name is drawn by a
`::before` until the bundle mounts the real one, so the swap moves nothing.
The measurement is `scratchpad/ui-sweeps/capturestrip.js`.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import documents_text, frontend_text

ROOT = Path(__file__).resolve().parents[1]


def _read(*parts: str) -> str:
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


def test_the_capture_strip_is_collapsed_in_the_markup():
    html = _read("frontend", "index.html")
    tag = re.search(r'<div class="([^"]*)" id="note-toolbar"', html)
    assert tag, "the capture strip's opening tag changed shape"
    assert "is-collapsed" in tag.group(1).split()


def test_boot_code_unfolds_it_for_a_saved_expanded_choice():
    boot = frontend_text("notes-list.js")
    body = boot.split("function foldNoteToolbarForFirstPaint() {", 1)[1].split("\n}\n", 1)[0]
    # The same key and the same default as the bundle's own reading.
    key = re.search(r'const DOC_TOOLBAR_COLLAPSED_KEY = "([^"]+)"', documents_text()).group(1)
    assert f'"{key}"' in body
    assert '?? "1") === "1"' in body
    assert 'classList.toggle("is-collapsed"' in body


def test_the_name_is_drawn_until_the_real_one_is_mounted():
    css = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend" / "css").glob("*.css")))
    rule = re.search(r"\.doc-toolbar\.is-collapsed:not\(:has\(\.doc-toolbar-tools\)\)::before\s*\{([^}]*)\}", css)
    assert rule, "no pre-mount name for a collapsed strip"
    assert 'content: "Formatting"' in rule.group(1)


# The folded capture strip opens when its word is pressed (owner 2026-10-10).


def test_the_folded_capture_strip_opens_when_pressed():
    """"The note capture subtab formatting toolbar wont open". Measured: before
    the box was focused the strip held only Source and the drawn word
    "Formatting", a label with nothing to press; a press on the word now
    focuses the box and the strip opens (Bold, Italic, ... 30 tools). The
    press goes through `startNewNote`, the one path that shows Capture before
    focusing (tests/test_note_making.py), so the box is never focused hidden."""
    lst = frontend_text("notes-list.js")
    body = lst[lst.index("function foldNoteToolbarForFirstPaint() {") :][:1500]
    assert 'startNewNote();' in body


def test_the_strip_is_wired_once_the_notes_surface_is_built():
    """Measured 2026-11-12 against the running app: pressing the folded strip did
    nothing (0 `startNewNote` calls, strip still 40px with only Source), because
    `#note-toolbar` is in the Notes surface's template and does not exist when
    notes-list.js loads, so the call at load found no bar and bound nothing. The
    string test above passed over a handler that never ran. It runs on the
    surface's build now."""
    lst = frontend_text("notes-list.js")
    assert "\nfoldNoteToolbarForFirstPaint();\n" not in lst
    assert 'onSurface("notes", foldNoteToolbarForFirstPaint);' in lst


def test_the_folded_strips_view_well_is_the_fingers_44px_not_52():
    """Measured with capturestrip.js at 390 (service worker blocked, the Library
    bundle held 4 s): the strip stood 60px before the bundle and 52px after, an
    8px shift when the tools mounted. The folded strip holds only the
    Live | Source | Read well, whose buttons take the 44px floor in a well that kept
    its 0.25rem padding (44 + 8 = 52, a 60px strip with its own padding). INBOX 568
    gave `#doc-view-seg` the answer below 820: the well is the 44px and its buttons
    that less the padding. The capture strip's well lost its padding since, so its
    buttons are the whole 44px: 36 stood 4px above the strip's other buttons
    (design pass, 2026-12-22)."""
    css = _read("frontend", "css", "07-whiteboard-misc.css")
    # Shared with the document dock's well (one literal height, tests/test_style_scale.py's ratchet).
    # The rule moved from 10-responsive.css in the CSS restructure (#224); the media block that holds it is the one pinned.
    at = css.rindex("@media (max-width: 819.98px) {\n", 0, css.index("#note-toolbar #entry-view-seg {"))
    block = css[at : css.index("\n}\n", at) + 3]
    assert re.search(
        r"#tab-documents #doc-view-seg,\s*(?:#tab-documents #doc-diagram-seg,\s*)?#note-toolbar #entry-view-seg\s*\{\s*height:\s*2\.75rem;", block
    )
    assert re.search(
        r"(?:#tab-documents #doc-view-seg > button|#tab-documents :is\(#doc-view-seg, #doc-diagram-seg\) > button)\s*\{\s*min-height:\s*calc\(2\.75rem - 0\.5rem\);",
        block,
    )
    assert re.search(r"#note-toolbar #entry-view-seg > button\s*\{\s*min-height:\s*var\(--target-min\);", block)


def test_showing_capture_fetches_the_bundle_that_mounts_the_strips_tools():
    # L-ui-modernisation-305: More, line numbers and the fold chevron are
    # mounted by the Library bundle, which was fetched on the box's first
    # focus, so they were absent until the owner clicked in. Showing Capture
    # fetches it, so they are there at rest.
    nav = frontend_text("navigation-tabs.js")
    body = nav.split("function showNotesSection(", 1)[1].split('if (name === "writing-room")', 1)[0]
    assert 'ensureModule("library")' in body
