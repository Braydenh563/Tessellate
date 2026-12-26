"""The writing desk is warmed 3 s after boot, lock screen or not (app.js), so what it asks the server waits for unlock.

Source text: a browser is what shows the two refused requests (measured in Chromium and WebKit, 9 s at the lock
screen: GET /kept-words and GET /guides answered 401, and the guide picker stayed empty); the words are what hold it.
"""

from pathlib import Path

DESK = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "writing-desk.js").read_text(encoding="utf-8")


def test_the_desk_asks_the_server_only_once_unlocked():
    hooks = [line.strip() for line in DESK.splitlines() if line.strip().startswith('onSurface("notes"')]
    assert len(hooks) == 2
    assert all(line.startswith('onSurface("notes", () => whenUnlocked(') for line in hooks)
