"""Source text: the wiring from each row to the picker shows only in a browser (ui-sweeps/colourpicks.js drives it).

One way to choose a colour, everywhere (L-ui-modernisation-8501): the places that still offered only fixed swatches
now keep any `#rrggbb` too. A stored key keeps working, and nothing but a key or six hex digits is kept. The server's
validation runs through the app, and the drawing rules run in node.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tessellate.entry.schemas import NOTE_COLOURS
from tests._app_js import JS_DIR, shared_js

#: Never kept by any of them: not a colour, or a colour written so that a stylesheet could be talked into more.
BAD = ["red; x: y", "#ff000", "#ff0000;x", "rgb(1,2,3)", "var(--x)", "javascript:1", "#ggghhh"]


# --- a Quick access tile ----------------------------------------------------------------------------


def test_a_tile_keeps_a_colour_of_its_own(client):
    saved = client.put("/preferences", json={"dashboard_quick_tints": {"a": "#AB12CD", "b": "teal"}})
    assert saved.json()["dashboard_quick_tints"] == {"a": "#ab12cd", "b": "teal"}


@pytest.mark.parametrize("bad", BAD)
def test_a_tile_keeps_nothing_else(client, bad):
    saved = client.put("/preferences", json={"dashboard_quick_tints": {"a": bad}})
    assert saved.json()["dashboard_quick_tints"] == {}


# --- a note's own colour ----------------------------------------------------------------------------


def _note(client, **extra):
    return client.post("/entries", json={"content": "A coloured note", "category": "Ideas", **extra})


def test_a_note_keeps_a_colour_of_its_own_and_its_keys(client):
    made = _note(client, colour="#AB12CD").json()
    assert made["colour"] == "#ab12cd"
    changed = client.put(f"/entries/{made['id']}", json={"colour": NOTE_COLOURS[0]}).json()
    assert changed["colour"] == NOTE_COLOURS[0]
    again = client.put(f"/entries/{made['id']}", json={"colour": "#010203"}).json()
    assert again["colour"] == "#010203"


@pytest.mark.parametrize("bad", BAD)
def test_a_note_refuses_anything_else(client, bad):
    assert _note(client, colour=bad).status_code == 422


# --- a map's branch colours, from one colour --------------------------------------------------------


def _luminance(hex_colour):
    def channel(at):
        value = int(hex_colour[at : at + 2], 16) / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5)


def _ratio(a, b):
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def _map(client):
    made = client.post("/whiteboard/boards", json={"name": "Own scheme", "type": "map", "layout": "tree-right"})
    assert made.status_code == 201, made.text
    return made.json()["id"]


def _themed(client, board, palette):
    saved = client.put(f"/whiteboard/boards/{board}", json={"theme": {"palette": palette}})
    assert saved.status_code == 200, saved.text
    return client.get(f"/whiteboard/boards/{board}/tree").json()


@pytest.mark.parametrize("seed", ["#2f6b4f", "#f2e8d5", "#000000", "#ff0000", "#7f7f7f"])
def test_a_map_draws_a_scheme_made_from_one_colour(client, seed):
    tree = _themed(client, _map(client), seed)
    assert tree["theme"]["palette"] == seed
    colours = tree["palette"]
    assert len(colours) == 8 and len(set(colours)) == 8, colours
    #: Calm's own contract (decision 49): words in white read on a filled topic, and a line shows on the dark board.
    for colour in colours:
        assert _ratio(colour, "#ffffff") >= 4.5 and _ratio(colour, "#1d212e") >= 3, (seed, colour)


def test_a_map_keeps_its_named_palettes_and_refuses_other_words(client):
    board = _map(client)
    assert _themed(client, board, "deep")["theme"]["palette"] == "deep"
    for bad in BAD:
        assert "palette" not in _themed(client, board, bad)["theme"], bad


# --- the companion's skin and hair ------------------------------------------------------------------


def test_the_companion_keeps_a_skin_and_hair_colour_of_your_own(client):
    style = {"skin": "#8fbf7f", "hairtone": "#3355ee"}
    answer = client.put("/preferences", json={"avatar_style": style})
    assert answer.status_code == 200
    kept = client.get("/preferences").json()["avatar_style"]
    assert (kept["skin"], kept["hairtone"]) == ("#8fbf7f", "#3355ee")


@pytest.mark.parametrize("part", ["skin", "hairtone"])
@pytest.mark.parametrize("bad", ["#FFF", "#ff0000;x", "rgb(1,2,3)"])
def test_the_companion_refuses_anything_else(client, part, bad):
    answer = client.put("/preferences", json={"avatar_style": {part: bad}})
    assert answer.status_code == 422


def test_no_other_part_of_a_face_takes_a_colour(client):
    answer = client.put("/preferences", json={"avatar_style": {"hat": "#ff0000"}})
    assert answer.status_code == 422


# --- what is drawn, in node -------------------------------------------------------------------------

_NODE = shutil.which("node")
needs_node = pytest.mark.skipif(not _NODE, reason="needs node")


def _cut(text, start, end):
    at = text.index(start)
    return text[at : text.index(end, at) + len(end)]


def _run(code):
    out = subprocess.run([_NODE, "-e", code], capture_output=True, text=True, timeout=60, check=False)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def _tones():
    """settings.js's contrast arithmetic, `readableTone.both` with it."""
    settings = (JS_DIR / "settings.js").read_text(encoding="utf-8")
    return shared_js() + settings[settings.index("function hexToHsl(") : settings.index("// A user-chosen accent overrides")]


