"""Source text: the button and its toast exist only in the browser.

L-general-3200: leaving a changed note for another offers Save and open beside Discard.

Runs the page's own function in node with stubs; no browser runs in this suite."""

import json
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _run(script: str):
    source = (JS / "note-edit-panels.js").read_text()
    start = source.index("  async function noteFormMayClose(")
    fn = source[start : source.index("\n  }\n", start) + 4]
    stubs = """
let noteFormDirty = true, saves = 0, saveWorks = true, answer, seen;
const appState = { get: () => 1 }, toast = () => {};
const renderEditForm = { saving: null, save: async () => { saves += 1; if (saveWorks) noteFormDirty = false; else throw new Error("no"); } };
const window = { renderEditForm };
const confirmDialog = async (message, options) => { seen = options; return answer; };
"""
    out = subprocess.run(["node", "-e", f"{stubs}{fn}\n(async () => {{{script}}})();"], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_opening_another_note_offers_save_and_open():
    got = _run(
        """
  answer = "alt"; const may = await noteFormMayClose({ opening: true });
  console.log(JSON.stringify([seen.alt, may, saves]));
"""
    )
    assert got == ["Save and open", True, 1]


def test_a_save_that_fails_keeps_the_form():
    got = _run(
        """
  saveWorks = false; answer = "alt"; const may = await noteFormMayClose({ opening: true });
  console.log(JSON.stringify([may, noteFormDirty]));
"""
    )
    assert got == [False, True]


def test_cancel_and_escape_offer_no_save():
    """Nothing is being opened there, so there is nothing to "save and open"."""
    got = _run(
        """
  answer = false; const may = await noteFormMayClose();
  console.log(JSON.stringify([seen.alt || null, may, saves]));
"""
    )
    assert got == [None, False, 0]
