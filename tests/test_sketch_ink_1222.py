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


#: A canvas stand-in that keeps only which pixels hold paint: enough for the rules that read pixels, which are about
#: which marks change, not how they look (scratchpad/ui-sweeps/sketch620.js measures that in the browser).
CANVAS = """
function canvas(width, height) {
  const px = new Uint8Array(width * height);
  const self = { width, height, px };
  let t = [1, 0, 0]; let path = []; let mode = 'source-over'; let kept = [];
  const at = (x, y) => [x * t[0] + t[1], y * t[0] + t[2]];
  const put = (x1, y1, x2, y2, v) => { for (let y = Math.max(0, Math.floor(y1)); y < Math.min(height, Math.ceil(y2)); y++) for (let x = Math.max(0, Math.floor(x1)); x < Math.min(width, Math.ceil(x2)); x++) px[y * width + x] = v; };
  const box = (x, y, w, h, v) => { const [a, b] = at(x, y); const [c, d] = at(x + w, y + h); put(a, b, c, d, v); };
  const ctx = {
    canvas: self, lineWidth: 1, setTransform(a, _b, _c, _d, e, f) { t = [a, e, f]; }, save() { kept.push(mode); }, restore() { mode = kept.pop(); },
    set globalCompositeOperation(v) { mode = v; }, beginPath() { path = []; }, moveTo(x, y) { path.push([x, y]); }, lineTo(x, y) { path.push([x, y]); }, closePath() {}, fill() {},
    stroke() { const r = ctx.lineWidth / 2; for (let i = 0; i < path.length; i++) { const [a, b] = [path[Math.max(0, i - 1)], path[i]]; const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1])) || 1; for (let k = 0; k <= n; k++) { const x = a[0] + (b[0] - a[0]) * k / n; const y = a[1] + (b[1] - a[1]) * k / n; box(x - r, y - r, 2 * r, 2 * r, mode === 'destination-out' ? 0 : 255); } } },
    clearRect(x, y, w, h) { box(x, y, w, h, 0); },
    fillRect(x, y, w, h) { if (mode !== 'destination-in') return box(x, y, w, h, 255); const was = px.slice(); px.fill(0); const [a, b] = at(x, y); const [c, d] = at(x + w, y + h); for (let j = 0; j < height; j++) for (let i = 0; i < width; i++) if (i >= a && i < c && j >= b && j < d) px[j * width + i] = was[j * width + i]; },
    fillText(text, x, y) { box(x, y, text.length * 12, 20, 255); }, drawImage() {},
    putImageData(img, sx, sy) { for (let j = 0; j < img.height; j++) for (let i = 0; i < img.width; i++) px[(sy + j) * width + sx + i] = img.data[(j * img.width + i) * 4 + 3]; }, getImageData(sx, sy, w, h) { const data = new Uint8ClampedArray(w * h * 4); for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) data[(j * w + i) * 4 + 3] = px[(sy + j) * width + sx + i]; return { data, width: w, height: h }; },
  };
  self.getContext = () => ctx;
  return self;
}
const env = { page: { w: 960, h: 600 }, canvas, highlighter: { alpha: 0.4 } };
"""


def test_rubbing_out_changes_only_the_marks_it_took_paint_from():
    """The erased part must not stay readable inside the saved file, so a rubbed mark becomes the pixels that are left of
    it; a mark the eraser never met stays a mark, one it only passed beside included."""
    got = _ink(
        CANVAS + "const ops = [line(10, 10, 60, 10), line(400, 400, 460, 400), { ...line(10, 20, 60, 70), t: 'highlighter', pts: [[10, 20, 0.5], [60, 20, 0.5]] }];"
        "const next = ink.rub(ops, [[30, 0], [30, 40]], 10, env);"
        "return { kinds: next.map((o) => o.t), kept: next[1] === ops[1], over: next.map((o) => Boolean(o.over)), left: next[0].x,"
        " same: ink.rub(ops, [[800, 5], [820, 5]], 10, env) === ops, beside: ink.rub([line(0, 0, 200, 200)], [[190, 10], [195, 10]], 6, env)[0].t };"
    )
    assert got["kinds"] == ["pic", "line", "pic"] and got["kept"] is True and got["same"] is True
    assert got["over"] == [False, False, True], "a rubbed highlighter still lies over the ink as one"
    assert got["left"] == pytest.approx(8, abs=1)
    assert got["beside"] == "line", "inside the line's box, off its ink"


def test_a_mark_wiped_out_whole_leaves_nothing_behind():
    assert _ink(CANVAS + "return ink.rub([line(10, 10, 60, 10)], [[0, 10], [80, 10]], 30, env);") == []


