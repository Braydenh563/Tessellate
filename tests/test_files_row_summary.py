"""The Files row holds more than a row can (UI_MODERNISATION_PLAN Phase 7.5).

Asked for directly, twice:

    "the card format is difficult with files as they can be quite long and
     large, a single image or ocr caption doesnt fit them"

and then, as the item itself: "OCR text for a long document does not fit where
a photo's caption fits; the row needs a summary plus a way to open the reading,
not a clamped paragraph."

The row used to render the whole transcription and clamp it. Measured at 1440
on a three-page reading before this change: the paragraph was sliced mid-glyph
two lines in, under a "Show more" that turned one row into a wall.

The server half is checked here for real. The DOM half is lints, for the same
reason the rest of this suite's frontend checks are, measured once in
Chromium, pinned here so it cannot quietly regress.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

from tessellate.core import deps
from tessellate.core.database import PageRead
from tests._app_js import app_js_text
from tests._app_js import frontend_text
from tests._css_unwrap import unwrap_all

LIBRARY = frontend_text("library.js")
APP = app_js_text()
#: library-lazy.css too: the rule moved there with the Library-only boot rules (L-ui-modernisation-47).
CSS = unwrap_all("\n".join(Path(f"frontend/css/{n}").read_text(encoding="utf-8") for n in ("07-whiteboard-misc.css", "library-lazy.css")))


def _upload_pdf(client) -> int:
    created = client.post(
        "/media/upload",
        files={"file": ("deck.pdf", io.BytesIO(b"%PDF-1.4"), "application/pdf")},
    )
    assert created.status_code == 200, created.text
    return created.json()["id"]


def _store(upload_id: int, page: int, text: str, caption: str = "") -> None:
    with deps.get_db().session() as session:
        session.add(
            PageRead(
                kind="upload", source_id=upload_id, page=page, text=text, caption=caption
            )
        )
        session.commit()


def test_the_gallery_says_how_many_pages_have_been_read(client):
    """The row states "N pages read", and counting pages by splitting the
    joined text would miscount any reading containing a blank line."""
    upload_id = _upload_pdf(client)
    _store(upload_id, 0, "Page one.")
    _store(upload_id, 1, "Page two.\n\nWith a blank line in it.")

    row = next(r for r in client.get("/media").json() if r["id"] == upload_id)
    assert row["pages_read"] == 2


def test_a_page_that_is_only_described_is_not_counted_as_read(client):
    """Phase 7.3 made a description-only page possible. Counting it here would
    tell the row a transcription exists where none does."""
    upload_id = _upload_pdf(client)
    _store(upload_id, 0, "Page one.")
    _store(upload_id, 1, "", caption="A bar chart of the quarterly totals.")

    row = next(r for r in client.get("/media").json() if r["id"] == upload_id)
    assert row["pages_read"] == 1


def test_a_file_nothing_has_read_reports_zero(client):
    upload_id = _upload_pdf(client)
    row = next(r for r in client.get("/media").json() if r["id"] == upload_id)
    assert row["pages_read"] == 0


def test_the_attachment_gallery_carries_it_too(client):
    """Two id spaces, one shape, a note's attached PDF is listed by the same
    grid and needs the same number."""
    created = client.post("/entries", json={"content": "host note"}).json()
    attached = client.post(
        f"/entries/{created['id']}/files",
        files={"file": ("deck.pdf", io.BytesIO(b"%PDF-1.4"), "application/octet-stream")},
    )
    attachment_id = attached.json()["attachments"][-1]["id"]
    with deps.get_db().session() as session:
        session.add(
            PageRead(kind="attachment", source_id=attachment_id, page=0, text="Read.")
        )
        session.commit()

    row = next(
        r for r in client.get("/files/gallery").json() if r["id"] == attachment_id
    )
    assert row["pages_read"] == 1


# --- the row itself (lints) ---------------------------------------------------


def test_a_file_row_shows_a_summary_and_an_image_keeps_its_editable_box():
    """A photo's reading is a line or two and correcting it in place is the
    point; a document's is pages of text with no "page 3" reachable from a
    two-line clamp. Measured in Chromium: the Images tile still renders
    `.library-image-vision-ocr` and no `.library-file-summary`; the Files row
    the reverse.

    Re-pointed, not weakened, when INBOX 56 folded both readings under one
    `<details>`: the split used to key on a ternary
    (`const visionField = image._isImage ? ... : ...`) that no longer exists,
    and an assertion that cannot find its subject passes for the wrong
    reason. The claim is the same one, read off the two branches that now
    fill the disclosure's body."""
    assert "mediaReadingSummary" in LIBRARY
    assert "buildFileReadingSummary" in LIBRARY
    image_branch = LIBRARY.split("if (image._isImage) readingBody.append(")[1].split("\n")[0]
    assert "visionOcrText" in image_branch, "the image branch keeps its own editable box"
    assert "buildFileReadingSummary" not in image_branch
    file_branch = LIBRARY.split("else readingBody.append(")[1].split("\n")[0]
    assert "buildFileReadingSummary" in file_branch
    assert "visionOcrText" not in file_branch


