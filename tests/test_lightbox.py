"""The image viewer's layout (§ lightbox).

Reported with two screenshots after the first version of the info panel
shipped:

    "the lightbox arrow icons in are not centred, same with the caption and
     ocr text at the bottom. is the lightbox scrollable?? maybe it can have
     the image information and other info about it below the image with the
     caption and ocr text??"

All three were the same cause. `.lightbox` was a fixed, non-scrolling box with
`place-content: center`, which centres a column and then clips whatever does
not fit: at both ends. Adding a caption panel made the column taller than the
viewport, so the panel was cut off with no way to scroll to it, and the arrows
(`position: fixed; top: 50%`) were centred on the viewport rather than on an
image that was no longer in the middle of it.

These are lints: nothing here renders a page. They pin the structure that
makes the geometry correct without measuring, so it cannot silently regress
the way the JS-measured version did.
"""

from __future__ import annotations

import re

from pathlib import Path
from tests._app_js import app_js_text, frontend_text

JS = app_js_text()
CSS = Path("frontend/css/lightbox-lazy.css").read_text(encoding="utf-8") + Path("frontend/css/02-chat-graph.css").read_text(encoding="utf-8")
LIGHTBOX = frontend_text("lightbox-view.js")


def test_the_arrows_share_a_positioned_box_with_the_image():
    """This is what makes "centred on the image" true by construction. Two
    earlier versions computed it, `top: 50%` of the viewport, then a measured
    `getBoundingClientRect` written back on every `show()`, and both were
    wrong the moment anything else in the dialog had height."""
    assert "lightbox-stage" in LIGHTBOX
    assert "lb.stage.append(lb.img, lb.broken);" in LIGHTBOX
    stage = CSS.split("\n.lightbox-stage {")[1].split("}")[0]
    assert "position: relative" in stage
    nav = CSS.split("\n.lightbox-nav {")[1].split("}")[0]
    assert "position: absolute" in nav
    assert "top: 50%" in nav and "translateY(-50%)" in nav


def test_the_picture_never_goes_under_an_arrow():
    """The owner, 2026-09-24: "the image clashes with the side left and right
    arrow buttons". `scratchpad/ui-sweeps/lightboxfit.js` measured 976px2 of
    a wide picture under each arrow at Fit at 1440, and a zoomed one under
    them at every width. The box the stage fills gives the arrows a lane each
    side whenever there are arrows, and the picture is capped by the stage."""
    assert 'stageWrap.classList.toggle("lightbox-paged", lb.items.length > 1)' in LIGHTBOX
    rule = re.search(r"\n\.lightbox-stage-wrap\.lightbox-paged \{([^}]*)\}", CSS)
    assert rule and "padding-inline: calc(var(--space-4) + var(--control-h-touch) + var(--space-4))" in rule.group(1)
    capped = re.search(r"\n\.lightbox-stage > img,\s*\.lightbox-stage > \.lightbox-doc,\s*\.lightbox-stage > \.lightbox-player \{([^}]*)\}", CSS)
    assert capped and "max-width: 100%" in capped.group(1) and "max-height: 100%" in capped.group(1)


def test_the_details_are_a_panel_beside_the_stage():
    """The card under the picture is gone: it was a dark box in both themes,
    383, 768 or 314px wide by its words, and it moved the picture up by its
    own height. The panel is a grid area of one width, so the stage (and the
    picture fitted to it) is what is left, and nothing covers the file."""
    grid = CSS.split("\n.lightbox {")[1].split("}")[0]
    for row in ('"bar bar" auto', '"stage info" minmax(0, 1fr)', '"foot foot" auto'):
        assert row in grid, row
    info = CSS.split("\n.lightbox-info {")[1].split("}")[0]
    assert "grid-area: info" in info and "width: clamp(" in info
    assert re.search(r'@media \(max-width: 599\.98px\) \{\s*\.lightbox \{\s*grid-template:\s*"bar" auto\s*"stage" minmax\(0, 1fr\)\s+"info" auto', CSS), "a sheet under the stage on a phone"


def test_nothing_measures_the_image_to_place_the_arrows():
    """The measured version had to be re-run on every image change and every
    resize, and was one forgotten call away from being wrong again."""
    # In code, not in the comment explaining why it went.
    code = "\n".join(
        line for line in LIGHTBOX.splitlines() if not line.strip().startswith("//")
    )
    assert "positionNav" not in code
    assert 'addEventListener("resize"' not in code


def test_nothing_the_viewer_shows_is_out_of_reach():
    """"is the lightbox scrollable??": a column taller than the viewport
    simply lost its ends. The viewer is a frame of the window's own height
    now; what can be longer than its part (the details, a document, a zoomed
    page) scrolls inside it."""
    for selector in ("\n.lightbox-info {", "\n.lightbox-stage {", "\n.lightbox-doc {"):
        block = CSS.split(selector)[1].split("}")[0]
        assert re.search(r"overflow(-y)?: auto", block), selector
    assert "minmax(0, 1fr)" in CSS.split("\n.lightbox {")[1].split("}")[0], "the stage row takes what is left, never more"


