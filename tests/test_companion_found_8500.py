"""Source text: where a finding is one line of wiring or CSS, only a browser could show it.

What a first-time tester of the companion ran into (L-general-8500). The rules that decide run in node; where a rule is
one line the source is read, and the place itself was measured in the app: at 390 px it stood clear of a notice's
buttons, the bubble stayed at 126 to 382 of 390, and a part's list opened on its button with the search results still away.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests import _js_scope

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _function(file: str, name: str) -> str:
    text = _js_scope.unwrapped((JS / file).read_text(encoding="utf-8"))
    start = text.index(f"function {name}(")
    return text[start : text.index("\n}\n", start) + 3]


def _node(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    out = subprocess.run([node, "-"], input=script, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_a_notice_under_the_top_bar_is_something_to_keep_clear_of():
    got = _node(
        """const el = (id, cls, next) => ({ id, nextElementSibling: next, classList: { contains: (c) => c === cls } });
        const page = el("page", "tab", null), ask = el("ask", "notice", page), update = el("update", "notice", ask);
        const all = { "top-bar": el("top-bar", "bar", update), "captions-dock": el("captions-dock", "dock", null) };
        const document = { getElementById: (id) => all[id] || null };
        const NMB_STRIPS = ["recording-dock", "captions-dock", "global-find-bar"];
        """
        + _function("avatars-world.js", "nameMarkBuddyStrips")
        + "console.log(JSON.stringify(nameMarkBuddyStrips().map((x) => x.id)));"
    )
    assert got == ["captions-dock", "update", "ask"]
    assert "of nameMarkBuddyStrips())" in _function("avatars-world.js", "nameMarkBuddyControlBoxes")


def test_the_toast_names_a_look_and_its_choice():
    """It said "Avatar buddy: default to custom"."""
    got = _node(
        """const list = { id: "avatar-buddy", localName: "select", closest: () => null, getAttribute: () => "Corner companion",
          options: [{ value: "off", textContent: "Off" }, { value: "custom", textContent: "Your own character" }] };
        const document = { getElementById: (id) => (id === "avatar-buddy" ? list : null), querySelector: () => null };
        const settingShown = (v) => (v == null ? "default" : String(v));
        """
        + "".join(_function("settings-data.js", f) for f in ("settingControl", "settingLabelFor", "settingChoiceShown"))
        + """console.log(JSON.stringify([settingLabelFor("avatar-buddy"), settingChoiceShown("avatar-buddy", "custom")]));"""
    )
    assert got == ["Corner companion", "Your own character"]


def test_a_bubble_beside_the_face_that_would_leave_the_window_is_passed_over():
    say = (JS / "avatars-lines.js").read_text(encoding="utf-8")
    assert "if (at && (at.left < 8 || at.right > innerWidth - 8)) continue;" in say


def test_a_page_of_settings_not_built_is_still_searched():
    """The palette asks for the pages Settings has not put in the page, a few milliseconds a slot, while it is open."""
    find = (JS / "settings-find.js").read_text(encoding="utf-8")
    start = find.index("  settingRowsScan.away = (")
    body = find[start : find.index("  //: A pane read in slices", start)]
    got = _node(
        """const page = (rows) => ({ rows, asked: 0 });
        const built = page(["Clock"]), away = page(["Corner companion"]), long = page(["Notes"]);
        const entries = { "settings-general": { done: true, frag: built }, "settings-appearance": { frag: null, tpl: away }, "settings-notes": { frag: long } };
        const SETTINGS_SECTIONS = ["general", "appearance", "notes", "gone"];
        const SURFACES = { get: (n) => entries[n], fragment: (n, e) => (e.frag ??= e.tpl) };
        const settingRows = { stamp: 1 }, window = {}, slots = [];
        const setTimeout = (fn) => slots.push(fn);
        const settingRowsScan = { panes: new WeakMap(), pane: (root) => (root === long && !root.asked++ ? null : root.rows) };
        """
        + body
        + """let open = true, drawn = 0;
        settingRowsScan.readAway(() => open, () => (drawn += 1));
        while (slots.length) slots.shift()();
        const read = SETTINGS_SECTIONS.map((n) => settingRowsScan.panes.get(settingRowsScan.away(n)) || null);
        open = false; settingRowsScan.readAway(() => open, () => (drawn += 10));
        console.log(JSON.stringify([read, drawn, settingRows.stamp, slots.length]));"""
    )
    assert got == [[None, ["Corner companion"], ["Notes"], None], 1, None, 0]


def test_a_list_opened_from_the_page_keeps_the_results_away():
    css = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    assert '.modal-content :is(:focus, [aria-haspopup][aria-expanded="true"])) .settings-results {' in css
