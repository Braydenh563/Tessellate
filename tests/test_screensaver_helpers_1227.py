"""Source text: a scene calls most drawing helpers only on some rolls of the dice, so running one proves little.

Two branches met here (2026-12-27): one took a helper out, the other's new scene still called it, the merge said
nothing, and the scene died in its first frame.
"""

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def test_every_drawing_helper_a_scene_calls_is_there():
    given = frontend_text("js/screensaver-paint.js").split("window.screensaverPaint = {", 1)[1].split("}", 1)[0]
    files = sorted((ROOT / "frontend" / "js").glob("screensaver*.js"))
    text = {path.name: path.read_text(encoding="utf-8") for path in files}
    have = set(re.findall(r"\w+", given)) | {
        name for code in text.values() for name in re.findall(r"(?:screensaverPaint|\bP)\.(\w+)\s*=[^=]", code)
    }
    missing = {
        (name, helper)
        for name, code in text.items()
        if re.search(r"\bP = (?:window\.)?screensaverPaint\b", code)
        for helper in re.findall(r"\bP\.(\w+)", code)
        if helper not in have
    }
    assert not missing
