"""The Tasks view's Undo writes only over the text it left: a later edit is kept, and the press says so."""

from __future__ import annotations

import json

import pytest

from tests.test_tasksthree_1222 import _function, _node, frontend_text, needs_node

NOTE = "# Trip\n\n- [ ] Book the ferry\n- [ ] Pack\n"


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/tick", {"done": True}),
        ("/rename", {"new_text": "Book the boat"}),
        ("/priority", {"priority": "high"}),
        ("/delete", {}),
        ("/to-note", {"to_entry": 2}),
    ],
)
def test_every_task_write_answers_the_hashes_its_undo_sends(client, path, body):
    client.post("/entries", json={"content": NOTE})
    client.post("/entries", json={"content": "# Later"})
    saved = client.post(f"/note-tasks/1{path}", json={"line": 2, "text": "Book the ferry", **body}).json()
    for wrote, note in [(saved, 1)] + ([(saved["to"], 2)] if "to" in saved else []):
        client.put(f"/entries/{note}", json={"content": wrote["content"] + "\n\nThe ferry is at nine."})
        late = client.put(f"/entries/{note}", json={"content": wrote["before"], "base_hash": wrote["content_hash"]})
        assert late.status_code == 409
        client.put(f"/entries/{note}", json={"content": wrote["content"]})
        undone = client.put(f"/entries/{note}", json={"content": wrote["before"], "base_hash": wrote["content_hash"]})
        assert undone.status_code == 200 and undone.json()["content_hash"] == wrote["before_hash"]


@needs_node
def test_the_tasks_views_undo_and_redo_send_the_hash_of_the_text_they_replace():
    send = _function(frontend_text("tasks-view.js"), "async function send(")
    put = _function(frontend_text("undo-kit.js"), "function pushEntriesPutUndo(")
    out = _node(
        "const sent = []; let step; const renderRemindersWidget = () => {};\n"
        "const apiJson = async () => ({ before: 'a', content: 'b', before_hash: 'A', content_hash: 'B', reminders: [],"
        " to: { entry_id: 9, before: 'c', content: 'd', before_hash: 'C', content_hash: 'D' } });\n"
        "const loadTasks = async () => {}; const refreshEntries = async () => {}; const listRefocus = () => {}; const $ = () => null;\n"
        "const api = async (path, o) => sent.push([path, JSON.parse(o.body).base_hash]);\n"
        "const pushUndo = (label, undo, redo) => (step = { undo, redo });\n"
        f"{put}\n{send}\n"
        "send({ entry_id: 4 }, '/to-note', { line: 2 }, 'x').then(() => step.undo()).then(() => step.redo()).then(() => console.log(JSON.stringify(sent)));"
    )
    #: Redone target first: a refusal there leaves the task where it was, never in neither note.
    assert json.loads(out) == [["/entries/4", "B"], ["/entries/9", "D"], ["/entries/9", "C"], ["/entries/4", "A"]]


@needs_node
def test_a_refused_undo_says_so_and_leaves_the_stack():
    put = _function(frontend_text("undo-kit.js"), "function pushEntriesPutUndo(")
    out = _node(
        "let step; const pushUndo = (label, undo, redo) => (step = { undo, redo }); const refreshEntries = async () => {}; const toast = { refused: new Set() };\n"
        "const api = async () => { throw Object.assign(new Error('x'), { status: 409, detail: { code: 'edit_conflict' } }); };\n"
        f"{put}\n"
        "pushEntriesPutUndo('x', [{ id: 1, before: {}, after: {} }]);\n"
        "const said = async (run) => run().catch((e) => [e.message, e.refused]);\n"
        "Promise.all([said(step.undo), said(step.redo)]).then((r) => console.log(JSON.stringify(r)));"
    )
    assert json.loads(out) == [["Not undone: the note was edited since.", True], ["Not redone: the note was edited since.", True]]
