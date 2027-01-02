"""Source text: the functions are lifted from the script and run in node on fakes that note the order of reads and writes.

A press that writes the page and then asks where something stands lays the whole page out inside itself (the owner's
lag log, 2026-12-26: 157 of 207 ms in a Settings row, 167 of 207 in the Settings button, 82 of 92 in the dashboard)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _cut(text: str, start: str, end: str) -> str:
    at = text.index(start)
    return text[at : text.index(end, at)]


def _node(script: str) -> object:
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@needs_node
def test_a_settings_row_reads_the_section_it_leaves_before_it_writes_anything() -> None:
    held = _cut(_read("navigation-tabs.js"), "pageArrives.box = ", "//: What stands beside a section")
    log = _node(
        """
const log = [], pageArrives = {};
const el = () => ({ classList: { names: new Set(), contains(n) { return this.names.has(n); },
  add(n) { this.names.add(n); log.push("write"); } },
  style: { setProperty: () => log.push("write") }, closest: () => null,
  getBoundingClientRect: () => (log.push("read"), { top: 0, left: 0, width: 9, height: 9, bottom: 9 }) });
"""
        + held
        + """
const from = el(); pageArrives.stay(from, true); log.push("the press writes"); pageArrives.stay(from);
queueMicrotask(() => { log.push("later"); pageArrives.stay(el()); process.stdout.write(JSON.stringify([log, "stands" in from])); });
"""
    )
    steps, kept = log
    at, later = steps.index("the press writes"), steps.index("later")
    assert steps[:at] == ["read"] and "read" not in steps[at:later]
    assert "read" in steps[later:], "one nobody read ahead is still read"
    assert not kept, "a place read ahead is good for its own press only"
    shows = _cut(_read("settings.js"), "function showSettingsSection(", "\n}\n")
    assert shows.index("showSettingsSection.leaves(name)") < shows.index("showSettingsSection.markNav(name)")


def test_opening_settings_does_not_hold_the_section_it_was_closed_on() -> None:
    opens = _cut(_read("settings.js"), "async function openSettingsModal(", "\n}\n")
    assert opens.index("showSettingsSection.closedOn(section)") < opens.index('$("settings-modal").classList.remove("hidden")')
    shows = _cut(_read("settings.js"), "showSettingsSection.toTop = ", "\n}\n")
    assert "afterFrames(() => setTimeout(() => settingsScroller(name)), 1)" in shows
    whole = _cut(_read("settings.js"), "function showSettingsSection(", "\n}\n")
    assert "settingsScroller(name)" not in whole, "its walk up reads the style of the window just opened"


@needs_node
def test_a_list_with_no_shape_of_its_own_is_not_measured() -> None:
    guess = _cut(_read("page-outline.js"), "const ROW_SHAPES = {", "\n  };\n\n  //: A side column") + "\n};"
    asked = _node(
        """
globalThis.window = globalThis; globalThis.innerWidth = 1280; globalThis.innerHeight = 752;
let asked = 0; globalThis.document = { documentElement: { dataset: {} }, createElement: () => ({ remove() {} }) };
const list = (id) => ({ id, firstChild: null, appendChild: (el) => (asked++, el), get clientWidth() { asked++; return 600; },
  getBoundingClientRect: () => (asked++, { top: 0 }) });
"""
        + guess
        + """
const none = skeletonGuess(list(""), 2), first = asked;
process.stdout.write(JSON.stringify([none, first, skeletonGuess(list("contacts-list"), 2).length, asked]));
"""
    )
    assert asked[:2] == [None, 0], "each card of the dashboard laid the page out to learn that"
    assert asked[2] == 2 and asked[3] > 0


def test_a_new_background_is_sized_without_laying_the_page_out() -> None:
    made = _cut(_read("bg-art-scenes.js"), "async function apart(", "\n  }\n")
    assert "const size = [innerWidth, innerHeight];" in made
    assert not any(read in made for read in ("clientWidth", "offsetWidth", "getBoundingClientRect"))


@needs_node
def test_the_guides_shortcut_puts_the_caret_in_after_the_frame() -> None:
    ask = _cut(_read("help-chat.js"), "function askAtlas(", "\n}\n") + "\n}\n"
    log = _node(
        """
const log = []; let later = null;
const $ = () => ({ focus: () => log.push("focus") });
const afterFrames = (fn) => (later = fn);
"""
        + ask
        + """
askAtlas(""); log.push("the press ends"); later();
process.stdout.write(JSON.stringify(log));
"""
    )
    assert log == ["the press ends", "focus"], "in the press it lays out the sheet the press has just opened"
