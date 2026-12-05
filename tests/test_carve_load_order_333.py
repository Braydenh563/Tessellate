"""Carved files must load before their first caller (PR 333 E2E: two pageerrors).

`settings-find.js` (the palette's settings rows) calls `settingsSectionText` at
its first scan, and the palette loads only the `settingsUi` pack, so the
function must ship in that pack. The companion's click notice must be installed
by the file that defines `nameMarkBuddyNotice`: the characters pack loads file
by file, and a click between two files threw.

Reads source text because which files a lazy pack loads, and in what order, is the
pack list in app.js and lazy-entries.js; no Python unit runs the browser's loader.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _pack(name: str) -> list[str]:
    for path in (JS / "app.js", JS / "lazy-entries.js"):
        found = re.search(rf"\b{name}: \[([^\]]*)\]", path.read_text(encoding="utf-8"))
        if found:
            return re.findall(r'"/js/([^"]+)"', found.group(1))
    raise AssertionError(f"no pack {name}")


def test_settings_section_text_ships_with_settings_find():
    files = _pack("settingsUi")
    defining = [f for f in files if "function settingsSectionText(" in (JS / f).read_text(encoding="utf-8")]
    assert defining, files
    assert files.index(defining[0]) < files.index("settings-find.js")


def test_click_notice_is_installed_where_notice_is_defined():
    work = (JS / "avatars-work.js").read_text(encoding="utf-8")
    notice = (JS / "avatars-notice.js").read_text(encoding="utf-8")
    assert "K.nameMarkBuddyNotice(" not in work
    assert re.search(r'addEventListener\("pointerdown"[\s\S]{0,200}nameMarkBuddyNotice\(', notice)