def test_a_selection_takes_whole_marks_and_cuts_the_ones_it_crosses():
    got = _ink(
        CANVAS + "const ops = [line(20, 20, 40, 20), line(30, 30, 200, 30), line(300, 300, 320, 300)];"
        "const { inside, outside } = ink.split(ops, { x: 10, y: 10, w: 90, h: 40 }, env);"
        "return { inside: inside.map((o) => o.t), whole: inside[0] === ops[0], outside: outside.map((o) => o.t), far: outside[1] === ops[2], right: inside[1].x + inside[1].w, left: outside[0].x };"
    )
    assert got["inside"] == ["line", "pic"] and got["whole"] is True
    assert got["outside"] == ["pic", "line"] and got["far"] is True
    assert got["right"] == pytest.approx(100, abs=1) and got["left"] == pytest.approx(100, abs=1)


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


def test_a_press_takes_hold_of_a_mark_by_its_paint_and_not_its_box():
    got = _ink(
        CANVAS + "const line = { t: 'line', c: '#000000', w: 4, x1: 0, y1: 0, x2: 200, y2: 200 };"
        "return [ink.touches(line, { x: 100, y: 102 }, 5, env), ink.touches(line, { x: 180, y: 20 }, 5, env)];"
    )
    assert got == [True, False]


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


def test_a_saved_page_keeps_nothing_a_person_blacked_out():
    """The page goes into the picture's own file, and the picture goes to other people: what the ink hides must not be
    readable there. A mark hidden whole is left out, words and handwriting partly hidden become the pixels still seen."""
    got = _ink(
        CANVAS + "const thick = (x1, x2) => ({ ...line(x1, 60, x2, 60), w: 60 });"
        "const pencil = { t: 'pencil', c: '#000000', w: 4, pts: [[50, 60, 0.5], [250, 60, 0.5]] };"
        "const text = { t: 'text', c: '#000000', s: 24, x: 50, y: 50, w: 100, h: 30, text: 'pin 1234' };"
        "env.getStroke = null;"
        "const kinds = (...ops) => ink.shown({ w: 960, h: 600, ops, under: null }, env).ops.map((o) => o.t);"
        "return { gone: kinds(line(50, 60, 90, 60), thick(20, 200)), words: kinds(text, thick(130, 300)), blacked: kinds(text, thick(20, 300)),"
        " struck: kinds(text, line(40, 60, 200, 60)), beside: kinds(text, thick(400, 500)), crossed: kinds(line(50, 60, 250, 60), line(150, 0, 150, 90)) };"
    )
    assert got == {
        "gone": ["line"], "words": ["pic", "line"], "blacked": ["line"],
        "struck": ["text", "line"], "beside": ["text", "line"], "crossed": ["line", "line"],
    }


def test_the_picture_under_the_ink_goes_to_the_board_first():
    got = _ink(
        "const under = { width: 480, height: 600 };"
        "return ink.boardItems({ w: 960, h: 600, paper: '#ffffff', under, ops: [line(0, 0, 9, 9), { t: 'text', c: '#000000', s: 9, x: 1, y: 1, w: 1, h: 2, text: 'i' }] }, { alpha: 0.4 });"
    )
    picture = next(i for i in got if i.get("pic"))["object"]
    assert (picture["x"], picture["width"], picture["height"]) == (240, 480, 600), "whole, in the middle, as the pad draws it"
    order = [(i.get("sketch") or i["object"])["z"] for i in got]
    assert sorted(set(order)) == sorted(order) and picture["z"] == sorted(order)[1], "above the paper, under every mark"
    assert all(i["object"]["width"] >= 20 and i["object"]["height"] >= 20 for i in got if i.get("object")), "the least the board takes"


def test_the_page_becomes_items_the_board_accepts():
    from tessellate.core.board_model import WhiteboardSketchIn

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


def test_the_pad_loads_with_none_of_the_apps_scripts_beside_it():
    """`tools/sketch-standalone/` runs the pad's files alone. A bare call to one of the app's helpers at load
    (`onViewportResize`) left that page empty: nothing was drawn and nothing said why."""
    parts = ["ink-shapes", "sketch-ink", "sketch-file", "sketch-colour", "sketch-page", "sketch-select", "sketch-pad"]
    script = (
        "const vm = require('vm'), fs = require('fs');"
        "const window = { matchMedia: () => ({ matches: false, addEventListener() {} }), addEventListener() {} };"
        "const document = { addEventListener() {}, documentElement: {} };"
        "const scope = vm.createContext({ window, document, console });"
        f"for (const f of {json.dumps([str(JS / f'{name}.js') for name in parts])}) vm.runInContext(fs.readFileSync(f, 'utf8'), scope, {{ filename: f }});"
        "process.stdout.write(typeof window.SketchPad.open);"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr[-800:]
    assert out.stdout == "function"
