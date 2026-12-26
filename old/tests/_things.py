"""things.js (the one table of the kinds of thing, L-general-3334) for a node harness that runs a file reading `thingIcon`.

`THINGS_JS` goes first in the harness's own source; `globalThis` holds the two names, as the page does.
Not named `test_*.py` on purpose, as `_app_js.py`.
"""

from __future__ import annotations

import json
import re

from tests._app_js import JS_DIR

THINGS_JS = "Object.assign(globalThis, (() => { const window = {};\n" + (JS_DIR / "things.js").read_text(encoding="utf-8") + "\nreturn window; })());\n"


def table_kinds(text: str) -> set[str]:
    """The kinds a file's list names: `thingKind.rows("note", …)` and the rows written out (`{ key: "action", …`)."""
    rows = re.findall(r"thingKind\.rows\(([^)]*)\)", text)
    return {k for row in rows for k in re.findall(r'"(\w+)"', row)} | set(re.findall(r'\{ key: "(\w+)"', text))


def openers() -> set[str]:
    """The kinds `openThing` opens (things-open.js)."""
    text = (JS_DIR / "things-open.js").read_text(encoding="utf-8")
    return set(re.findall(r"^    (\w+): ", text.split("const OPENERS = {")[1].split("\n  };")[0], re.M))


def in_context(harness: str) -> str:
    """A harness that runs its files in a `vm` context `ctx`, with the table loaded in that context first."""
    made = "vm.createContext(ctx);"
    assert made in harness
    return harness.replace(made, f"{made}\nvm.runInContext({json.dumps(THINGS_JS)}, ctx);", 1)
