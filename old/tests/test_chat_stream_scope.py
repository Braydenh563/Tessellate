"""Source text: a missing destructure only throws after a 5 s model silence in a real browser turn.

Each stream handler group in chat-turn-stream.js reads the turn's shared
names from `t`; a name used bare but not destructured is a ReferenceError at
run time (deep audit 1212 harness row 1: `viewing` in onWaiting threw "viewing
is not defined" on the first 5 s heartbeat and saved an empty turn)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STREAM = (ROOT / "frontend/js/chat-turn-stream.js").read_text(encoding="utf-8")
TURN = (ROOT / "frontend/js/chat-turn.js").read_text(encoding="utf-8")


def _turn_names() -> set[str]:
    m = re.search(r"Object\.assign\(t, \{(.*?)\}\);", TURN, re.S)
    assert m, "chat-turn.js no longer assigns the turn's names to t"
    body = re.sub(r"\{[^{}]*\}", "", m.group(1))
    body = re.sub(r"\([^()]*\)", "", body)
    return {n.strip().split(":")[0].strip() for n in body.split(",") if re.fullmatch(r"\s*\w+\s*", n.split(":")[0])}


def _groups() -> list[tuple[str, set[str], str]]:
    starts = [(m.start(), m.group(1)) for m in re.finditer(r"^\s{4}(onStream\w+)\(t\) \{", STREAM, re.M)]
    out = []
    for i, (at, name) in enumerate(starts):
        body = STREAM[at : starts[i + 1][0] if i + 1 < len(starts) else len(STREAM)]
        d = re.search(r"const \{([^}]*)\} = t;", body)
        out.append((name, {x.strip() for x in d.group(1).split(",")} if d else set(), body))
    return out


def test_every_bare_turn_name_is_destructured():
    names = _turn_names()
    assert "viewing" in names
    for group, taken, body in _groups():
        code = re.sub(r"//.*", "", body)
        code = re.sub(r"`[^`\\]*(?:\\.[^`\\]*)*`|\"[^\"\\]*(?:\\.[^\"\\]*)*\"|'[^'\\]*(?:\\.[^'\\]*)*'", "''", code)
        bare = {n for n in names if re.search(rf"(?<![\w.$]){n}\b(?!\s*:)", code)}
        missing = sorted(bare - taken - {"t"})
        assert not missing, f"{group} uses {missing} without taking them from t"