@needs_node
def test_a_colour_of_your_own_is_drawn_as_a_shade_that_shows_in_both_modes():
    colours = ["#f2e8d5", "#101418", "#ffff00", "#7a3fb0", "#ffffff", "#000000"]
    code = _tones() + f"process.stdout.write(JSON.stringify({json.dumps(colours)}.flatMap((c) => [readableTone.both(c), readableTone.both(c, 4.5)])))"
    drawn = _run(code)
    for index, value in enumerate(drawn):
        light, dark = re.fullmatch(r"light-dark\((#[0-9a-f]{6}), (#[0-9a-f]{6})\)", value).groups()
        floor = 4.5 if index % 2 else 3
        assert _ratio(light, "#ffffff") >= floor and _ratio(dark, "#1d212e") >= floor, (colours[index // 2], value)


@needs_node
def test_a_tile_draws_its_own_colour_and_still_its_keys():
    dash = (JS_DIR / "dashboard.js").read_text(encoding="utf-8")
    code = (
        _tones()
        + 'const window = { readableTone }; const CATEGORY_PALETTE = { teal: "#159172" };\n'
        + _cut((JS_DIR / "app-features.js").read_text(encoding="utf-8"), "function quickTintKey(", "\n}\n")
        + _cut(dash, "function quickTintColours(", "\n}\n")
        + 'process.stdout.write(JSON.stringify([quickTintKey("a", 1, { a: "#f2e8d5" }), quickTintKey("a", 1, { a: "#f2e8d5;x" }),'
        + ' quickTintColours("#f2e8d5"), quickTintColours("teal")]));'
    )
    key, junk, own, teal = _run(code)
    assert (key, junk) == ("#f2e8d5", "")
    assert own[0] == "#f2e8d5" and own[1].startswith("light-dark(#") and teal == ["#159172", "#159172"]


@pytest.mark.parametrize(
    ("name", "row"),
    [("quick-access.js", "label: `Highlight for ${link.label}`,"), ("capture-card-more.js", 'label: "Note colour",'), ("library-links.js", 'label: "Highlight colour",')],
)
def test_the_row_offers_any_colour(name, row):
    text = (JS_DIR / name).read_text(encoding="utf-8")
    at = text.rindex(row)
    call = text[at : text.index("onChoose", at)]
    assert "custom: true" in call and 'judge: { kind: "mark", mode: "both" }' in call, name


# --- a bookmark's highlight -------------------------------------------------------------------------


def test_a_bookmark_keeps_a_colour_of_its_own_and_refuses_anything_else(client):
    made = client.post("/bookmarks", json={"url": "https://example.com/a", "title": "A", "color": "#AB12CD"})
    assert made.status_code in (200, 201), made.text
    bid = made.json()["id"]
    assert made.json()["color"] == "#ab12cd"
    for bad in ["#ff000", "red; x: y", "rgb(1,2,3)"]:
        answer = client.put(f"/bookmarks/{bid}", json={"color": bad})
        assert answer.status_code in (400, 422), bad
    answer = client.put(f"/bookmarks/{bid}", json={"color": "teal"})
    assert answer.json()["color"] == "teal"


# --- a run of words in a board's text box ------------------------------------------------------------


def test_a_run_takes_six_digits_of_its_own_and_still_refuses_the_rest():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    docs = (JS_DIR / "documents-wiring.js").read_text(encoding="utf-8")
    names = re.search(r"const MD_COLOURS = \[.*?\];", docs, re.S).group(0)
    parse = docs[docs.index("function mdRunParse(") : docs.index("\n  }\n", docs.index("function mdRunParse(")) + 4]
    script = names + "const MD_RUN_FONTS={};" + parse + 'console.log(JSON.stringify([mdRunParse("ink=ff0000 hl=0a1b2c"), mdRunParse("ink=teal hl=red;x")]))'
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(out.stdout) == [{"ink": "ff0000", "hl": "0a1b2c"}, {}]


# --- the laser pointer -------------------------------------------------------------------------------


def test_the_laser_takes_any_colour_and_the_slides_leave_an_open_picker_its_keys():
    present = (JS_DIR / "whiteboard-present.js").read_text(encoding="utf-8")
    assert "hexRgb.six(saved.colour)" in present and "wbLaser.own()" in present
    #: The presentation's capture listener took Tab, Enter and Escape from the picker, so Escape ended the slides.
    keys = present[present.index('window.addEventListener("keydown"') :]
    assert keys.index('event.target.closest?.(".value-field, .action-menu")) return;') < keys.index('if (event.key === "Tab")')


def test_a_map_offers_a_scheme_made_from_one_colour():
    dialogs = (JS_DIR / "whiteboard-map-dialogs.js").read_text(encoding="utf-8")
    assert 'field.key === "palette" ? [wbMapThemeDialog.ownScheme(own)]' in dialogs and '"Your own"' in dialogs
    assert "wbMapSetTheme({ palette: picked })" in dialogs


# --- the companion's skin and hair --------------------------------------------------------------------


def test_your_look_takes_a_skin_and_a_hair_colour_of_its_own():
    read = lambda name: (JS_DIR / name).read_text(encoding="utf-8")  # noqa: E731
    assert "custom: true" in read("companion-settings.js")
    assert "tonal && hexRgb.six(value)" in read("avatars.js")
    assert "nameMarkTone(own.skin" in read("avatars-costumes.js") and "nameMarkTone(own.hairtone" in read("avatars-costumes.js")
    assert "nmSkinFor(style.skin" in read("avatars-draw.js")
    assert "nmOwnTone(style.hairTone" in read("avatars-draw-body.js")


def test_a_synced_note_colour_follows_the_rule_a_save_does():
    from tessellate.entry.sync_segments import _colour

    sent = ["teal", "#AB12cd", "red; x: y", "#ff00", 7, None]
    assert [_colour(value) for value in sent] == ["teal", "#ab12cd", None, None, None, None]
