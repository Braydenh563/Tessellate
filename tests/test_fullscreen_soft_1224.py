"""Source text: a window that changes size needs a real one, so the order of the fade runs under node with stand-ins. The owner,
2026-12-24: going in and out of full screen "is very glitchy and not smooth"."""

import pytest
from pathlib import Path

from tests._js_run import function, run

STANDS = """
const said = [];
let quiet = false;
const still = () => quiet;
const uiTiming = (name) => ({ name });
const document = { body: { animate: (frames, timing) => { said.push(`${frames[0].opacity} to ${frames[1].opacity}`); return { finished: Promise.resolve(), cancel: () => said.push("cancel") }; } } };
const sizeSettled = () => (said.push("listen"), Promise.resolve().then(() => said.push("settled")));
"""


def _said(body: str) -> list:
    return run(function("fullscreen-soft.js", "softly"), STANDS, body + " return said;")


def test_the_page_is_away_while_the_window_changes_size():
    got = _said('await softly(async () => said.push("change"));')
    assert got[0] == "1 to 0" and got.index("listen") < got.index("change"), "a resize during the change is heard"
    assert got.index("settled") < got.index("0 to 1") < got.index("cancel")


def test_a_refused_full_screen_still_brings_the_page_back():
    got = _said('await softly(async () => { throw new Error("no"); }).catch(() => said.push("refused"));')
    assert "0 to 1" in got and "cancel" in got and got[-1] == "refused"


def test_motion_off_changes_at_once():
    assert _said('quiet = true; await softly(async () => said.push("change"));') == ["change"]


@pytest.mark.parametrize(
    "name,start,press,toggle",
    [
        ("graph.js", '$("graph-fullscreen")?.addEventListener', "click", "toggleGraphFullscreen"),
        ("wiring.js", 'document.addEventListener("keydown"', "keydown", "toggleGraphFullscreen"),
        ("whiteboard-pan.js", 'document.getElementById("wb-fullscreen")?.addEventListener', "click", "toggleWhiteboardFullscreen"),
        ("whiteboard.js", 'document.addEventListener("keydown"', "keydown", "toggleWhiteboardFullscreen"),
    ],
)
def test_a_panel_that_fills_the_page_morphs(name, start, press, toggle):
    """The press (the button, or Escape while full) makes its change inside `appFullscreen.morph`."""
    lines = Path(f"frontend/js/{name}").read_text(encoding="utf-8").split("\n")
    #: The listener that holds the call: from its own line down to its close.
    at = next(i for i, line in enumerate(lines) if "appFullscreen.morph(" in line)
    top = next(i for i in range(at, -1, -1) if lines[i].lstrip().startswith(start))
    end = at if top == at else next(i for i in range(at, len(lines)) if lines[i].strip() == "});")
    stands = f"""
    const said = [], heard = {{}};
    let inside = false;
    const appFullscreen = {{ morph: (change) => {{ inside = true; change(); inside = false; }} }};
    const {toggle} = () => said.push(inside ? "morphed" : "at once");
    const el = {{ classList: {{ contains: (name) => name !== "hidden" }}, addEventListener: (type, fn) => (heard[type] = fn) }};
    const $ = () => el, document = {{ getElementById: () => el, querySelector: () => null, addEventListener: el.addEventListener }};
    const activeOverlay = () => null;
    """
    body = f'heard["{press}"]({{ key: "Escape" }}); return said;'
    assert run("\n".join(lines[top : end + 1]), stands, body) == ["morphed"]
