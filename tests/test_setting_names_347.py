"""Source text: the toast wording is drawn in a browser; this pins that no synced key shows as an abbreviation.

A saved-setting toast read "BgArt: on to off" (L-ui-modernisation-347):
`settingName` splits a key on its capitals and dashes, so an abbreviation
("bg", "wb", "ui") came out as a word nobody says. Every key the app mirrors
to the server needs a display name when its split has a word of one or two letters.
"""

from __future__ import annotations

import re
from pathlib import Path

FRONT = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _keys() -> set[str]:
    text = (FRONT / "ai-tools.js").read_text(encoding="utf-8")
    keys: set[str] = set()
    for name in ("OVERRIDABLE_KEYS", "MIRRORED_UI_EXTRAS"):
        body = re.search(name + r" = \[(.*?)\];", text, re.S).group(1)
        keys |= set(re.findall(r'"([A-Za-z_-]+)"', re.sub(r"//[^\n]*", "", body)))
    return keys | {"bgArt"}


def test_a_synced_key_with_an_abbreviation_has_a_display_name():
    """Source text: `settingName` runs in the browser; the keys and the table are source."""
    text = (FRONT / "settings-data.js").read_text(encoding="utf-8")
    table = re.search(r"const SETTING_NAMES = \{(.*?)\};", text, re.S).group(1)
    named = set(re.findall(r'"?([A-Za-z_-]+)"?:\s*"', table))
    bare = []
    for key in sorted(_keys()):
        words = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", key).replace("-", " ").replace("_", " ").split()
        if any(len(word) <= 2 for word in words) and key not in named:
            bare.append(key)
    assert not bare, f"no display name in SETTING_NAMES: {bare}"