def test_a_short_window_shrinks_the_picture_and_the_filmstrip_covers_nothing():
    """WORLD_CLASS 423 (e): at 125 and 150% zoom (960x600, 1280x720) the
    filmstrip, fixed to the bottom, drew over the caption line. No part of
    the viewer is placed over another now: the foot is a grid row, and the
    picture's cap is the stage's own height, not a guess in `vh`."""
    foot = CSS.split("\n.lightbox-bottom {")[1].split("}")[0]
    assert "grid-area: foot" in foot and "position" not in foot
    assert not re.search(r"max-height: [^;]*vh", CSS.split("/* --- the stage")[1].split("/* --- the details")[0])


def test_the_panel_says_which_picture_this_is():
    """"maybe it can have the image information and other info about it below
    the image with the caption and ocr text??", size, when it arrived, what
    it is called."""
    assert "lightbox-facts" in LIGHTBOX
    assert "naturalWidth" in LIGHTBOX, "dimensions come from the decoded image"
    assert "item.addedAt" in LIGHTBOX


def test_the_upload_list_carries_the_date_the_panel_shows():
    """The one fact of that kind the browser cannot work out for itself."""
    routes = Path("src/tessellate/api/routes_files.py").read_text(encoding="utf-8")
    assert "created_at: str = \"\"" in routes
    assert "created_at=u.created_at.isoformat()" in routes
    library = frontend_text("library.js")
    assert "addedAt: i.created_at" in library


def test_the_viewer_is_readable_over_whatever_is_behind_it():
    """At 0.45 the Library grid showed straight through a paragraph of
    transcribed text, and through the scrim its captions still read beside
    the picture. The whole viewer stands on the app's opaque ground."""
    block = CSS.split("\n.lightbox {")[1].split("}")[0]
    assert "background: color-mix(in srgb, var(--modal-bg-opaque) 94%, black)" in block and "transparent" not in block
    for selector in ("\n.lightbox-info {", "\n.lightbox-doc {", "\n.lightbox .lightbox-topbar,\n.lightbox .lightbox-bottom {"):
        assert "background: var(--modal-bg-opaque)" in CSS.split(selector)[1].split("}")[0], selector


def test_every_other_caller_still_passes_only_what_it_always_did():
    """`caption`, `text`, `byline` and `addedAt` are optional. A caller that
    passes `{filename, getUrl}` must get exactly the dialog it got before."""
    assert "item.caption || \"\"" in LIGHTBOX
    assert "item.text || \"\"" in LIGHTBOX
    for other in ("frontend/js/graph.js", "frontend/js/dashboard.js"):
        source = Path(other).read_text(encoding="utf-8")
        if "openLightbox(" in source:
            assert "getUrl" in source


# --- a document, shown like a document (UI_MODERNISATION_PLAN Phase 7.1) ------
#
# Reported: "the lightbox needs improving for file and pdf previews, no
# sections or info are below it really compared to the images." An image got
# facts, caption, reading and bylines; a PDF got the pages and nothing else.
#
# These are lints for the same reason the rest of this file is: the geometry
# and the wiring were measured once in Chromium (page chips render, the stepper
# steps, the workspace opens at the page named in the readout), and a lint is
# what stops the wiring being quietly removed between sessions.


def test_the_document_block_reuses_the_image_panel():
    """"Reuse the image block's DOM builders; do not write a second block."

    The page chips and the facts line live in `.lightbox-info`, the same
    panel, the same `renderInfo`. A second panel for documents would be two
    places to keep in step, which is the shape this plan is subtracting."""
    assert "lightbox-pages" in LIGHTBOX
    # Matched as a call rather than as one line of source. The rule is that
    # the page chips go into the *existing* panel, and that is a fact about
    # which element they are appended to, not about where the formatter put
    # the line breaks: this asserted a single-line `info.append(infoFacts,
    # infoPages,` and broke the moment a second reading's two elements made
    # the argument list long enough to wrap, while the behaviour it protects
    # was untouched.
    appends = re.findall(r"\binfo\.append\(([^)]*)\)", LIGHTBOX, re.S)
    assert len(appends) == 1, (
        f"the info panel is filled by {len(appends)} append calls; one panel "
        "means one place that fills it"
    )
    arguments = appends[0]
    #: The chips are a titled section (`pages.part`) of that panel, not loose in it.
    assert 'infoPart("Pages")' in LIGHTBOX and "pages.part.append(lb.infoPages)" in LIGHTBOX
    assert arguments.index("infoFacts") < arguments.index("pages.part") < arguments.index("reading.part"), (
        "the facts come before the page chips, and the text last"
    )
    # One renderer for the facts line, called from the document path too.
    assert "renderInfo(item, true);" in LIGHTBOX


def test_a_document_says_how_many_pages_and_how_many_are_read():
    assert "docPageCount" in LIGHTBOX
    assert "docPagesRead" in LIGHTBOX
    assert "page-reads" in LIGHTBOX, "read pages come from the PageRead store"


def test_the_stepper_and_the_chips_are_cleared_between_files():
    """A photograph must not inherit the previous file's page count: the
    "page 4 of 9" on an image bug this reset exists to prevent."""
    assert "resetDocPages()" in LIGHTBOX
    assert LIGHTBOX.count("resetDocPages()") >= 2, (
        "reset on both the document path and the image path"
    )


