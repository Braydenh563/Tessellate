"""One image control for every surface that shows a note's picture (INBOX 1465).

A picture's width and alignment live in its alt text (`![A river|300|center](url)`,
DOCUMENTS_PLAN decision 8). The Live editor draws and writes them (the note
form, the graph popup, the board card editor, the document editor); the
read-only renderers (a note card, the timeline's note view, a board card's
text, chat) used to draw the raw picture and ignore them, so an image centred
in the graph popup was left-aligned everywhere else. These tests pin the one
module (`image-layout.js`) that parses, draws and writes the options, and the
two places in the boot code that route a note's picture through it.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._js_scope import unwrapped

from tests._app_js import JS_DIR, LAZY_PIECES, app_js_text
from tests._app_js import frontend_text

LAYOUT = unwrapped((JS_DIR / "image-layout.js").read_text(encoding="utf-8"))
#: docImageLive moved to documents-embeds.js (DC13 remainder, doc23-1102).
DOCUMENTS = (JS_DIR / "documents.js").read_text(encoding="utf-8") + "\n" + (JS_DIR / "documents-embeds.js").read_text(encoding="utf-8")
NOTES_LIST = frontend_text("notes-list.js")
TIMELINE_DETAIL = (JS_DIR / "timeline-detail.js").read_text(encoding="utf-8")
APP = (JS_DIR / "app.js").read_text(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]


def test_the_module_is_lazy_and_loads_before_the_document_editor():
    assert "image-layout.js" in LAZY_PIECES
    bundle = re.search(r"library: \[(.*?)\n  \],", APP, re.S).group(1)
    assert bundle.index("/js/image-layout.js") < bundle.index("/js/documents.js")


def test_the_parsers_and_the_control_have_one_home():
    for name in ("imageOptions", "imageAltWith", "imageOptionsFromAlt", "imageApplyOptions", "imageWireEdit"):
        assert re.search(rf"^function {name}\(", LAYOUT, re.M), name
        assert not re.search(rf"^function {name}\(", DOCUMENTS, re.M), f"{name} is defined twice"
    # the old names are gone, not aliased (replace, do not layer)
    assert "docImageOptions" not in app_js_text()
    assert "docWireImageEdit" not in app_js_text()


def test_both_inline_pictures_in_a_note_card_are_handed_to_the_layout():
    # the plain picture and the card's thumbnail, each after it is in the page;
    # a hook, not a helper, because the boot scripts are at their byte budget
    assert NOTES_LIST.count("window.imageLayout?.(img)") == 2
    renderer = NOTES_LIST[NOTES_LIST.index("if (imageUrl !== undefined)") :][:3200]
    assert renderer.index("element.appendChild(img);") < renderer.index("window.imageLayout?.(img)")
    # one builder for both: the class is the only difference
    assert renderer.count('createElement("img")') == 1
    assert 'dismissible ? "attachment-thumb" : "entry-inline-image"' in renderer


def test_the_timeline_note_view_is_editable():
    assert "imageEdit" in TIMELINE_DETAIL


def test_saving_a_layout_writes_the_note_once_and_names_what_changed():
    # the save goes through the notes API like every other edit, replaces the
    # exact markdown it drew, and is one undo step
    save = LAYOUT[LAYOUT.index("async function imageSaveNote(") :][:1800]
    assert "/entries/" in save and "pushEntryPutUndo" in save
    assert "includes(raw)" in save
    # one PUT: the picture is never uploaded or re-read, only the text changes
    assert save.count('method: "PUT"') == 1 and "/media" not in save


def test_the_picture_menu_is_one_function_of_size_and_alignment_rows():
    """L-documents-253: the button on the frame and a right-click open the rows of
    `imagePictureMenuItems`, the one place a row is added."""
    menu = LAYOUT[LAYOUT.index("function imagePictureMenuItems(") :][:2600]
    for label in ("Small", "Medium", "Full width", "Original size", "Left", "Centre", "Right", "Inline", "Wrap text"):
        assert f" {label}\"" in menu, label
    assert LAYOUT.count("imagePictureMenuItems(host, options)") == 2  # the button and the right-click


def test_the_live_editor_hands_the_shared_control_its_own_write():
    live = DOCUMENTS[DOCUMENTS.index("function docImageLive(") :][:3600]  # indented two spaces in the closure (doc23-1102)
    assert "imageWireEdit(frame, options, { write, widest, rightClick: true })" in live
    # the grip or the align button that had the keys keeps them (WCAG 2.4.3)
    assert "held.kind" in live and "controls.align" in live and "controls.grip" in live
    assert "imageAltWith(" in live


def test_the_center_and_right_rules_exist_for_a_picture_read_in_a_card():
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert ".cm-md-figure.cm-md-figure-center > :is(.md-picture, .thumb-wrap)" in css
    assert ".cm-md-figure.cm-md-figure-right > :is(.md-picture, .thumb-wrap)" in css


def test_the_control_exists_before_the_pointer_does():
    """UX review 1031 items 3 to 5: a control added on the first hover alone
    was out of reach of the keyboard and, until a tap, of a finger; and the
    keys were lost after a save or a menu because focus fell to the invisible
    point the menu opens at."""
    # focus anywhere in a card wires its pictures; a touch screen wires at layout
    assert 'document.addEventListener("focusin", imageFocusEdit)' in LAYOUT
    assert "(pointer: coarse)" in LAYOUT
    # the timeline wires its body after both of its draws
    assert TIMELINE_DETAIL.count("imageWireAll(body)") == 2
    # the align menu names its button as the focus's home and anchors at its right edge
    menu = LAYOUT[LAYOUT.index("openMenuAtPoint(") :][:1100]
    assert "box.right - 8, box.bottom + 4, align)" in menu
    # a save puts the keys back on the grip or button that had them
    write = LAYOUT[LAYOUT.index("function imageWirePicture(") :][:1800]
    assert "imageRefocus(" in write and "frame.contains(document.activeElement)" in write


def test_the_picture_control_is_visible_over_a_picture_and_big_enough_to_hit():
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    grip = css[css.index(".cm-md-image-grip {") :][:400]
    # 24px hit area (WCAG 2.5.8) with the 12px drawing on the ::before
    assert "width: 24px" in grip and "height: 24px" in grip
    assert ".cm-md-image-grip::before" in css
    # a ground of its own: a transparent glyph was 1.3:1 over a picture
    align = css[css.index("button.cm-md-image-align.ghost.icon-only") :][:300]
    assert "background: var(--card)" in align and "box-shadow: var(--shadow-sm)" in align
