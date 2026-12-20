"""Source text: the frame code is cut out of the files and run in node, because a browser is not here. L-whiteboard-121: the grip frame follows its item with no MutationObserver (the wake-sources seed holds no observer for this file).

The frame code of `whiteboard-clipboard.js` and `wbItemTransform` run in node against a stand-in element, so a move, a
resize and a cull class are read back as the frame's own style."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"

HARNESS = r"""
const mk = () => {
  const classes = new Set();
  const el = { style: {}, children: [], classes, isConnected: true,
    classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c), contains: (c) => classes.has(c),
      toggle: (c, on) => (on ? classes.add(c) : classes.delete(c)) },
    append(...n) { for (const x of n) { x.parentNode?.children.splice(x.parentNode.children.indexOf(x), 1); x.parentNode = el; el.children.push(x); } },
    remove() { el.parentNode?.children.splice(el.parentNode.children.indexOf(el), 1); el.parentNode = null; },
    querySelector: () => null };
  Object.defineProperty(el, "className", { set(v) { classes.clear(); v.split(" ").forEach((c) => classes.add(c)); } });
  return el;
};
const document = { createElement: mk };
const window = globalThis;
const WB_HANDLE_BUILDERS = new Map();
const layer = mk();
const solo = mk();
solo.classList.add("wb-object");
const grip = mk(); grip.classList.add("wb-resize-handle");
layer.append(solo); solo.append(grip);
solo.style.transform = "translate(10px, 10px)"; solo.style.width = "100px"; solo.style.height = "50px";
"""


def _extract(path: str, start: str, end: str) -> str:
    text = (JS / path).read_text(encoding="utf-8")
    return text.split(start, 1)[1].split(end, 1)[0]


def test_frame_follows_move_resize_and_cull_class_without_an_observer():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    clip = "function wbArmHandles(el, build) {" + _extract("whiteboard-clipboard.js", "function wbArmHandles(el, build) {", "function wbPlaceBox")
    transform = "function wbItemTransform(d) {" + _extract("whiteboard-textedit.js", "function wbItemTransform(d) {", "\n  }\n") + "\n}"
    body = r"""
wbArmHandles.frame(solo);
const frame = layer.children.find((c) => c.classes.has("wb-handle-frame"));
const out = [];
out.push(frame.style.transform, frame.style.width, frame.style.height);
// a move: the item's data changes, the transform is written, the frame follows after the write lands
const d = { x: 40, y: 60, rotation: 0 };
solo.__data__ = d;
solo.style.transform = wbItemTransform(d);
(async () => {
  await Promise.resolve();
  out.push(frame.style.transform);
  // a resize: width and height written, then the transform
  solo.style.width = "300px"; solo.style.height = "80px";
  d.x = 5; solo.style.transform = wbItemTransform(d);
  await Promise.resolve();
  out.push(frame.style.width, frame.style.height, frame.style.transform);
  // a cull class flip asks for the mirror directly
  solo.classList.add("wb-tiny");
  wbArmHandles.mirror(solo);
  out.push(String(frame.classes.has("wb-tiny")));
  // another item's mirror is ignored
  wbArmHandles.mirror({});
  console.log(JSON.stringify(out));
})();
"""
    script = HARNESS + clip + transform + body
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == '["translate(10px, 10px)","100px","50px","translate(40px, 60px)","300px","80px","translate(5px, 60px)","true"]'


def test_no_mutation_observer_in_the_clipboard_file():
    assert "MutationObserver" not in (JS / "whiteboard-clipboard.js").read_text(encoding="utf-8")