def test_the_workspace_opens_at_the_page_on_screen():
    """Phase 7.1's "a way into the OCR Workspace at that page"."""
    assert "const atPage = lb.docPageCount ? lb.docPage : 0;" in LIGHTBOX
    assert "window.openOcrWorkspace(target, [], atPage);" in LIGHTBOX
    library = frontend_text("library.js")
    # No page given opens a PDF where it was left (2026-12-22); the viewer always gives one.
    assert "function openOcrWorkspace(image, images, page)" in library
    assert "page ?? ocrPageLeft(image)" in library
    assert "ocrLoadPage(image, startPage)" in library


def test_the_lightbox_leaves_before_the_workspace_arrives():
    """Reported: "when I open a pdf file in the lighbox and press the read text
    with ai, it opens the ocr workspace but behind the lightbox so the lightbox
    needs to close when the workspace opens."

    `.lightbox` is z-index 1020 (raised there to clear the CSS full-screen
    graph) and the workspace is a `.modal-overlay` at 1010, so it opened
    underneath and every click landed on the lightbox's dismiss backdrop:
    reproduced in Chromium, where a hit test on the workspace's own first button
    returned `.lightbox-stage`.

    The close has to come before the call and the target has to be read into a
    local first, since `close()` empties the lightbox's state. Ordering is what
    this guards, because both lines on their own look correct.
    """
    body = LIGHTBOX[LIGHTBOX.index("lb.readWithAi = () => {") :]
    body = body[: body.index("window.openOcrWorkspace(target, [], atPage);")]
    assert "const target = lb.lightboxOcrTarget;" in body, (
        "the target is read after the dismiss, which has already cleared it"
    )
    assert body.rindex("lb.close();") > body.rindex("const atPage"), (
        "the lightbox is still up when the workspace opens, which is the report"
    )


def test_the_workspace_target_carries_the_url_its_pages_are_served_from():
    """Measured against the running app: a `/media/` target built with only an
    id asked for `/media/pdf-page//0` and got a 404, so "open the reader here"
    opened an empty stage."""
    assert "url: `/media/${name}`" in LIGHTBOX


# The lightbox row is one height (owner 2026-10-10).
ROOT = Path(__file__).resolve().parents[1]


def test_the_lightbox_row_is_one_height():
    """"These elements in the lightbox aren't the same height" (Copy text,
    Save, Find in document). Measured at 1440 on a PDF: Save 32, Find 28, the
    ⋯ 28; after, all 32 (44 under touch, as before)."""
    css = (ROOT / "frontend" / "css" / "lightbox-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index(".lightbox .lightbox-find {") :]
    assert "height: max(2rem, var(--target-min));" in rule[: rule.index("\n}")]
    top = css.split(".lightbox .lightbox-topbar,\n.lightbox .lightbox-dock {")[1].split("}")[0]
    assert "--control-h: max(2rem, var(--control-h-dense))" in top


def test_a_picture_after_a_pdf_zooms_the_picture():
    """Found with the C30 redesign: the image path hid the document but left
    its page column showing inside it, so `zoomTarget()` still answered the
    page column and a picture paged to from a PDF zoomed the PDF."""
    image_path = LIGHTBOX[LIGHTBOX.index('    lb.doc.classList.add("hidden");\n    //: The page column too') :][:400]
    assert 'lb.pdfPages.classList.add("hidden");' in image_path


def test_the_viewer_keys_leave_typing_alone():
    """The find box and the file editor are inside the dialog: an arrow or a
    plus typed there is text, not a page turn or a zoom."""
    keys = LIGHTBOX[LIGHTBOX.index("const onKey = (e) =>") :][:1600]
    assert "typing(e.target)" in keys
    for key in ('"+"', '"-"', '"0"', '"1"', '"r"', '"i"', '"ArrowLeft"', '"Escape"'):
        assert key in keys, key


def test_actual_size_shows_pressed_when_the_picture_is_already_there():
    """Owner 2026-10-19: "is that ratio button meant to do anything when I click
    it in the lightbox? rn it doesnt". A picture smaller than the window fits at
    1:1, so the button changes nothing; it now reads pressed at actual size,
    as Back to fit does at fit, and the dock's pressed style shows it."""
    assert 'lb.actualBtn.setAttribute("aria-pressed", String(Math.abs(lb.zoom - lb.actualZoom()) < 0.01));' in LIGHTBOX
    assert '.lightbox .lightbox-dock button[aria-pressed="true"]' in CSS


def test_escape_closing_the_viewer_marks_the_event_spent_for_the_full_screen_handler():
    """L-graph-13: the viewer closes in the capture phase, so by the bubble the
    graph's own Escape handler saw no overlay and left full screen too."""
    onkey = JS[JS.index("const onKey = (e) => {") :][:900]
    assert "e.overlaySpent = true" in onkey
    wiring = frontend_text("js/wiring.js")
    assert "event.overlaySpent" in wiring[wiring.index("Escape leaves full screen") :][:900]
