"""Source text: a script that throws as it loads needs a browser to see, and pytest has none, so this reads the names.

A script that hands out its functions names only functions that exist.

2026-12-22: a merge brought back `Object.assign(snoozeReminderTo, { askOutcome: askReminderOutcome, ... })`
after `askReminderOutcome` had moved to `reminder-triage.js` under another name. `reminder-edit.js` then
threw as it loaded, so New reminder and Edit did nothing, and no test said so."""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
_HANDED_OUT = re.compile(r"^  Object\.assign\([\w.]+, \{ ([\w$, :]+) \}\);$", re.M)
_DECLARED = re.compile(r"\b(?:function\*?|const|let|var|class)\s+([\w$]+)")


def _missing(sources: dict[str, str]) -> list[str]:
    known = {name for text in sources.values() for name in _DECLARED.findall(text)} | {"true", "false", "null", "undefined"}
    handed = [(file, pair.rsplit(":", 1)[-1].strip()) for file, text in sources.items()
              for names in _HANDED_OUT.findall(text) for pair in names.split(",")]
    assert handed
    return [f"{file}: {name}" for file, name in handed if name and not name.isdigit() and name not in known]


def test_every_name_a_script_hands_out_is_declared():
    assert _missing({path.name: path.read_text(encoding="utf-8") for path in sorted(JS.glob("*.js"))}) == []


def test_the_check_sees_a_name_that_moved_away():
    assert _missing({"a.js": "function kept() {}\n  Object.assign(host, { gone: movedAway, kept });\n"}) == ["a.js: movedAway"]
