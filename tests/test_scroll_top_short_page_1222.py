"""Back to top goes when a long document gives way to a short one. The short one
leaves the editor with nothing to scroll, so it stopped being the button's
target, and its own return to the top went unheard."""

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

STUB = """
const classes = new Set(), window = {};
const button = { classList: { toggle: (n, on) => (on ? classes.add(n) : classes.delete(n)) }, addEventListener() {}, append() {} };
let onScroll = null;
const document = { createElement: () => button, addEventListener: (n, fn) => { if (n === "scroll") onScroll = fn; },
  body: { append() {}, classList: { toggle() {} } } };
const scroller = { name: "editor", scrollTop: 0, clientHeight: 600, closest: () => null };
const page = { name: "page", scrollTop: 0, clientHeight: 900, closest: () => null };
let target = scroller;
const scrollTopTargetEl = () => target;
const prefs = { get: () => "documents" };
const innerWidth = 1440;
const NO_SCROLL_TOP_TABS = new Set();
const setLabel = () => {}, positionScrollTopForNested = () => {}, coversAFormPrimary = () => false;
const observeSize = () => {}; observeSize.stop = () => {};
const onViewportResize = () => {}; const ensureModule = async () => {}, liftScrollTop = () => {};
const requestAnimationFrame = (fn) => fn(), setTimeout = (fn) => fn();
"""


def test_the_arrow_goes_when_the_next_document_does_not_scroll():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    text = (JS_DIR / "navigation-scroll.js").read_text(encoding="utf-8")
    start = text.index("function initScrollTopButton() {")
    code = text[start : text.index("\n}\n", start) + 3]
    script = (
        STUB
        + code
        + """
initScrollTopButton();
scroller.scrollTop = 3000; onScroll({ target: scroller });
const long = classes.has("visible");
target = page; scroller.scrollTop = 0; onScroll({ target: scroller });
const short = classes.has("visible");
const other = { scrollTop: 900 }; target = scroller; onScroll({ target: other });
console.log(JSON.stringify([long, short, classes.has("visible")]));
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [True, False, False]


def test_a_phone_shows_the_arrow_on_the_way_up_and_at_the_end():
    """At 390 it has no margin to stand in: it lay on the ends of the lines being read (L-documents-3288)."""
    text = (JS_DIR / "navigation-scroll.js").read_text(encoding="utf-8")
    start = text.index("function initScrollTopButton() {")
    code = text[start : text.index("\n}\n", start) + 3]
    status = (JS_DIR / "documents-scroll-status.js").read_text(encoding="utf-8")
    begin = status.index("  let docArrowTop = 0;")
    reading = status[begin : status.index("\n  }\n", begin) + 5]
    script = (
        STUB
        + code
        + reading
        + "\nwindow.docReadingOn = docReadingOn;\n"
        + """
initScrollTopButton();
Object.assign(scroller, { clientWidth: 350, closest: () => true, scrollHeight: 5000 });
const out = [900, 1500, 1200, 1400, 4400].map((top) => { scroller.scrollTop = top; onScroll({ target: scroller }); return classes.has("visible"); });
console.log(JSON.stringify(out));
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [False, False, True, False, True]
