"""Source text: the far move and the key handler need a browser; the key rules run in node as written, the rest are pinned by their text (Playwright sweeps in the lane report).

Two owner reports, 2026-12-13.

1. "if the in app companion is using a ball or bubble to transport and then I switch tabs while it is
   doing that, the bubble or ball still shows even when the companion disappears as it is left on the
   previous tab." Every far move's rings, puffs, cloud, bubble and gust are elements beside the figure
   in its band, so hiding the figure left them drawn. A tab switch that sends it away now cuts the
   move (`nmb.travelCut`), and the lazy sheet hides any of them beside a companion that is away.
2. "if I start typing on the chat tab I want it to automatically select and start writing in the chat
   bar unless I'm selected in a text box or something already." `chatTypeTarget` (chat-attach.js, in the capture phase so it runs before settings-wiring.js), run in
   node as written against a small stand-in for the page.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
TRAVEL = (JS / "companion-travel.js").read_text(encoding="utf-8")
VIEWS = (JS / "avatars-views.js").read_text(encoding="utf-8")
SHEET = (ROOT / "frontend" / "css" / "companion-travel-lazy.css").read_text(encoding="utf-8")
WIRING = (JS / "type-focus.js").read_text(encoding="utf-8")

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def test_every_far_move_element_is_hidden_beside_an_away_companion() -> None:
    classes = set(re.findall(r'companionTravelFx\(buddy, "(nmb-[a-z]+)"', TRAVEL))
    assert {"nmb-bubble", "nmb-cloud", "nmb-gust", "nmb-portal", "nmb-smoke", "nmb-wisp", "nmb-spark", "nmb-spiral", "nmb-eddy"} <= classes
    #: They stand in one holder beside it (L-general-3601), so the holder is what goes, whatever is in it.
    assert re.search(r"#nm-buddy\.nmb-away ~ \.nmb-fx \{\s*display: none;", SHEET), "the sheet hides a move's elements beside an away companion"
    made = TRAVEL[TRAVEL.index("function companionTravelFx(") :][:900]
    assert "const host = nmb.fxHost(buddy);" in made and "host.appendChild(fx);" in made


def test_a_tab_switch_that_sends_it_away_cuts_the_move_first() -> None:
    cut = TRAVEL[TRAVEL.index("nmb.travelCut = function"):]
    cut = cut[: cut.index("};")]
    for needle in ("nmb.anim?.cancel()", "nmb.hopAnim?.cancel()", "clearTimeout(t)", "nmb.travelTimers = []", "fx.remove()", "nmb.travelFx = []"):
        assert needle in cut, needle
    away = VIEWS[VIEWS.index("function nameMarkBuddyTabChanged"):]
    away = away[: away.index("function nameMarkBuddyTabSide")]
    assert away.index("nmb.travelCut?.()") < away.rindex("nmb.away = true;")
    #: Only the branch that hides it; a pinned or barred companion stays in sight with its move.
    assert away.count("nmb.travelCut") == 1


def _target(case: dict) -> dict:
    source = unwrapped(WIRING)
    fn = source[source.index("function chatTypeTarget"): source.index('\nonSurface("chat"')]
    script = f"""
const c = {json.dumps(case)};
const box = {{ id: c.ask ? "question" : "chat-input", value: c.text || "", disabled: false, readOnly: false, closest: () => null }};
const hits = new Set(c.open || []);
const active = c.active === "box" ? box : c.active ? {{ tagName: c.active.tag, editable: !!c.active.editable, closest: (s) => (c.active.interactive && /button/.test(s) ? {{}} : null) }} : null;
const document = {{
  activeElement: active,
  getElementById: (id) => (id === (c.ask ? "tab-notes" : "tab-chat") ? {{ classList: {{ contains: () => !!c.chatHidden }} }} : id === box.id ? box : null),
  querySelector: (sel) => (hits.has("over") ? {{}} : null),
  querySelectorAll: () => (hits.has("menu") ? [{{ checkVisibility: () => true }}] : []),
}};
const inEditable = (el) => (el && el.editable ? el : null);
const mapEditorShown = () => false;
const activeOverlay = () => (hits.has("dialog") ? {{}} : null);
const notebookLocked = () => !!c.locked;
let tabJumpArmedAt = c.armed ? 1 : 0;
{fn}
const ev = Object.assign({{ key: "h", defaultPrevented: false, ctrlKey: false, altKey: false, metaKey: false, isComposing: false, keyCode: 72, target: {{}} }}, c.event || {{}});
console.log(JSON.stringify(!!(c.ask ? chatTypeTarget(ev, "tab-notes", "question") : chatTypeTarget(ev))));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


