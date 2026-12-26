"""An undo-kit stand-in answers with a promise until its bundle has loaded.

A caller that keeps the result and calls `.undo()` on it gets "undo is not a function" on the first use of a session
(the file viewer's and the selection-to-note toasts did), so a kept or returned result is awaited.
"""

import re

from tests._app_js import JS_DIR


def test_a_kept_undo_action_is_awaited() -> None:
    table = re.search(r"undoKit: \[([^\]]+)\]", (JS_DIR / "app.js").read_text(encoding="utf-8"))
    names = "|".join(re.findall(r'"(\w+)"', table.group(1)))
    kept = re.compile(rf"(?:=(?!>)|\breturn)\s*(?:{names})\(")
    found = [
        f"{path.name}:{number}: {line.strip()}"
        for path in sorted(JS_DIR.glob("*.js"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if kept.search(line) and not line.lstrip().startswith("//")
    ]
    assert not found, "await these:\n" + "\n".join(found)
