"""Source text: a chord the app typed reads as a Mac writes it (L-general-8602).

Keys that can be rebound are painted from the table (tests/test_shortcut_words.py). The keys no one can change
are typed as "Ctrl+Z" in markup, scripts and the Guide, so one rewrite shows them as ⌘Z: in the page over the
app's own words (never a person's writing), and on the server over the help text."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.core import shortcut_keys

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
CASES = {
    "Undo (Ctrl+Z)": "Undo (⌘Z)",
    "Ctrl+Shift+G groups": "⇧⌘G groups",
    "Alt+Up or Alt+Down": "⌥Up or ⌥Down",
    "Ctrl click to pick": "⌘ click to pick",
    "Ctrl+click opens": "⌘click opens",
    "Ctrl/Cmd+Enter saves": "⌘Return saves",
    "Zoom: Ctrl+0.": "Zoom: ⌘0.",
    "Control the list": "Control the list",
    "Ctrl+Shift+; adds the time": "⇧⌘; adds the time",
    "Ctrl+; dates, Ctrl+, sets": "⌘; dates, ⌘, sets",
    "AutoCtrl notes": "AutoCtrl notes",
}


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_rewrites_typed_chords_on_a_mac_only():
    prefs = (JS / "prefs.js").read_text(encoding="utf-8")
    label = prefs[prefs.index("const SHORTCUT_MAC =") : prefs.index("//: **The one plural helper**")]
    rewrite = (JS / "mac-chords.js").read_text(encoding="utf-8")
    for platform, want in (("MacIntel", list(CASES.values())), ("Win32", list(CASES))):
        script = f"""
const navigator = {{ platform: {json.dumps(platform)} }}; const prefs = {{}};
{label}
if (SHORTCUT_MAC) {{ {rewrite} }}
process.stdout.write(JSON.stringify({json.dumps(list(CASES))}.map((text) => (SHORTCUT_MAC ? prefs.chordsIn(text) : text))));
"""
        done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout) == want


def test_the_help_reads_the_same_way():
    for header, want in (("mac ", list(CASES.values())), ("", list(CASES))):
        with shortcut_keys.scope(header):
            assert [shortcut_keys.fill(text) for text in CASES] == want


def test_a_persons_own_writing_is_never_rewritten():
    watch = (JS / "mac-chords.js").read_text(encoding="utf-8")
    for keeps in ("[contenteditable]", ".cm-editor", "textarea"):
        assert keeps in watch


def test_an_unchanged_string_is_never_written_back():
    """A write that changes nothing wakes the observer again: the tab froze on a notice saying "AutoCtrl"."""
    watch = (JS / "mac-chords.js").read_text(encoding="utf-8")
    assert "if (now !== was) el.setAttribute" in watch and "if (now !== node.data) node.data = now" in watch


def test_one_file_rewrites_a_chord_and_it_reads_the_help_and_a_key_cap():
    """L-general-8602: settings-wiring.js had a second rewriter with its own pattern. What it covered (the help lists in
    the markup, and a cap holding one key) is here now."""
    others = [p.name for p in JS.glob("*.js") if p.name != "mac-chords.js" and "(?:Ctrl|Alt|Shift)" in p.read_text(encoding="utf-8")]
    assert others == []
    watch = (JS / "mac-chords.js").read_text(encoding="utf-8")
    assert ".help-body" in watch and 'el?.localName === "kbd" && SHORTCUT_MAC_SYMBOLS[node.data]' in watch


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_note_title_inside_a_tooltip_keeps_its_own_chord():
    """Driven 2026-12-26: "Edit this note: Press Ctrl+Z to undo" read as a Command key the person never wrote."""
    prefs = (JS / "prefs.js").read_text(encoding="utf-8")
    label = prefs[prefs.index("const SHORTCUT_MAC =") : prefs.index("//: **The one plural helper**")]
    script = f"""
const navigator = {{ platform: "MacIntel" }}; const prefs = {{}};
{label}
{(JS / "mac-chords.js").read_text(encoding="utf-8")}
process.stdout.write(JSON.stringify([
  prefs.chordsIn("Edit this note: Press Ctrl+Z to undo (Ctrl+E)", "Press Ctrl+Z to undo"),
  prefs.chordsIn("Undo (Ctrl+Z)", "Undo"),
]));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == ["Edit this note: Press Ctrl+Z to undo (⌘E)", "Undo (⌘Z)"]
    watch = (JS / "mac-chords.js").read_text(encoding="utf-8")
    assert "prefs.chordsIn(was, (el.closest(" in watch
    assert watch.index("text(walk.currentNode)") < watch.index("names.forEach((name) => attribute(el, name))")
