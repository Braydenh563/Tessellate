"""Library Activity reads as a log, in words, and the Bin's tick clears the
card's menu (INBOX 426 z, images 89 to 91).

Measured with `scratchpad/ui-sweeps/libactivity.js` at 1440: in the grid an
activity row's detail was 11px wide (the masonry dealt one-line records into
17rem columns), a settings record read "notificationsmutedexcept_reminders"
(markdown stripped server-side and rendered again client-side), rows with no
detail slid to x 1227 in Rows, and the Bin's tick sat 4px from the ⋯ in the
grid and over the date in Rows. After: 0 narrow previews, keys in words
("Mute notifications except reminders: off"), the tick 6px from the ⋯ and
over nothing in both views. The server half is in tests/test_library.py.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tests._app_js import frontend_text, date_words_js

ROOT = Path(__file__).resolve().parent.parent
LIBRARY = frontend_text("library.js")


def test_activity_is_dealt_into_one_column() -> None:
    body = LIBRARY[LIBRARY.index("function libraryColumnCount"):]
    body = body[: body.index("\n}\n")]
    assert 'if (libraryKind === "activity") return 1;' in body


def test_an_activity_detail_is_plain_text_in_words() -> None:
    card = LIBRARY[LIBRARY.index("function libraryCard"):]
    card = card[: card.index("\nfunction ")]
    assert 'preview.textContent = activityDetailText(shownPreview);' in card
    assert "ACTIVITY_SETTING_NAMES" in LIBRARY


def test_the_tick_stays_out_of_the_menus_corner() -> None:
    # Intent moved with L-world-class-896: the tick used to sit a gap to the
    # left of the menu button; it now sits at the card's left over the icon,
    # so it can never share the menu's corner.
    css = re.sub(
        r"/\*.*?\*/", "", (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8"),
        flags=re.S,
    )
    ticks = re.findall(r"\.library-card-tick\s*\{([^}]*)\}", css)
    placed = [t for t in ticks if "position: absolute" in t]
    assert placed, "no tick placement found"
    for value in placed:
        assert "left:" in value and "right:" not in value, value


JS = ROOT / "frontend" / "js"
LOG = JS / "library-log.js"


def _log(items: list[dict], sort: str = "recent") -> list[dict]:
    stage = (
        "globalThis.window = globalThis; const document = {};"
        f"const $ = () => ({{ value: {json.dumps(sort)} }});"
        "const parseServerTime = (t) => new Date(t); const clockOptions = () => ({ hour12: false });"
    )
    script = stage + date_words_js() + (JS / "things.js").read_text(encoding="utf-8") + LOG.read_text(encoding="utf-8")
    script += f"\nconsole.log(JSON.stringify(libraryLog({json.dumps(items)})));"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(done.stdout)


def _record(title: str, when: str, **more: object) -> dict:
    return {"kind": "activity", "id": when, "title": title, "preview": "", "detail": "the notebook", "entry_id": None, "updated_at": when, **more}


def test_the_log_stands_under_days_and_says_a_repeat_once() -> None:
    rows = _log([
        _record("Unlocked the notebook", "2020-03-02T10:03:00"),
        _record("Unlocked the notebook", "2020-03-02T10:02:00"),
        _record("Created a note", "2020-03-02T10:01:00", entry_id=4),
        _record("Created a note", "2020-03-02T10:00:00", entry_id=5),
        _record("Unlocked the notebook", "2020-03-01T09:00:00"),
    ])
    assert [bool(r.get("day")) for r in rows] == [True, False, False, False, True, False]
    assert rows[1]["detail"] == "2 times" and rows[1]["clock"] == "10:03"
    assert rows[2]["detail"] == rows[5]["detail"] == ""


def test_sorted_by_name_the_log_has_no_days() -> None:
    assert not any(r.get("day") for r in _log([_record("A", "2020-03-02T10:00:00")], "az"))


def test_a_record_is_a_row_like_any_other() -> None:
    """The bordered card with a grey stripe down its side is gone, not restyled."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert ".library-activity .library-card-title" not in css


def test_an_empty_bin_says_so_once() -> None:
    bars = LIBRARY.split("function renderLibraryContextBars() {")[1].split("\n}\n")[0]
    assert 'libraryKind === "archived" && count > 0' in bars and "The bin is empty" not in bars
