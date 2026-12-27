"""An act card for a pin, an archive or a tag ends when the act is taken back somewhere else (L-general-4505).

It offered Undo for a pin the note itself had already lost, and pressing it did nothing but say so. The card asks
`GET /entries/now` where its notes stand and compares that with what its own Undo would leave."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import script_file_text


def _note(client, words="Water the plants", **extra) -> int:
    made = client.post("/entries", json={"content": words, **extra})
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


def _now(client, *ids, **kwargs) -> dict:
    answer = client.get("/entries/now", params={"ids": ",".join(map(str, ids))}, **kwargs)
    assert answer.status_code == 200, answer.text
    return {row["id"]: row for row in answer.json()}


def _act(client, name, arguments) -> list[dict]:
    ran = client.post("/chat/command/run", json={"steps": [{"name": name, "arguments": arguments}]})
    assert ran.status_code == 200, ran.text
    return ran.json()["undo"]


def test_pinned_archived_tagged_binned_and_purged_are_each_said(client):
    one = _note(client, tags=["home"])
    assert _now(client, one)[one] == {"id": one, "gone": False, "pinned": False, "archived": False, "tags": ["home"]}
    _act(client, "pin_note", {"note_id": one, "pinned": True})
    _act(client, "archive_note", {"note_ids": [one]})
    now = _now(client, one)[one]
    assert (now["pinned"], now["archived"]) == (True, True)
    client.delete(f"/entries/{one}")
    assert _now(client, one)[one]["gone"] is True
    client.delete(f"/entries/{one}/purge")
    assert _now(client, one)[one]["gone"] is True


def test_the_open_space_does_not_make_another_spaces_note_look_gone(client):
    one = _note(client)
    space = client.post("/spaces", json={"name": "Elsewhere"}).json()["id"]
    assert _now(client, one, headers={"X-Workspace-ID": space})[one]["gone"] is False


def test_a_locked_private_note_is_not_spoken_of(client, monkeypatch):
    from tessellate.core import deps, vault
    from tessellate.core.database import Entry

    one = _note(client, "A secret", tags=["hidden"])
    with deps.get_db().session() as session:
        session.get(Entry, one).is_private = True
        session.commit()
    monkeypatch.setattr(vault, "key", lambda: None)
    assert _now(client, one) == {}


def test_ids_that_are_not_ids_are_passed_over(client):
    one = _note(client)
    assert list(_now(client, "x", "", one, one, "9" * 40, "\u0663")) == [one]


def test_undoing_a_tag_keeps_the_words_written_since(client):
    one = _note(client, tags=["home"])
    undo = _act(client, "tag_note", {"note_id": one, "add": ["garden"]})
    client.put(f"/entries/{one}", json={"content": "Water the plants and the herbs"})
    ran = client.post("/chat/command/run", json={"steps": undo})
    assert ran.status_code == 200, ran.text
    after = client.get(f"/entries/{one}").json()
    assert after["tags"] == ["home"]
    assert after["content"] == "Water the plants and the herbs"


PIN = {"name": "pin_note", "arguments": {"note_id": 1, "pinned": False}}
ARCHIVE = {"name": "archive_note", "arguments": {"note_ids": [1, 2], "archived": False}}
TAG = {"name": "edit_note", "arguments": {"note_id": 1, "tags": ["b", "a"]}}


def _row(id=1, **over):  # noqa: A002
    return {"id": id, "gone": False, "pinned": True, "archived": True, "tags": ["a", "b", "new"], **over}


@pytest.mark.skipif(shutil.which("node") is None, reason="node runs the page's own function")
@pytest.mark.parametrize(
    ("step", "rows", "over"),
    [
        (PIN, [_row()], False),
        (PIN, [_row(pinned=False)], True),
        (PIN, [_row(pinned=False, gone=True)], False),
        (PIN, [], False),
        (ARCHIVE, [_row(archived=False), _row(2)], False),
        (ARCHIVE, [_row(archived=False), _row(2, archived=False)], True),
        (TAG, [_row()], False),
        (TAG, [_row(tags=["a", "b"])], True),
        ({"name": "edit_note", "arguments": {**TAG["arguments"], "content": "x"}}, [_row(tags=["a", "b"])], False),
    ],
)
def test_a_card_is_over_when_its_notes_stand_as_its_undo_leaves_them(step, rows, over):
    source = script_file_text("reminder-follow.js")
    body = source[source.index("  function standsAs(") : source.index("  //: A card in Ask")]
    asked = f"console.log(standsAs({json.dumps(step)}, new Map({json.dumps(rows)}.map((r) => [r.id, r]))));"
    out = subprocess.run(["node", "-e", body + asked], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) is over


@pytest.mark.skipif(shutil.which("node") is None, reason="node runs the page's own function")
@pytest.mark.parametrize(
    ("now", "over"),
    [
        ({"done": False, "due_at": "2027-01-07T01:00:00Z"}, False),  # ticked: it stands at its next time
        ({"done": False, "due_at": "2027-01-14T01:00:00Z"}, False),  # and ticked again since, somewhere else
        ({"done": False, "due_at": "2026-12-31T01:00:00Z"}, True),  # moved back: the tick was taken back
    ],
)
def test_a_repeating_reminder_just_ticked_is_not_said_to_be_undone(now, over):
    js = script_file_text("reminder-follow.js")
    start = js.index("  followReminder.card = function")
    body = js[start : js.index("\n  };\n", start) + 5]
    steps = [{"name": "complete_reminder", "arguments": {"reminder_id": 7}}]
    inverse = [{"name": "snooze_reminder", "arguments": {"reminder_id": 7, "due_at": "2026-12-31T01:00:00+00:00"}}]
    page = (
        f"let told = false; const followReminder = (id, el, tell) => tell({json.dumps(now)}); const acts = new Set();"
        f"{body} followReminder.card({json.dumps(steps)}, {{}}, {json.dumps(inverse)}, () => {{ told = true; }}); console.log(told);"
    )
    out = subprocess.run(["node", "-e", page], capture_output=True, text=True, timeout=30)
    assert out.stdout.strip() == str(over).lower(), out.stderr
