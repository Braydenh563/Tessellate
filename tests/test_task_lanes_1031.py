"""One lane per kind of work, from the server (audit 1031 HR4, HR6, SH3, AR6).

Three client lists said which jobs are "turns a person asked for" (`WATCHED_RUN_KINDS`,
`TASK_TURN_KINDS`, `routes_tasks.WATCHED_KINDS`) and they had drifted: a kind in one was
missing from another. The server now names the lane on every running and finished row
(`jobruns.lane_of`), and the panel, the history fold and the bell read that one field.
"""

from __future__ import annotations

from pathlib import Path
from tests._js_scope import unwrapped

from tessellate.core import jobruns

ROOT = Path(__file__).resolve().parents[1]


def _js(name: str) -> str:
    return (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")


def test_the_lane_table():
    for kind in ("generation", "ai-call", "model-info", "transcription", "ocr", "run", "code-run"):
        assert jobruns.lane_of(kind) == "user", kind
    for kind in ("backup", "reindex", "import", "maintenance", "job-ocr", "autonomous", ""):
        assert jobruns.lane_of(kind) == "background", kind


def test_a_finished_row_carries_its_lane():
    jobruns.clear_finished()
    run = jobruns.Run("ai-call", None, title="Draft title", origin="you")
    run.start()
    run.finish()
    other = jobruns.Run("backup", None, title="Backup", origin="you")
    other.start()
    other.finish()
    rows = {row["kind"]: row for row in jobruns.merged_history([])}
    assert rows["ai-call"]["lane"] == "user"
    assert rows["backup"]["lane"] == "background"
    jobruns.clear_finished()


def test_a_history_entry_from_taskhistory_carries_its_lane():
    rows = jobruns.merged_history(
        [{"kind": "generation", "label": "Chat", "outcome": "completed", "at": "2026-10-31T10:00:00+00:00"}]
    )
    assert rows[0]["lane"] == "user"


def test_a_running_row_carries_its_lane_and_watched_follows_it():
    from tessellate.api import routes_tasks

    jobruns.clear_live()
    run = jobruns.Run("generation", None, title="Answering 'hello'", origin="you")
    run.start()
    try:
        rows = routes_tasks.collect()
        mine = [row for row in rows if row.get("run_id") == run.id]
        assert mine and mine[0]["lane"] == "user" and mine[0]["watched"] is True
        assert all("lane" in row for row in rows)
    finally:
        run.finish()
        jobruns.clear_live()


def test_the_client_keeps_no_copy_of_the_lists():
    tools = _js("ai-tools.js")
    tasks = unwrapped(_js("chat-tasks.js"))
    assert "WATCHED_RUN_KINDS" not in tools + tasks
    assert "TASK_TURN_KINDS" not in tools + tasks
    assert 'item.lane === "user"' in tasks
    assert not hasattr(__import__("tessellate.api.routes_tasks", fromlist=["x"]), "WATCHED_KINDS")


def _node_or_skip():
    import shutil

    import pytest

    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    return node


def test_the_history_fold_reads_the_lane():
    """Run the real `renderTaskHistory` with a tiny DOM: user-lane rows fold, background rows list."""
    import json
    import subprocess

    node = _node_or_skip()
    source = unwrapped(_js("chat-tasks.js"))
    start = source.index("function renderTaskHistory(")
    end = source.index("function taskHistoryRow(")
    script = r"""
const log = { rows: [] };
class El {
  constructor(tag) { this.tag = tag; this.children = []; this.className = ""; this.open = false; this.textContent = ""; this.classList = { toggle() {} }; }
  appendChild(c) { this.children.push(c); return c; }
  append(...c) { this.children.push(...c); }
  replaceChildren(...c) { this.children = c; }
  querySelector() { return null; }
}
const els = { "task-history-box": new El("div"), "task-history": new El("ul") };
globalThis.document = { createElement: (t) => new El(t), getElementById: (id) => els[id] };
globalThis.taskHistoryRow = (item) => { log.rows.push(item.label); return new El("li"); };
""" + source[start:end] + r"""
renderTaskHistory([
  { kind: "generation", label: "Answering hello", outcome: "completed", origin: "you", lane: "user", at: "a" },
  { kind: "ai-call", label: "Draft title", outcome: "completed", origin: "app", lane: "user", at: "b" },
  { kind: "backup", label: "Backup", outcome: "completed", origin: "you", lane: "background", at: "c" },
  { kind: "import", label: "Import failed", outcome: "failed", origin: "you", lane: "background", at: "d" },
]);
const fold = els["task-history"].children.find((c) => c.children[0] && c.children[0].tag === "details");
console.log(JSON.stringify({ rows: log.rows, folded: Boolean(fold) }));
"""
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)
    result = json.loads(done.stdout.strip().splitlines()[-1])
    # Background rows are the list; the two user-lane rows sit in the fold (drawn by taskHistoryRow too).
    assert result["rows"].count("Backup") == 1 and result["rows"].count("Import failed") == 1
    assert result["folded"] is True


def test_the_bell_reads_the_lane_and_drawing_the_pane_no_longer_records():
    """`recordEndings` (boot side, status-tasks.js) is what writes the bell; the Tasks pane's draw must not."""
    import json
    import subprocess

    node = _node_or_skip()
    source = _js("status-tasks.js")
    start = source.index("const TASK_THINGS")  # the words an ending is said in, first in the file
    script = r"""
const log = { bell: [] };
globalThis.jobDurationWords = () => "";
const QUIET_TASK_KINDS = new Set();
globalThis.storedNotifications = () => [];
globalThis.recordNotification = (n) => log.bell.push(n.title);
function noticeTaskTransitions() {}
""" + source[start:] + r"""
noticeTaskTransitions.recordEndings([
  { kind: "generation", label: "Answering hello", outcome: "completed", origin: "you", lane: "user", at: "a" },
  { kind: "ai-call", label: "Draft title", outcome: "completed", origin: "app", lane: "user", at: "b" },
  { kind: "backup", label: "Backup", outcome: "completed", origin: "you", lane: "background", at: "c" },
  { kind: "import", label: "Import", outcome: "failed", origin: "you", lane: "background", at: "d" },
]);
console.log(JSON.stringify({ bell: log.bell }));
"""
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)
    result = json.loads(done.stdout.strip().splitlines()[-1])
    # The answer you watched and the app's own draft call are not announced; a backup you started
    # and a failure are.
    assert result["bell"] == ["Finished: Backup", "Failed: Import"]
    drawn = unwrapped(_js("chat-tasks.js"))
    assert "recordNotification" not in drawn and "settleNotification" not in drawn