@needs_node
@pytest.mark.parametrize(
    ("case", "expected"),
    [
        ({}, True),
        ({"event": {"key": "Q", "shiftKey": True}}, True),
        ({"event": {"key": "é"}}, True),
        ({"active": {"tag": "BODY"}}, True),
        ({"active": {"tag": "BUTTON", "interactive": True}}, True),
        ({"active": {"tag": "BUTTON", "interactive": True}, "text": "hi", "event": {"key": " "}}, False),
        ({"text": "hi", "event": {"key": " "}}, True),
        ({"text": "", "event": {"key": " "}}, False),
        ({"event": {"key": "Enter"}}, False),
        ({"event": {"key": "ArrowDown"}}, False),
        ({"event": {"key": "/"}}, False),
        ({"event": {"key": "?"}}, False),
        ({"event": {"ctrlKey": True}}, False),
        ({"event": {"altKey": True}}, False),
        ({"event": {"metaKey": True}}, False),
        ({"event": {"isComposing": True}}, False),
        ({"event": {"keyCode": 229, "key": "Process"}}, False),
        ({"event": {"defaultPrevented": True}}, False),
        ({"chatHidden": True}, False),
        ({"active": {"tag": "SELECT"}}, False),
        ({"open": ["dialog"]}, False),
        ({"open": ["over"]}, False),
        ({"open": ["menu"]}, False),
        ({"locked": True}, False),
        ({"armed": True}, False),
    ],
)
def test_which_keys_move_to_the_message_box(case: dict, expected: bool) -> None:
    assert _target(case) is expected


@needs_node
def test_a_key_in_a_field_or_an_editable_host_stays_there() -> None:
    assert _target({"active": {"tag": "DIV", "editable": True}}) is False
    assert _target({"event": {"target": {"editable": True}}}) is False
    source = unwrapped(WIRING)
    fn = source[source.index("function chatTypeTarget"): source.index('\nonSurface("chat"')]
    assert "inEditable(el) || inEditable(event.target)" in fn


def test_the_listener_focuses_the_box_inside_the_keydown_and_inserts_nothing_by_hand() -> None:
    tail = WIRING[WIRING.index("const box = chatTypeTarget(event);"):]
    tail = tail[: tail.index("\n  }, true);")]
    assert "box.focus(" in tail
    assert "preventDefault" not in tail and "setRangeText" not in tail and ".value +=" not in tail


def test_the_keys_sheet_and_the_guide_say_so() -> None:
    sheet = (ROOT / "frontend" / "js" / "shortcut-fixed.js").read_text(encoding="utf-8")
    assert "On Chat or Ask, start typing and the box takes it" in sheet
    late = (ROOT / "src" / "tessellate" / "ai" / "help_topics_core_tail_late.py").read_text(encoding="utf-8")
    assert "On Chat, any typed key starts a message, t and m too" in late


@needs_node
def test_a_key_on_the_ask_page_goes_to_the_question_box() -> None:
    """Owner, 2026-12-21: typing on Ask with nothing editable focused types into the Ask bar."""
    assert _target({"ask": True}) is True
    assert _target({"ask": True, "active": {"tag": "DIV", "editable": True}}) is False
    assert _target({"ask": True, "open": ["dialog"]}) is False
    assert _target({"ask": True, "chatHidden": True}) is False
    assert 'chatTypeTarget(event, "tab-notes", "question")' in WIRING
