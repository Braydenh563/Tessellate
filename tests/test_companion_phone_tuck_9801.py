"""L-general-9801: on a phone's Dashboard no perch was clear of words, and the figure hung over the greeting.

A small tuck over the bottom tabs, at the free end of a full-width row, covers no word.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node runs the chooser")


def _tuck(spots: list[dict]) -> object:
    text = frontend_text("js/avatars-spots.js")
    start = text.index("function nameMarkBuddyBarTuck(")
    indent = text[text.rfind("\n", 0, start) + 1 : start]
    body = text[start : text.index(f"\n{indent}}}\n", start)] + "\n}\n"
    script = (
        "const NMB_WORDS_PX = 40, NMB_TUCK_SHARE = 0.15;"
        "const nameMarkBuddyWordsAt = (tab, spot) => spot.words;"
        + body
        + f"const spots = {json.dumps(spots)};"
        + "console.log(JSON.stringify(nameMarkBuddyBarTuck('dashboard', spots, (spot) => spot.share)?.x ?? null));"
    )
    ran = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert ran.returncode == 0, ran.stderr
    return json.loads(ran.stdout)


def _spot(x: int, words: int, share: float, legs: str = "peek") -> dict:
    return {"x": x, "legs": legs, "words": words, "share": share}


def test_the_first_tuck_over_no_words_and_little_of_a_row_is_taken():
    assert _tuck([_spot(10, 900, 0.08), _spot(314, 0, 0.07)]) == 314


def test_a_tuck_over_most_of_a_button_is_not_taken():
    assert _tuck([_spot(314, 0, 0.6), _spot(218, 64, 0.0), _spot(122, 0, 0.0, legs="")]) is None
