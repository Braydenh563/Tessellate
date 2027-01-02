"""Source text: the panel is drawn by a browser, which `scratchpad/ui-sweeps/pageaside.js` drives; what is read here is that there is one of it.

L-general-5701: on a wide window Chat, the Timeline and Notes show a side panel (sources and related notes; the day; the open note).

One component (`pageAside`, frontend/js/page-aside.js) carries the frame, the close, the way back and the resize for all three. The clamp
and keys run in node, the route in the app; what a page draws is driven in a browser (scratchpad/ui-sweeps/pageaside.js)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.core import vault
from tests._app_js import frontend_text
from tests._design import design_text
from tests._js_scope import unwrapped_copy

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
PAGES = ("chat-aside.js", "timeline-aside.js", "notes-rail-spy.js")

HARNESS = r"""
const vm = require("node:vm");
const ctx = { Math, Number, Set, window: { matchMedia: () => ({ matches: false, addEventListener() {} }) } };
vm.createContext(ctx);
vm.runInContext(require("node:fs").readFileSync(process.argv[1], "utf8") + "\n;globalThis.api = { asideClamp, asideKeyWidth };", ctx);
const { asideClamp, asideKeyWidth } = ctx.api;
console.log(JSON.stringify([asideClamp(10, 900, 560), asideClamp(5000, 900, 560), asideClamp(5000, 2000, 720), asideClamp(500, 380, 560),
  asideKeyWidth("ArrowLeft", 300), asideKeyWidth("ArrowRight", 300), asideKeyWidth("Home", 300)]));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not available")
def test_the_width_stays_in_bounds_and_leaves_the_page_its_room():
    out = subprocess.run(["node", "-e", HARNESS, str(unwrapped_copy(JS / "page-aside.js"))], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [240, 560, 720, 380, 316, 284, None]


def test_the_three_pages_use_one_panel_and_none_brings_its_own_frame_or_grip():
    for name in PAGES:
        js = frontend_text(name)
        assert "pageAside" in js, name
        assert "notes-rail-resize" not in js and "trackSeparatorValue" not in js, f"{name} has a grip of its own"
    for name in ("chat-aside.js", "timeline-aside.js"):
        assert 'createElement("aside")' not in frontend_text(name), f"{name} builds a frame of its own"


def test_there_is_no_panel_on_a_narrow_window_and_the_choice_to_close_it_is_kept():
    js = frontend_text("page-aside.js")
    assert "(min-width: ${ASIDE_MIN_WIDTH}px)" in js and "ASIDE_MIN_WIDTH = 1600" in js
    assert 'prefs.set(key, on ? "on" : "off")' in js


def test_the_panel_never_asks_the_server_that_a_note_was_opened():
    """A day read past in the panel is not a note somebody opened (`?open=1` counts)."""
    js = frontend_text("timeline-detail.js")
    assert 'beside ? "" : "?open=1"' in js


def _note(client, text, **more):
    return client.post("/entries", json={"content": text, **more}).json()["id"]


def test_a_reopened_chat_can_read_the_notes_linked_to_its_sources(client):
    bread, flour, oven = _note(client, "# Bread\nRye flour and warm water."), _note(client, "# Rye flour\nKeep it dry."), _note(client, "# Oven\nHot.")
    made = client.post(f"/entries/{bread}/links", json={"target_id": flour})
    assert made.status_code < 300
    got = client.get(f"/chat/related?ids={bread}&ids={oven}").json()["items"]
    assert [(row["kind"], row["id"], row["label"]) for row in got] == [("note", flour, "Rye flour")]
    #: A link with no reason of its own shows by the sentence that names the note (L-chat-8506).
    assert got[0]["reason"] == "“Bread” says: “Rye flour and warm water.”"
    none = client.get(f"/chat/related?ids={bread}&ids={flour}").json()["items"]
    assert none == [], "a source is not said twice"
    none = client.get("/chat/related").json()["items"]
    assert none == []


def test_a_private_note_is_not_offered_beside_a_chat(client, session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    bread, secret = _note(client, "# Bread\nFlour."), _note(client, "# Secret\nHidden.")
    made = client.post(f"/entries/{bread}/links", json={"target_id": secret})
    assert made.status_code < 300
    made = client.post(f"/entries/{secret}/privacy", json={"private": True})
    assert made.status_code < 300
    none = client.get(f"/chat/related?ids={bread}").json()["items"]
    assert none == []


def test_the_recipe_the_guide_and_the_ways_back_name_the_panel():
    design = design_text()
    assert "`pageAside`" in design and "page-aside.js" in design
    topics = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "tessellate" / "ai").glob("help_topics*.py"))
    assert "Sources beside the chat" in topics and "The day beside the feed" in topics
    assert 'id="timeline-aside-toggle"' in (ROOT / "frontend" / "surfaces" / "timeline.html").read_text(encoding="utf-8")
    assert "Sources beside the chat" in frontend_text("chat-aside.js")


def test_the_panels_contents_wait_for_the_pages_first_frame():
    """Source text: laid out with the page, a day's items cost the Timeline's tab switch 35 ms at four times the CPU
    (111 against 76); drawn after it they cost none. The sweep `pageaside.js` drives the return to the page."""
    css = (ROOT / "frontend" / "css" / "page-aside-lazy.css").read_text(encoding="utf-8")
    body = css[css.index(".page-aside > .notes-rail-body {") :].split("}")[0]
    assert "animation: page-aside-after" in body and "contain-intrinsic-block-size: auto" in body and "flex: none" in body
    boot = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert "content-visibility: hidden" in boot[boot.index("@keyframes page-aside-after") :].split("\n")[0]
