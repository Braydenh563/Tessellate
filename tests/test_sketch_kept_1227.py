"""A sketch that is not saved yet outlives the page (held-files.js `sketch`, sketch-pad.js `keepSoon`)."""

from __future__ import annotations

from tests import _js_run
from tests.test_held_files_page_3340 import _page

DRAW = 'const sketch = (text) => new File([text], "Your sketch", { type: "application/json" });'


def test_only_the_newest_copy_is_on_the_disk_and_it_is_sealed():
    got = _page(DRAW + """
const one = page(); await rest();
for (const text of ["one line", "two lines", "three lines"]) one.keep.sketch.keep(sketch(text));
await rest();
say([disk.size, (await onDisk()).includes("lines")]);
""")
    assert got == [1, False]


def test_a_closed_pages_sketch_is_offered_once_and_opens_and_a_saved_one_is_gone():
    got = _page(DRAW + """
const one = page(); await rest();
one.keep.sketch.keep(sketch("the plan")); await rest();
const two = page(); await rest();
const text = await (await two.keep.sketch.take()).text();
const again = await two.keep.sketch.take();
two.keep.sketch.keep(null); await rest();
const three = page(); await rest();
say([two.offered.map((o) => [o.label, o.more.also.label]), text, again, disk.size, three.offered.length]);
""")
    assert got == [[["Carry on", "Discard"]], "the plan", None, 0, 0]


def test_a_sketch_in_another_open_window_is_its_own():
    got = _page(DRAW + """
const one = page(); await rest();
one.keep.sketch.keep(sketch("theirs")); await rest();
const by = [...disk.values()][0].by;
const two = page({ others: [`held-files-${by}`] }); await rest();
const taken = await two.keep.sketch.take();
two.keep.sketch.keep(sketch("mine")); await rest(); two.keep.sketch.keep(null); await rest();
say([two.offered.length, taken, disk.size]);
""")
    assert got == [0, None, 1]


def test_discard_takes_the_offered_one_and_not_the_one_being_drawn():
    got = _page(DRAW + """
const one = page(); await rest();
one.keep.sketch.keep(sketch("old")); await rest();
const two = page(); await rest();
two.keep.sketch.keep(sketch("new")); await rest();
two.offered[0].more.also.run(); await rest();
const three = page(); await rest();
say([disk.size, await (await three.keep.sketch.take()).text()]);
""")
    assert got == [1, "new"]


def test_with_no_room_on_the_device_it_is_said_once_not_at_every_pause():
    got = _page(DRAW + """
const one = page(); await rest(); one.full = true;
for (const text of ["a", "b", "c"]) { one.keep.sketch.keep(sketch(text)); await rest(); }
say(one.said.length);
""")
    assert got == 1


PAD = """
const kept = [];
let now = null, timers = [];
const setTimeout = (run) => (timers.push(run), timers.length), clearTimeout = () => (timers = []);
const KEEP_AFTER = 700, urlOf = () => "", load = null, fit = () => {}, growCaption = () => {}, said = [], say = (t) => said.push(t);
const ink = { pack: (doc) => doc, unpack: async (doc) => doc };
const S = { open: true, dirty: true, doc: { paper: "#fff", ops: ["new"] }, el: { caption: { value: "" } },
  host: { hold: { keep: (text) => kept.push(text), take: async () => now } } };
const change = (patch) => { S.doc = { ...S.doc, ...patch }; };
"""


def _pad(body: str):
    names = ("keepSoon", "keepNow", "dropKept", "takeKept")
    return _js_run.run("\n".join(_js_run.function("sketch-pad.js", name) for name in names), PAD, body)


def test_many_marks_write_once_and_a_save_drops_it():
    got = _pad("keepSoon(); keepSoon(); keepSoon(); const n = timers.length; timers[0](); dropKept(); return [n, kept.length, JSON.parse(kept[0]).page.ops, kept[1]];")
    assert got == [1, 2, ["new"], None]


def test_marks_made_while_the_old_page_is_read_stay_on_top():
    got = _pad('now = JSON.stringify({ page: { paper: "#000", ops: ["old"] }, caption: "Plan" }); await takeKept(); return [S.doc, S.el.caption.value];')
    assert got == [{"paper": "#000", "ops": ["old", "new"]}, "Plan"]
