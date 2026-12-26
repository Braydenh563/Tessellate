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
