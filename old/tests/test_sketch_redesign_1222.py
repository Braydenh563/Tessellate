"""Source text: the few wirings read here (one add button, one panel recipe, the
order on a phone) are about there being one of a thing; the rest runs.

The quick sketch, redesigned (the owner, 2026-12-22: "can new custom colours
be better shown in the quick sketck?? can the quick sketch feature be enhanced
and redesigned somewhat and expanded a bit??").

Measured before, in the running app: one custom colour was a lone larger circle
afloat between the palette's rows, a dropper and a bare plus both looked like
the way to add one, sixteen controls were under 32px, and the page had 55.8% of
the dialog at 1940 by 1180, 57.6 at 1440 by 900, 50.9 at 1024 by 768 and 22.7
on a phone. After: 76.9, 63.0, 60.7 and 61.6, and no control under 32px (44 on
a finger). `scratchpad/ui-sweeps/sketch620.js` holds those numbers in a
browser; the arithmetic behind the colours, the page and the selection is run
here under node, and the few wirings a browser is not needed for are read.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
PAD = (JS / "sketch-pad.js").read_text(encoding="utf-8")
COLOUR = (JS / "sketch-colour.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "sketch-pad.css").read_text(encoding="utf-8")

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _run(body: str):
    files = ["sketch-ink.js", "sketch-colour.js", "sketch-page.js", "sketch-select.js"]
    script = (
        "global.window = {}; global.document = {};"
        + "".join(f"require({json.dumps(str(JS / name))});" for name in files)
        + "const { tint, pages, grip } = window.SketchParts;"
        + f"process.stdout.write(JSON.stringify((() => {{ {body} }})()));"
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout)


# --- colours of your own ------------------------------------------------------------------


@needs_node
def test_a_new_colour_goes_first_and_moves_no_more_than_it_must():
    got = _run(
        "const none = tint.restored([]);"
        "const one = tint.placed(none, '#111111'), two = tint.placed(one, '#222222');"
        "const holed = [...two]; holed[0] = null;"
        "return { size: none.length, two: two.slice(0, 3), filled: tint.placed(holed, '#333333').slice(0, 3),"
        " full: tint.placed(['1','2','3','4','5','6','7','8'], 'new') };"
    )
    assert got["size"] == 8
    assert got["two"] == ["#222222", "#111111", None]
    assert got["filled"] == ["#333333", "#111111", None], "a removed colour's empty place is filled, the rest stay"
    assert got["full"] == ["new", "1", "2", "3", "4", "5", "6", "7"], "the oldest gives way"


@needs_node
def test_colours_kept_by_the_older_pad_are_still_there():
    """The older version kept a plain list of up to twelve under the same key."""
    got = _run("return [tint.restored(['#12AB9F', '884422', 'nonsense', null]), tint.restored(null).length, tint.restored(Array(12).fill('#123456')).length];")
    assert got[0] == ["#12ab9f", "#884422"] + [None] * 6
    assert got[1:] == [8, 8]


@needs_node
@pytest.mark.parametrize("colour", ["#000000", "#ffffff", "#ef4444", "#12ab9f", "#7f7f80", "#0000ff", "#fde047"])
def test_the_picker_gives_back_the_colour_it_was_given(colour):
    assert _run(f"return tint.fromHsv(tint.toHsv('{colour}'));") == colour


@needs_node
def test_a_hex_is_read_as_people_type_it():
    got = _run("return ['#1F2430', '1f2430', ' #abc ', 'abc', '#12', 'red', '', undefined].map(tint.read);")
    assert got == ["#1f2430", "#1f2430", "#aabbcc", "#aabbcc", None, None, None, None]


def test_a_colour_of_yours_is_the_palettes_twin():
    """One `swatch` draws both, in places of one size."""
    assert COLOUR.count('class: "sp-swatch"') == 1
    assert "PALETTE.map(([colour, name]) => swatch(colour, name))" in COLOUR
    assert '"aria-labelledby": "sp-yours-name"' in COLOUR
    sizes = re.findall(r"(?m)^\.sp-(?:root \.sp-swatch|place) \{([^}]*)\}", CSS)
    assert len(sizes) == 2 and all("width: var(--control-h);" in rule and "height: var(--control-h);" in rule for rule in sizes)


def test_the_chosen_colour_is_told_by_more_than_its_hue():
    assert '"aria-pressed", String(on)' in COLOUR and 'icon("check")' in COLOUR
    assert re.search(r"\.sp-swatch\.active > \.sp-dot \{\s*outline: 2px solid var\(--accent\);", CSS)
    assert '{ ink: "Ink", fill: "Fill" }' in COLOUR, "the two wells say which is which"


# --- the page ---------------------------------------------------------------------------------


@needs_node
def test_a_picture_opens_on_the_page_nearest_its_shape():
    got = _run("return [[1600, 1000], [1000, 1600], [500, 510], [2400, 1000]].map(([w, h]) => pages.sizeFor(w, h).id);")
    assert got == ["landscape", "portrait", "square", "wide"]


@needs_node
def test_a_new_page_size_keeps_the_drawing_whole():
    got = _run(
        "const doc = (x, y) => ({ w: 960, h: 600, ops: [{ t: 'rect', c: '#000000', f: '#000000', m: 'outline', w: 4, x, y, bw: 100, bh: 60 }] });"
        "const near = pages.resized(doc(430, 270), 600, 960).ops[0], far = pages.resized(doc(10, 10), 600, 960).ops[0];"
        "return { near, far };"
    )
    assert (got["near"]["x"], got["near"]["y"], got["near"]["bw"]) == (250, 450, 100), "about the middle, at its own size, when it fits"
    assert got["far"]["bw"] < 100 and got["far"]["x"] >= 0, "smaller only when it would be cut"


# --- what is taken hold of ------------------------------------------------------------------------


@needs_node
def test_a_corner_keeps_the_shape_and_never_turns_it_inside_out():
    box = "{ x: 100, y: 100, w: 200, h: 100 }"
    got = _run(f"const b = {box}; return [grip.pulled(b, 2, 500, 200), grip.pulled(b, 0, 200, 150), grip.pulled(b, 2, 160, 180, true), grip.pulled(b, 2, 0, 0)];")
    assert got[0] == {"x": 100, "y": 100, "w": 400, "h": 200}
    assert got[1] == {"x": 200, "y": 150, "w": 100, "h": 50}
    assert got[2] == {"x": 100, "y": 100, "w": 60, "h": 80}, "Shift lets the two sides go their own way"
    assert got[3]["w"] == 8 and got[3]["h"] == 4


# --- the strip, the panels and the phone ------------------------------------------------------------------


def test_no_control_is_smaller_than_its_floor():
    """One size for every control, 32px, or the app's touch floor when that is
    more: the icon buttons, the word buttons, the wells, the colours."""
    assert re.search(r"--control-h: max\(var\(--control-h-lg\), var\(--target-min\)\);", CSS)
    for selector in (r"\.sp-root \.sp-btn", r"\.sp-root \.sp-word-btn", r"\.sp-root \.sp-well", r"\.sp-root \.sp-swatch", r"\.sp-root \.sp-caption", r"\.sp-size"):
        rule = re.search(rf"(?m)^{selector} \{{([^}}]*)\}}", CSS)
        assert rule and "height: var(--control-h);" in rule.group(1), selector


def test_the_three_panels_are_one_recipe():
    """`pop` opens, places and closes them all; none draws its own surface."""
    assert PAD.count("const pop = {") == 1
    surfaces = re.findall(r"(?m)^\.sp-pop \{[^}]*box-shadow: var\(--shadow-md\);[^}]*\}", CSS)
    assert len(surfaces) == 1
    for name in ("sp-picker", "sp-style"):
        rule = re.search(rf"(?m)^\.{name} \{{([^}}]*)\}}", CSS)
        assert not rule or "box-shadow" not in rule.group(1), name


def test_a_phone_has_the_tools_under_the_page():
    """The nodes move and not just their picture, so Tab goes as the eye does."""
    body = PAD[PAD.index("function arrange()") :][:1800]
    assert "head.after(body)" in body and "body.after(rail, bar, foot)" in body


def test_a_stroke_is_never_fitted_out_from_under_the_pen():
    """The app's resize grip joins the dialog on its first press, and the 26px
    it took fitted the page again under the first stroke, which bent."""
    assert re.search(r"if \(S\.drag\) S\.refit = true;", PAD)
    assert "#sketch-card > button.panel-grip" in CSS


def test_a_saved_sketch_opens_again_from_its_note():
    """Save keeps the page inside the picture, the picture in the note offers Quick sketch, and the new picture takes the
    old one's place as one undo step (`imageSaveNote`). The picture alone is what Download and Copy give."""
    host = (JS / "sketch-host.js").read_text(encoding="utf-8")
    layout = (JS / "image-layout.js").read_text(encoding="utf-8")
    assert "S.host.save(await keptBlob()" in PAD and PAD.count("keptBlob()") == 2
    kept = PAD[PAD.index("async function keptBlob()") :][:500]
    assert "ink.shown(S.doc" in kept, "what the ink hides is taken out before the page is kept"
    assert "ink.readPng(" in PAD[PAD.index("async function openPicture(") :][:300]
    assert "ph:pencil-simple Draw on this picture" in layout and "SketchParts.inNote(put)" in layout
    assert "imageSaveNote(img, target.id, { src: url })" in layout
    assert "captionHint: null" in host[host.index("parts.inNote") :][:400], "the picture has its caption already"


def test_a_notes_picture_controls_do_not_wait_for_the_library():
    """The controls were in the Library's bundle, which loads on the way to the Library: a note's picture had neither its
    size menu nor Draw until then."""
    entries = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    assert 'notePicture: ["/css/image-edit-lazy.css", "/js/image-layout.js"]' in entries
    assert 'warmOnFirst(type, "li[data-id], [data-image-edit]", "notePicture")' in entries


def test_the_zoom_is_the_apps_number_field() -> None:
    #: The owner, 2026-12-22: "cant type a number or select from more zoom numbers on the zoom controls in the quick sketch".
    pad = (Path(__file__).resolve().parents[1] / "frontend/js/sketch-pad.js").read_text(encoding="utf-8")
    field = pad[pad.index("function zoomField()") :][:700]
    assert "valueField(S.el.zoom" in field and "ZOOMS.map" in field and "run: fit" in field
    assert "S.zoomField = null" in pad[pad.index("function build(root)") :], "a pad built again gets a field of its own"
