"""Source text: the reaction tables are data in the page's script, and the desk must hold the same names and pauses.

L-general-8500: what the person does in the app, answered by the in-app companion and the desk one alike.

The page's table (`NMB_DEEDS`, avatars-work.js) is run in Node; the server's names are the routes' own answers.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from tessellate.core import companion_events as ce
from tessellate.core.overlay import extras

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
WORK = (JS / "avatars-work.js").read_text(encoding="utf-8")
MIND = (JS / "avatars-mind.js").read_text(encoding="utf-8")
BUILD = (JS / "avatars-build.js").read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def _fresh_ring():
    ce.reset()
    yield
    ce.reset()


def _table() -> str:
    start = WORK.index("  const NMB_DEEDS = [")
    return WORK[start:WORK.index("  function nameMarkBuddyDid(")]


def _asked(calls: list[list]) -> list:
    code = _table() + f"\nconsole.log(JSON.stringify({json.dumps(calls)}.map((c) => nameMarkBuddyDeed(...c)?.[2] || '')));"
    done = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(done.stdout)


def test_the_page_knows_each_deed_by_its_request():
    calls = [
        ["PUT", "/reminders/4", '{"done": true}'],
        ["PUT", "/reminders/4", '{"done":false}'],
        ["PUT", "/reminders/4", '{"due_at":"x"}'],
        ["PUT", "/reminders/4", '{"done": true, "restore": true}'],
        ["POST", "/reminders/4/complete"],
        ["POST", "/entries/9/links"],
        ["DELETE", "/entries/9/links"],
        ["POST", "/backups"],
        ["POST", "/backups/restore"],
        ["POST", "/entries/9/restore"],
        ["POST", "/documents/3/restore"],
        ["POST", "/whiteboard/boards"],
        ["POST", "/documents"],
        ["GET", "/documents"],
    ]
    assert _asked(calls) == [
        "reminder_done", "", "", "", "reminder_done", "notes_linked", "", "backup_made", "", "brought_back", "brought_back",
        "board_made", "document_made", "",
    ]


def test_the_two_companions_know_the_same_deeds_with_the_same_pauses():
    page = set(re.findall(r'\], "(\w+)"|/, "(\w+)", "', _table()))
    page = {a or b for a, b in page}
    assert page == set(ce.DEEDS)
    for kind in page:
        cool = re.search(rf"^    {kind}: \{{ cool: (\d+),", MIND, re.M)
        assert cool and int(cool.group(1)) / 1000 == extras.REACTIONS[kind].cooldown, kind


def test_each_deed_looks_like_itself():
    rows = re.findall(r'^    (\w+): \{ cool: \d+, ms: \d+, world: true, play: (\[[^\]]+\]) \}', MIND, re.M)
    plays = {k: json.loads(v) for k, v in rows if k in ce.DEEDS}
    assert set(plays) == set(ce.DEEDS)
    assert len({(p[0], p[1], p[3]) for p in plays.values()}) == len(plays)
    faces = (JS / "avatars.js").read_text(encoding="utf-8")
    faces = faces[faces.index("NAME_MARK_FACES = {"):]
    for kind, (_act, face, _ms, _sign) in plays.items():
        assert re.search(rf"^\s+{face}: ", faces[:faces.index("  };")], re.M), (kind, face)
    signs = set(re.findall(r"^    (\w+): (?:\[|\")", BUILD[BUILD.index("const NMB_EMOTES"):BUILD.index("function nameMarkBuddyEmoteDraw")], re.M))
    worn = set(re.findall(r'\w+: "(\w+)"', MIND[MIND.index("const NMB_EXPR_EMOTE"):].split("};")[0]))
    assert {p[3] for p in plays.values()} | worn <= signs


def test_love_shows_a_heart_and_no_two_strong_faces_share_a_sign():
    row = dict(re.findall(r'(\w+): "(\w+)"', MIND[MIND.index("const NMB_EXPR_EMOTE"):].split("};")[0]))
    assert row["love"] == "heart"
    strong = [row[k] for k in ("love", "sad", "angry", "surprised", "confused", "nervous", "happy")]
    assert len(set(strong)) == len(strong)


def test_the_routes_note_what_was_done_and_only_that(client):
    note = client.post("/entries", json={"content": "Tomatoes like sun."}).json()["id"]
    other = client.post("/entries", json={"content": "Basil likes sun too."}).json()["id"]
    due = "2999-01-01T09:00:00Z"
    reminder = client.post("/reminders", json={"text": "Water them", "due_at": due}).json()["id"]
    start = ce.latest()
    done = [
        client.post(f"/entries/{note}/links", json={"target_id": other}),
        client.put(f"/reminders/{reminder}", json={"done": True}),
        client.post("/whiteboard/boards", json={"name": "Plan"}),
        client.post("/documents", json={"title": "Plan", "content": "x"}),
        client.delete(f"/entries/{note}"),
        client.post(f"/entries/{note}/restore"),
    ]
    assert [one.is_success for one in done] == [True] * 6
    seen = [r["kind"] for r in ce.since(start) if r["kind"] in ce.DEEDS]
    assert seen == ["notes_linked", "reminder_done", "board_made", "document_made", "brought_back"]


def test_a_refused_deed_is_not_noted(client):
    note = client.post("/entries", json={"content": "Alone."}).json()["id"]
    start = ce.latest()
    refused = client.post(f"/entries/{note}/links", json={"target_id": note})
    assert refused.status_code == 400
    assert "notes_linked" not in [r["kind"] for r in ce.since(start)]


def test_a_long_think_ends_in_a_stretch_and_a_quick_one_in_a_nod():
    start = WORK.index("  const nameMarkBuddyLongDone = ")
    code = "const said = [], NMB_LONG_WORK_MS = 20000, nameMarkBuddyReact = (kind) => said.push(kind);" + WORK[start:WORK.index("  function nameMarkBuddyWork(", start)] + """
    const long = (...work) => Boolean(nameMarkBuddyLongDone(...work));
    console.log(JSON.stringify([long("think", "done", 21000), long("think", "done", 900), long("read", "done", 90000), long("think", "failed", 21000), said]));
    """
    done = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(done.stdout) == [True, False, False, False, ["long_answer"]]
    end = WORK[WORK.index("  function nameMarkBuddyWork("):WORK.index('if (typeof window.fetch === "function")')]
    assert end.index("nameMarkBuddyLongDone(") < end.index('nameMarkBuddyCue(kind === "file" ? "carry" : "nod")')
    assert re.search(r"long_answer: \{[^}]*\"stretch\"", MIND)


def test_what_was_so_already_is_no_deed():
    start = WORK.index("  function nameMarkBuddyDeedDone(")
    code = "const did = [], nameMarkBuddyDid = (deed) => did.push(deed[2]);" + _table() + WORK[start:WORK.index("  //: A chat answer that took", start)] + """
    const ask = (method, path, body, data) => nameMarkBuddyDeedDone(nameMarkBuddyDeed(method, path, body), new Response(JSON.stringify(data)));
    (async () => {
      await ask("POST", "/documents", '{"imported":true}', { already_here: { id: 4 } });
      await ask("PUT", "/reminders/4", '{"done":true}', { was_done: true });
      await ask("POST", "/reminders/4/complete", undefined, { was_done: true });
      const none = did.length;
      await ask("POST", "/documents", '{"imported":true}', { already_here: null });
      await ask("PUT", "/reminders/4", '{"done":true}', { was_done: false });
      await ask("POST", "/documents", "{}", {});
      console.log(JSON.stringify([none, did]));
    })();
    """
    done = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(done.stdout) == [0, ["document_made", "reminder_done", "document_made"]]


def test_a_reminder_ticked_again_or_put_back_is_noted_once(client, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(ce, "clock", lambda: now[0])
    due = "2999-01-01T09:00:00Z"
    one = client.post("/reminders", json={"text": "Water them", "due_at": due}).json()["id"]
    start = ce.latest()
    for body in ({"done": True}, {"done": True}, {"done": False}, {"done": True, "restore": True}):
        sent = client.put(f"/reminders/{one}", json=body)
        assert sent.is_success
        now[0] += 5  # past the pause between two of a kind, so only the route's own check holds the second back
    again = client.post(f"/reminders/{one}/complete").json()
    assert again["was_done"] is True
    assert [r["kind"] for r in ce.since(start)].count("reminder_done") == 1


def test_a_redone_tick_is_no_second_deed():
    """Done from a contact's page or a selection counts; its redo is sent as one, as the reminder page's own is."""
    js = ROOT / "frontend" / "js"
    brief, rows = ((js / name).read_text(encoding="utf-8") for name in ("contact-brief.js", "row-select.js"))
    batch = rows[rows.index("  async function batch("):rows.index("  const reminderStep = {")]
    step = rows[rows.index("  const reminderStep = {"):rows.index("    delete: (one)")] + "};"
    settle = brief[brief.index("  function settle(row)"):brief.index("  function dueWords(")]
    code = _table() + "const sent = []; const call = async (path, method, body) => { sent.push(Boolean(nameMarkBuddyDeed(method, path, JSON.stringify(body)))); };" + """
    const apiJson = (path, { method, body }) => call(path, method, JSON.parse(body));
    let undo, redo; const offerUndo = (label, said, back, again) => { [undo, redo] = [back, again]; };
    """ + batch + step + settle + """
    (async () => {
      await batch("", "", [reminderStep.done({ id: 4 })], async () => {});
      await undo(); await redo();
      const put = settle({ kind: "reminder", id: 4 });
      await put(true); await put(false); await put(true, true);
      console.log(JSON.stringify(sent));
    })();
    """
    done = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == [True, False, False] * 2
    assert "go(false), go(true, true)" in brief


def test_an_alarm_turned_off_is_not_a_reminder_finished():
    """Off, Undo and Redo on a repeating alarm counted it as done twice, and the page cheered."""
    source = (ROOT / "frontend" / "js" / "utility-tools.js").read_text(encoding="utf-8")
    assert '{ done: true, recurring: "none", restore: true }' in source


def test_a_face_that_fails_does_not_fail_the_save_it_rides_on():
    source = (ROOT / "frontend" / "js" / "avatars-work.js").read_text(encoding="utf-8")
    call = source.index("if (response.ok) nameMarkBuddyDeedDone(deed, response);")
    assert source.rindex("try {", 0, call) > source.rindex("return send(input, init).then(", 0, call)
