"""Source text: a forced layout shows only in a Chromium trace, which the unit suite does not run.

No script forces the page's style and layout while it loads (L-world-class-2442).

Measured with a Chromium trace at 4x CPU: evaluating shell-reminders.js and settings.js forced 7 ms of
style and layout (median of 6 boots, 68 ms the worst), and none after. The first forced pass was not a
box read but `document.fonts.ready`: Chromium settles the document's style and layout to answer it.
"""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _code(name: str) -> str:
    text = (JS / name).read_text(encoding="utf-8")
    return re.sub(r"(?m)(^|\s)//.*$", "", text)


def test_no_script_reads_fonts_ready_unless_a_font_is_loading() -> None:
    """While a face is loading the promise is pending and the read is free; settled, it is a forced layout.
    `loadingdone` says the same thing and costs nothing."""
    found = []
    for path in sorted(JS.glob("*.js")):
        for line in _code(path.name).splitlines():
            if re.search(r"fonts\??\.ready", line) and 'document.fonts?.status === "loading"' not in line:
                found.append(f"{path.name}: {line.strip()[:100]}")
    assert not found, found


def test_the_tab_strip_is_first_measured_in_a_frame_not_at_load() -> None:
    shell = _code("shell-reminders.js")
    assert not re.search(r"(?m)^syncTabOverflowFade\(", shell), "a top-level call reads the header at load"
    assert re.search(r"(?m)^resizeNextFrame\(tabBarJob\);", shell), "the first sync is asked for, a frame on"
    assert 'addEventListener?.("loadingdone", () => resizeNextFrame(tabBarJob))' in shell, "a late webfont re-measures"
