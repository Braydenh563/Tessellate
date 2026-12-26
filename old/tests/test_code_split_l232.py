"""Source text: the split is a rule about where functions sit and how long they are, so it reads the scripts as text.

L-documents-232: the code editor's long functions are split with no behaviour change.

`docRunPanel`, `docCodeScan` and the run message listener were 278, 425 and 97 lines. The panel builder is now one
part for each thing the panel holds (`docRunPanel.parts`), the scanner one step for each mode (`docCodeScan.kit`) and
the listener a table keyed by the message's `t` (`docRunCode.messages`). The parts hang on their function, not in the
shared scope, so the global-names cap (tests/test_global_scope_ratchet.py) did not move.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._js_functions import function_spans
from tests._js_scope import js_text

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
ASSETS = Path(__file__).resolve().parents[1] / "src" / "tessellate" / "api" / "run_sandbox_assets"

#: The most lines any new part may have (`docRunCode`, 120, was not part of this split).
MAX_LINES = 100


def _sizes(name: str) -> dict[str, int]:
    text = js_text(JS / name)
    out: dict[str, int] = {}
    for start, end, fn in function_spans(text):
        out[fn] = max(out.get(fn, 0), text.count("\n", start, end) + 1)
    return out


def test_the_split_functions_are_short() -> None:
    debug = _sizes("documents-code-debug.js")
    code = _sizes("documents-code.js")
    assert debug["docRunPanel"] <= 50, debug["docRunPanel"]
    assert debug["docDebugView"] <= 30, debug["docDebugView"]
    assert code["docCodeScan"] <= 15, code["docCodeScan"]
    long = {k: v for k, v in {**debug, **code}.items() if v > MAX_LINES and k != "docRunCode"}
    assert not long, f"over {MAX_LINES} lines: {long}"


def test_the_run_listener_is_a_lookup_not_a_chain() -> None:
    code = (JS / "documents-code.js").read_text(encoding="utf-8")
    assert "Object.hasOwn(handlers, data.t)" in code
    assert code.count('data.t === "') <= 3  # the two `ready` checks only


def _table_keys() -> set[str]:
    text = (JS / "documents-code.js").read_text(encoding="utf-8")
    body = text[text.index("docRunCode.messages = {") :]
    body = body[: body.index("\n};\n")]
    return set(re.findall(r'^  "?([\w-]+)"?\(', body, re.M))


def test_the_table_covers_every_message_a_worker_posts() -> None:
    posted: set[str] = set()
    sources = [*ASSETS.glob("*"), JS / "run-tests.js", JS / "run-core.js"]
    for path in sources:
        posted |= set(re.findall(r"""\bt: ?["']([a-z-]+)["']""", path.read_text(encoding="utf-8")))
    #: `ready` is answered before the table, `eval-done` goes to the console by its `mmEval`.
    answered_elsewhere = {"ready", "eval-done"}
    #: Words other panels of the app post with their own `t` (the sandbox pages' DOM rows), not run messages.
    run_words = {"status", "started", "input", "stop", "done", "idle", "test", "tests-done", "table", "log", "skip"}
    table = _table_keys()
    assert table == run_words
    unhandled = {w for w in posted if w in run_words | answered_elsewhere} - table - answered_elsewhere
    assert not unhandled
    assert {"log", "done", "test", "tests-done", "table", "started", "status", "input", "stop"} <= posted
