"""Source text: a forced layout is a timing, which no unit test can see; the
switch is measured in the setswitch sweep (L-ui-modernisation-505).

A Settings pane switch asks "is it drawn" with
`checkVisibility`, never `offsetParent`.

`offsetParent` lays the page out when layout is dirty, and a pane switch has
just toggled 21 sections; `checkVisibility` answers from style. The job-line
refresh that runs on every switch also walked the whole document with an
attribute selector (13 ms of a 4x switch, CPU profile 2026-12-21); the lines
all carry `.job-line`, whose live list is a lookup.
"""

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _code(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("//"))


def test_settings_scripts_read_no_offset_parent():
    hits = [
        f"{p.name}:{n}"
        for p in sorted(JS.glob("settings*.js"))
        for n, line in enumerate(_code(p.read_text()).splitlines(), 1)
        if re.search(r"\.offsetParent\b", line) and "offsetTop" not in line
    ]
    assert hits == [], hits


def test_job_line_refresh_uses_the_live_class_list():
    text = (JS / "settings.js").read_text()
    body = text[text.index("async function refreshJobRuns"):]
    body = body[: body.index("\n}\n")]
    assert 'getElementsByClassName("job-line")' in body
    assert "querySelectorAll" not in body
    assert "checkVisibility" in body
