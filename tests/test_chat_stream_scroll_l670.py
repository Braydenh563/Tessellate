"""Source text: the scroll-edge handler is run in node against stubs, not in a browser (measured there: see CHANGELOG).

L-general-670: a streamed chunk's follow-the-bottom scroll costs no second layout.

Measured at 4x CPU, a 12,000 to 17,000 character streamed answer: `markScrollEdge` ran about 2.4 times a
second at 7 to 21 ms each (the `region.scrollTop` read after the flush had appended nodes), for a
scroll the app itself had just made to follow the answer. The pin now marks the region, and a scroll
event on a region already known scrolled, within a quarter second of the pin, is not measured.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"

HARNESS = r"""
(() => {
const fs = require("fs");
const src = fs.readFileSync(process.argv[1], "utf8");
const grab = (name) => { const at = src.indexOf("function " + name + "(");
  let depth = 0, i = src.indexOf("{", at);
  for (let j = i; j < src.length; j++) { if (src[j] === "{") depth++; if (src[j] === "}" && --depth === 0) return src.slice(at, j + 1); } };
const scrollEdgeLastState = new WeakMap();
let frames = 0, now = 1000; const scrollEdgeQueue = { frame: 0, pending: new Set() };
const requestAnimationFrame = () => { frames++; return 1; }, setTimeout = () => 0;
const performance = { now: () => now }, document = {};
const markScrollEdge = () => {}, markTabBarRecede = () => {};
const region = { nodeType: 1, closest: () => null, dataset: {} };
const pin = () => { region.dataset.appScrollAt = String(now); };
eval(grab("onScrollEdge") + `
  const out = {};
  scrollEdgeLastState.set(region, true);
  onScrollEdge({ target: region }); out.userScroll = frames; frames = 0; scrollEdgeQueue.frame = 0;
  pin(); onScrollEdge({ target: region }); out.afterPin = frames; frames = 0;
  now += 400; onScrollEdge({ target: region }); out.laterScroll = frames; frames = 0; scrollEdgeQueue.frame = 0;
  scrollEdgeLastState.set(region, false); pin(); onScrollEdge({ target: region }); out.pinFromTop = frames;
  console.log(JSON.stringify(out));`);
})();
"""


def test_a_scroll_the_app_just_made_on_a_known_scrolled_region_is_not_measured():
    out = subprocess.run(
        ["node", "-e", HARNESS, str(JS / "shell-reminders.js")], capture_output=True, text=True, check=True
    )
    assert json.loads(out.stdout) == {"userScroll": 1, "afterPin": 0, "laterScroll": 1, "pinFromTop": 1}


def test_the_chat_pin_marks_the_region_before_it_writes_scrolltop():
    body = (JS / "chat-agent.js").read_text(encoding="utf-8")
    pin = body[body.index("function keepAtBottom") :]
    pin = pin[: pin.index("\n}\n")]
    assert pin.index("element.dataset.appScrollAt") < pin.index("scrollTop = element.scrollHeight"), pin


TWO_IN_ONE_FRAME = r"""
(() => {
const src = require("fs").readFileSync(process.argv[1], "utf8");
const grab = (name) => { const at = src.indexOf("function " + name + "(");
  let depth = 0, i = src.indexOf("{", at);
  for (let j = i; j < src.length; j++) { if (src[j] === "{") depth++; if (src[j] === "}" && --depth === 0) return src.slice(at, j + 1); } };
const scrollEdgeLastState = new WeakMap(); const scrollEdgeQueue = { frame: 0, pending: new Set() };
let frame = null;
const requestAnimationFrame = (f) => { frame = f; return 1; }, setTimeout = (f) => f();
const performance = { now: () => 0 }, document = {};
const marked = [];
const markScrollEdge = (r) => marked.push(r.name), markTabBarRecede = () => {};
const region = (name) => ({ name, nodeType: 1, closest: () => null, dataset: {} });
eval(grab("onScrollEdge") + `
  onScrollEdge({ target: region("editor") }); onScrollEdge({ target: region("page") }); frame();
  console.log(JSON.stringify(marked));`);
})();
"""


def test_every_region_that_scrolled_in_one_frame_is_measured():
    # A note editor typing past its cap scrolls itself and the page in one
    # frame; only the first was measured, so the sub-tab strip over the page
    # never took its opaque ground and the card printed through it (390px).
    out = subprocess.run(
        ["node", "-e", TWO_IN_ONE_FRAME, str(JS / "shell-reminders.js")], capture_output=True, text=True, check=True
    )
    assert json.loads(out.stdout) == ["editor", "page"]
