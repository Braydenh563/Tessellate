"""Source text: L-ui-modernisation-4, "Shorten the lock setup note and rename
its button" (scratchpad/first-run-472.md row 9: "A 5-line, 12px paragraph
under the field (73 words) and "Set password & start" with an ampersand").
Measured in the app after: 36px, two lines, at 1440 and 390 (see the ledger
row's evidence)."""
import re
from pathlib import Path

from tessellate.core import limits
from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parents[1]


def test_setup_note_is_one_short_line():
    html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
    #: The page writes the app's own limit into the words, so they are read as a person reads them: filled in.
    note = re.search(r'<p id="lock-setup-note"[^>]*data-limit-text="([^"]*)"', html).group(1)
    note = note.replace("{password_min}", str(limits.PASSWORD_MIN))
    assert len(note.split()) <= 20, note
    #: L-ui-modernisation-494 said the floor as the error does ("at least 8 characters"), one way on the card.
    assert f"at least {limits.PASSWORD_MIN} characters" in note and "Private notes" in note
    #: Audit b3: nothing said a forgotten password without the key loses them.
    assert "without a recovery key" in note


def test_setup_button_has_no_ampersand():
    src = app_js_text()
    assert '"Set password and start"' in src
    assert "Set password &" not in src