def test_the_summary_states_the_two_numbers_the_item_asked_for():
    summary = LIBRARY.split("function mediaReadingSummary(row)")[1].split("\nfunction ")[0]
    assert "pages_read" in summary
    assert "word${words === 1" in summary


def test_the_summary_line_cannot_grow_past_one_line():
    """The clip is the rule's point, not a side effect, it is what makes this
    exactly one line at every width, the same treatment the filename above it
    already gets."""
    block = CSS.split(".library-file-summary {")[1].split("}")[0]
    assert "white-space: nowrap" in block
    assert "text-overflow: ellipsis" in block
    assert "overflow: hidden" in block


def test_open_reading_opens_the_lightbox_at_the_reading():
    assert "library-file-open-reading" in LIBRARY
    assert "{ focusReading: true }" in LIBRARY
    lightbox = APP.split("function openLightbox(")[1].split("\n// ")[0]
    assert "opts.focusReading" in lightbox
    assert 'reading.closest(".lightbox-part")?.scrollIntoView({ block: "start" })' in lightbox
    assert "lb.infoText;" in lightbox and "reading.focus();" in lightbox
    #: Page 1 of a scan is often a cover, opening "the reading" on a page with
    #: none is the same disappointment as not opening it at all.
    assert "Math.min(...lb.docPagesRead)" in lightbox  # state moved onto `lb` by the lightbox-view carve


def test_every_door_into_the_lightbox_builds_the_same_items():
    """Two copies of that mapping would be two chances for the doors into the
    reading to open subtly different dialogs.

    Three doors, not two, since INBOX 279 took the image card's `<details>`
    off the tile: the tile's own click, the Files row's "Open reading" and the
    picture card's "Text" chip, which opens the same dialog at the same place
    rather than growing a 180px card by 175.6px of transcription.
    """
    assert LIBRARY.count("function libraryLightboxItems(") == 1
    #: The declaration reads `function libraryLightboxItems(images)`, so it
    #: matches the call text too, subtracted rather than matched around, since
    #: a cleverer pattern here would be a lint about a lint.
    assert LIBRARY.count("libraryLightboxItems(images)") - 1 == 3


# --- what the row is for (UI_MODERNISATION_PLAN, "Decided, 2026-09-12") -------


def test_the_rows_facts_are_one_line_rather_than_three_blocks():
    """Reported (INBOX 115): "the files rows in files still needs some ui
    improvement and redesign, and better function", with a screenshot of a
    name, a meta strip, a reading pill and a lot of empty space.

    Measured in Chromium at 1440 before this: the text column is 1218px wide
    and held five full-width blocks, each carrying one short string, so one
    row stood 257px tall. The three muted ones are statements of fact about
    one file at one rank, so they share a line; measured after, 176px.
    """
    assert 'facts.className = "library-file-facts"' in LIBRARY
    assert "facts.append(fileMetaLine(image), strip, usage)" in LIBRARY
    assert "fig.append(img, actions, cap, facts, fields, provenance)" in LIBRARY
    rule = CSS.split(".library-file-facts {")[1].split("}")[0]
    assert "flex-wrap: wrap" in rule, "a narrow window gets the stack back, not a clipped line"
    # The usage row is a *section* of the Images card: a rule above it and
    # rhythm on both sides. On one line that rule is a hairline hanging in
    # the middle of the row.
    # The rule moved to library-lazy.css (L-ui-modernisation-51) in guarded pieces with its shorthands
    # written as longhands: the same declarations, read across every piece.
    neutralised = "".join(re.findall(r"\.library-file-facts > \.library-image-usage \{([^}]*)\}", CSS))
    assert ("border-top: 0" in neutralised or "border-top-width: 0" in neutralised) and (
        "margin: 0" in neutralised or all(f"margin-{side}: 0" in neutralised for side in ("top", "right", "bottom", "left"))
    )


def test_a_file_row_can_hand_over_the_file():
    """The one verb a file list must have and this one did not: nothing in
    the Library could get a file back out of the notebook. Both tables are
    served by routes that already exist and already carry the right filename;
    since §12 S1 the save goes through `downloadFromApi` (a fetch with the
    header, then the app's own save path), which also works in the desktop
    window where a clicked `<a download>` is swallowed."""
    block = LIBRARY.split("const save = document.createElement(\"button\")")[1].split("const menuActions")[0]
    assert "downloadFromApi(" in block
    assert "`/files/${image.id}`" in block and "image.url" in block
    assert '{ button: save, label: "ph:download-simple Save a copy" }' in LIBRARY
