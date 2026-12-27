"""A board showing in one window is read afresh when it is looked at again.

The boards' BroadcastChannel reaches only the same browser's tabs. With words typed on a phone (or in the app's own
window beside a browser tab), moving that card on the board still showing saved its old words back over them: every
board save sends the whole item.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


def _asks(**state) -> list:
    source = (JS_DIR / "whiteboard-history.js").read_text(encoding="utf-8")
    start = source.index("  function wbLookedAtAgain() {")
    body = source[start : source.index("\n  }\n", start) + 4]
    state = {"hidden": False, "shown": True, "dragging": False, "typing": False, **state}
    script = (
        f"const s = {json.dumps(state)}, asked = [], window = {{ currentBoardId: 3 }};\n"
        "const view = { getClientRects: () => (s.shown ? [1] : []), contains: (el) => Boolean(el) };\n"
        "const document = { hidden: s.hidden, activeElement: { closest: () => (s.typing ? {} : null) } };\n"
        "const $ = () => view, wbGesture = s.dragging ? { move: true } : null;\n"
        "const wbChangeFromElsewhereSoon = (board, from) => asked.push([board, from]);\n"
        f"{body}\nwbLookedAtAgain();\nconsole.log(JSON.stringify(asked));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(out.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_board_looked_at_again_is_read_and_never_under_a_drag_or_a_box_being_typed_in():
    assert _asks() == [[3, "Another window"]]
    for state in ({"hidden": True}, {"shown": False}, {"dragging": True}, {"typing": True}):
        assert _asks(**state) == [], state


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_board_change_waiting_for_the_server_is_not_thrown_away_by_the_lock():
    """After a restart the first send answers 401: that dropped the change as "refused", and a new drawing left the board."""
    source = (JS_DIR / "whiteboard-instances.js").read_text(encoding="utf-8")
    app = (JS_DIR / "app.js").read_text(encoding="utf-8")
    parts = [next(one for one in app.splitlines() if one.startswith("api.later = "))]
    for head in ("  function add(job) {", "  function hold(err, kind, item", "  async function sendAll() {"):
        start = source.index(head)
        parts.append(source[start : source.index("\n  }\n", start) + 4])
    script = (
        "const api = {}, jobs = [], sent = { landed: 0 }, said = [], window = {};\n"
        "const say = () => {}, keepCopy = () => {}, toast = (t) => said.push(t), flush = () => {}, plural = () => '';\n"
        "const newKey = () => 'k', spaceOf = () => 'default', activeSpaceId = () => 'default';\n"
        "const locked = Object.assign(new Error('Locked'), { status: 401, isLockout: true });\n"
        "const sendOne = async () => { throw locked; }, refused = () => { throw new Error('dropped'); };\n"
        "const document = { querySelectorAll: () => [] }, dismissToast = () => {}, wbScheduleRender = () => {};\n"
        + "\n".join(parts)
        + "\nconst held = hold(locked, 'object', { id: 1 });\n"
        "sendAll().then(() => console.log(JSON.stringify([held, jobs.length, said])));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout) == [True, 1, []]


def test_unsent_board_changes_are_not_lost_to_a_close_or_a_lock():
    """Source text: the reload is a whole page going. Closing the tab asks first; a lock loads the page afresh only
    once every held change is in the sealed copy (`outbox.settled`; `test_wb_offline_outbox.py` shows it running)."""
    source = (JS_DIR / "navigation.js").read_text(encoding="utf-8")
    close = source[source.index('window.addEventListener("beforeunload"') :][:600]
    assert "window.wbInstances?.outbox.size" in close
    assert "window.wbInstances?.outbox.settled()" in (JS_DIR / "vault-unlock.js").read_text(encoding="utf-8")
