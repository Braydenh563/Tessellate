"""The quick sketch keeps what is drawn as shapes, not only as pixels (the owner, 2026-12-22: "can the quick sketch
feature be enhanced and redesigned somewhat and expanded a bit??").

`frontend/js/sketch-ink.js` and `sketch-file.js` are the pad's pure half: the shapes on the page (`ops`), what an eraser does to them, a held
stroke tidied into a clean shape, the page saved inside its own PNG so it opens again with its strokes, and the same page
as board items. They touch no canvas until they paint, so node runs it here."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

#: A 1x1 PNG: signature, IHDR, IDAT, IEND.
PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="


def _ink(body: str):
    """Run `body` (statements ending in `return ...`) with `ink` and `shapes` in scope."""
    script = (
        "global.window = {};"
        f"require({json.dumps(str(JS / 'ink-shapes.js'))});"
        f"require({json.dumps(str(JS / 'sketch-ink.js'))});require({json.dumps(str(JS / 'sketch-file.js'))});"
        "const ink = window.SketchParts.ink, shapes = window.InkShapes;"
        "const line = (x1, y1, x2, y2) => ({ t: 'line', c: '#1f2430', w: 4, x1, y1, x2, y2 });"
        f"Promise.resolve((async () => {{ {body} }})()).then((r) => process.stdout.write(JSON.stringify(r)));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def test_a_box_holds_the_whole_mark_its_width_and_an_arrows_head():
    got = _ink("return [ink.box(line(10, 10, 110, 10)), ink.box({ t: 'arrow', c: '#000000', w: 10, x1: 0, y1: 50, x2: 200, y2: 50 })];")
    flat, arrow = got
    assert flat["x"] <= 8 and flat["y"] <= 8 and flat["y"] + flat["h"] >= 12
    assert arrow["y"] < 50 - 15 and arrow["y"] + arrow["h"] > 50 + 15, "the head is wider than the shaft"


def test_rubbing_out_bakes_only_the_marks_it_touched():
    """The erased part must not stay readable inside the saved file, so a touched mark becomes the pixels that are left of
    it; a mark the eraser never met stays a shape that can be moved, opened again and carried to a board."""
    got = _ink(
        "const ops = [line(10, 10, 60, 10), line(400, 400, 460, 400), line(50, 5, 90, 5)];"
        "const seen = [];"
        "const next = ink.collapse(ops, { x: 20, y: 0, w: 10, h: 20 }, (b) => { seen.push(b); return { t: 'pic', ...b, src: 'pixels' }; });"
        "return { kinds: next.map((o) => o.t), kept: next.includes(ops[1]), seen, same: ink.collapse(ops, { x: 800, y: 1, w: 5, h: 5 }, () => 1) === ops };"
    )
    assert got["kinds"] == ["pic", "line"], "the two that overlap became one picture, in their place in the order"
    assert got["kept"] is True and got["same"] is True
    assert got["seen"][0]["x"] <= 8 and got["seen"][0]["x"] + got["seen"][0]["w"] >= 92, "the picture covers both marks whole"


def test_a_mark_wiped_out_whole_leaves_nothing_behind():
    assert _ink("return ink.collapse([line(10, 10, 60, 10)], { x: 0, y: 0, w: 90, h: 40 }, () => null);") == []


def test_moving_and_scaling_keep_a_mark_a_mark():
    got = _ink(
        "const s = { t: 'pencil', c: '#ff0000', w: 4, pts: [[10, 10, 0.5], [20, 30, 0.5]] };"
        "return { moved: ink.fit(s, { x: 0, y: 0, w: 100, h: 100 }, { x: 5, y: -5, w: 100, h: 100 }),"
        " twice: ink.fit(s, { x: 0, y: 0, w: 100, h: 100 }, { x: 0, y: 0, w: 200, h: 200 }), was: s.pts };"
    )
    assert got["moved"]["pts"][0][:2] == [15, 5] and got["moved"]["w"] == 4
    assert got["twice"]["pts"][1][:2] == [40, 60] and got["twice"]["w"] == 8
    assert got["was"][0] == [10, 10, 0.5], "a mark on the page is never changed in place: Undo holds the same object"


@pytest.mark.parametrize(
    ("points", "kind"),
    [
        ("Array.from({ length: 40 }, (_, i) => [20 + i * 5, 100 + Math.sin(i) * 2])", "line"),
        ("Array.from({ length: 60 }, (_, i) => [200 + 80 * Math.cos(i / 59 * 6.283), 200 + 78 * Math.sin(i / 59 * 6.283)])", "ellipse"),
        ("[[0,0],[40,1],[80,0],[120,0],[121,40],[120,80],[80,81],[40,80],[0,80],[1,40],[0,1]].map(([x, y]) => [x + 50, y + 50])", "rect"),
    ],
)
def test_a_held_stroke_is_tidied_into_the_shape_it_was(points, kind):
    got = _ink(f"return ink.tidy({{ t: 'pencil', c: '#00aa00', w: 6, pts: {points} }}, shapes.recognise);")
    assert got["t"] == kind and got["c"] == "#00aa00" and got["w"] == 6
    if kind != "line":
        assert got["m"] == "outline", "a drawn ring is a ring, never filled in"


def test_a_tidied_line_close_to_level_is_level():
    got = _ink("return ink.tidy({ t: 'pencil', c: '#000000', w: 4, pts: Array.from({ length: 30 }, (_, i) => [10 + i * 8, 100 + i * 0.3]) }, shapes.recognise);")
    assert got["y1"] == pytest.approx(got["y2"])


def test_a_scribble_is_left_as_it_was_drawn():
    assert _ink("return ink.tidy({ t: 'pencil', c: '#000000', w: 4, pts: Array.from({ length: 60 }, (_, i) => [50 + (i * 37) % 90, 50 + (i * 53) % 70]) }, shapes.recognise);") is None


# --- the page inside its picture --------------------------------------------------------


def test_the_page_travels_inside_its_png_and_the_png_stays_whole():
    got = _ink(
        f"const png = new Uint8Array(Buffer.from('{PNG}', 'base64'));"
        "const out = ink.writePng(png, 'h\\u00e9llo {}');"
        "const type = String.fromCharCode(...out.slice(-8, -4));"
        "const again = ink.writePng(out, 'second');"
        "return { text: ink.readPng(out), none: ink.readPng(png), grew: out.length > png.length, type,"
        " again: ink.readPng(again), smaller: again.length < out.length + 40, junk: ink.readPng(new Uint8Array([1, 2, 3])) };"
    )
    assert got["text"] == "héllo {}" and got["none"] is None and got["junk"] is None
    assert got["type"] == "IEND" and got["grew"]
    assert got["again"] == "second", "saving a sketch again replaces the page inside it, it does not stack another"


def test_the_added_chunk_has_a_true_checksum():
    """Python's own zlib agrees with the CRC, and the chunk's name says private and not safe to copy: an image editor that
    changes the pixels must drop it, or the picture and the page inside it would disagree."""
    import base64
    import struct
    import zlib

    raw = bytes(_ink(f"return [...ink.writePng(new Uint8Array(Buffer.from('{PNG}', 'base64')), 'page')];"))
    assert raw[:8] == base64.b64decode(PNG)[:8]
    at, names = 8, []
    while at < len(raw):
        size, name = struct.unpack(">I4s", raw[at : at + 8])
        assert zlib.crc32(raw[at + 4 : at + 8 + size]) == struct.unpack(">I", raw[at + 8 + size : at + 12 + size])[0], name
        names.append(name)
        at += 12 + size
    assert names[-2:] == [b"skET", b"IEND"]


def test_a_page_packs_and_unpacks_to_the_same_marks():
    got = _ink(
        "const ops = [line(1, 2, 3, 4), { t: 'text', c: '#1f2430', s: 24, x: 5, y: 6, w: 80, h: 30, text: 'Hi <b>' },"
        " { t: 'pencil', c: '#1f2430', w: 4, pts: [[1.234, 2.345, 0.5], [3, 4, 0.5]] }, { t: 'pic', x: 1, y: 2, w: 3, h: 4, src: 'canvas' }];"
        "const text = ink.pack({ w: 600, h: 960, paper: 'none', pattern: 'dots', under: null, ops }, () => 'data:image/png;base64,AAAA');"
        "const doc = await ink.unpack(text, async (url) => ({ from: url }));"
        "return doc;"
    )
    assert (got["w"], got["h"], got["paper"], got["pattern"]) == (600, 960, "none", "dots")
    assert [o["t"] for o in got["ops"]] == ["line", "text", "pencil", "pic"]
    assert got["ops"][1]["text"] == "Hi <b>" and got["ops"][2]["pts"][0] == [1.2, 2.3, 0.5]
    assert got["ops"][3]["src"] == {"from": "data:image/png;base64,AAAA"}


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "{}",
        '{"v":1,"w":1e9,"h":600,"ops":[]}',
        '{"v":1,"w":960,"h":600,"ops":[{"t":"line","c":"url(x)","w":4,"x1":0,"y1":0,"x2":1,"y2":1}]}',
        '{"v":1,"w":960,"h":600,"ops":[{"t":"pencil","c":"#000000","w":4,"pts":[["a",1]]}]}',
        '{"v":1,"w":960,"h":600,"ops":[{"t":"pic","x":0,"y":0,"w":5,"h":5,"src":"https://example.com/a.png"}]}',
        '{"v":1,"w":960,"h":600,"ops":[{"t":"wormhole"}]}',
    ],
)
def test_a_page_that_is_not_one_of_ours_is_refused_whole(text):
    """The picture came from anywhere: a bad page inside it opens as a flat picture, never half read."""
    assert _ink(f"return ink.unpack({json.dumps(text)}, async () => ({{}}));") is None


# --- the page as board items --------------------------------------------------------------


def test_the_page_becomes_items_the_board_accepts():
    from tessellate.api.wb_model import WhiteboardSketchIn

    got = _ink(
        "const ops = [line(0, 0, 100, 0), { t: 'arrow', c: '#ff0000', w: 4, x1: 0, y1: 0, x2: 90, y2: 40 },"
        " { t: 'rect', c: '#1f2430', f: '#3b82f6', m: 'both', w: 4, x: 10, y: 20, bw: 100, bh: 50 },"
        " { t: 'ellipse', c: '#1f2430', f: '#3b82f6', m: 'fill', w: 4, x: 10, y: 20, bw: 100, bh: 50 },"
        " { t: 'poly', c: '#1f2430', f: '#3b82f6', m: 'outline', w: 4, pts: [[0, 0], [50, 0], [20, 40]] },"
        " { t: 'highlighter', c: '#eab308', w: 16, pts: [[0, 0, 0.5], [50, 5, 0.5], [90, 0, 0.5]] },"
        " { t: 'brush', c: '#1f2430', w: 8, pts: [[0, 0, 0.5], [50, 5, 0.5], [90, 0, 0.5]] },"
        " { t: 'text', c: '#1f2430', s: 24, x: 5, y: 6, w: 80, h: 30, text: 'Hello' },"
        " { t: 'pic', x: 1, y: 2, w: 30, h: 40, src: 'canvas' }];"
        "return ink.boardItems({ w: 960, h: 600, paper: '#ffffff', ops }, { alpha: 0.4 });"
    )
    sketches = [i for i in got if i.get("sketch")]
    assert len(got) == 10 and len({i["key"] for i in got}) == 10, "the paper at the back, then each mark once"
    for item in sketches:
        WhiteboardSketchIn(**item["sketch"])
    first = json.loads(got[0]["sketch"]["data"])
    assert first["fill"] == "#ffffff" and got[0]["sketch"]["z"] < min(i["sketch"]["z"] for i in sketches[1:])
    fills = {json.loads(i["sketch"]["data"])["shape"]: json.loads(i["sketch"]["data"]) for i in sketches[1:]}
    assert fills["rect"]["fill"] == "#3b82f6" and fills["circle"]["noStroke"] is True
    assert fills["custom"].get("fill") in (None, "none")
    assert fills["highlighter"]["opacity"] == 0.4 and fills["arrow"]["endCap"] == "arrow"
    assert next(i for i in got if i.get("object"))["object"]["data"]["content"] == "Hello"
    assert got[-1]["pic"] == "canvas" and got[-1]["object"]["kind"] == "image"


def test_a_see_through_page_puts_no_paper_on_the_board():
    assert _ink("return ink.boardItems({ w: 960, h: 600, paper: 'none', ops: [line(0, 0, 9, 9)] }, { alpha: 0.4 }).length;") == 1
