"""The meeting page, from a tester's six findings (L-general-12000 to 12005, 2026-12-27)."""

from __future__ import annotations

import json
import re
import subprocess

from datetime import datetime

from tessellate.ai import promises_owned, promises_read
from tessellate.entry import meeting_page
from tests._app_js import JS_DIR

NOW = datetime(2026, 12, 27, 9, 0)


def test_an_owner_is_said_by_the_whole_name_however_it_was_written() -> None:
    people = ["Tom Okafor", "Priya"]
    for words in ("Send the quote @Tom by Friday", "Send the quote @Tom Okafor by Friday", "Tom Okafor to send the quote", "Tom to send the quote"):
        assert meeting_page.as_read(words, NOW, people)["owner"] == "Tom Okafor", words
    said = meeting_page.as_read("Send the quote @Tom Okafor by Friday", NOW, people)
    assert said["what"] == "Send the quote"
    #: Two Toms: the word alone says which of them no better than it did.
    assert meeting_page.as_read("Call @Tom", NOW, ["Tom Okafor", "Tom Reyes"])["owner"] == "Tom"
    assert meeting_page.as_read("Call @Priya", NOW, people)["owner"] == "Priya"


def test_a_carried_over_agenda_line_is_not_a_second_promise() -> None:
    content = "---\ntype: Meeting\n---\n# Kitchen refit\n\n## Agenda\n\n1. @Priya to book the fitter\n\n## Notes\n\nI'll send Sam the plan\n"
    lines = promises_owned.over(promises_read.read_note(content, NOW, frozenset({"sam", "priya"}), (), None), content, NOW)
    assert [line.what for line in lines if "fitter" in line.quote] == []
    assert any("Sam" in line.quote for line in lines), "what is said under Notes is still read"


def test_a_meeting_hit_says_its_day_and_not_the_word_agenda(client) -> None:  # noqa: ANN001
    for day in ("2026-12-20T10:00", "2026-12-27T10:00"):
        client.post("/meetings", json={"title": "Kitchen refit", "when": day, "agenda": ["Worktops"]})
    hits = [hit for hit in client.get("/search", params={"q": "kitchen"}).json()["hits"] if hit["kind"] == "meeting"]
    assert sorted(hit["held"] for hit in hits) == ["2026-12-20 10:00", "2026-12-27 10:00"]
    assert all("Worktops" in hit["snippet"] for hit in hits), [hit["snippet"] for hit in hits]


def test_a_move_to_another_page_closes_the_meeting_first() -> None:
    """Source text: L-general-12000, the clock button opened Reminders behind the meeting."""
    nav = (JS_DIR / "navigation-tabs.js").read_text(encoding="utf-8")
    switch = nav[nav.index("function switchTab(") :]
    assert 'document.dispatchEvent(new Event("tab-leave"));' in switch[: switch.index("\n}\n")]
    page = (JS_DIR / "meetings-page.js").read_text(encoding="utf-8")
    assert 'document.addEventListener("tab-leave", ' in page


def test_the_phone_meetings_rows_cannot_paint_over_its_main_button() -> None:
    """Source text: L-general-12001, a note link in Before you meet (z-index 2) painted over Start meeting."""
    css = (JS_DIR.parent / "css" / "meetings-lazy.css").read_text(encoding="utf-8")
    assert re.search(r"\.meeting-page \.mp-grid \{[^}]*isolation: isolate;", css)


def test_before_you_meet_says_the_owner_by_the_whole_name(client) -> None:
    """The last meeting's open rows said "Owner Tom" for "@Tom Okafor", while the page said "Tom Okafor"."""
    client.post("/contacts", json={"name": "Tom Okafor"})
    last = client.post("/meetings", json={"title": "Refit", "when": "2026-01-05 10:00", "attendees": ["Tom Okafor"]}).json()
    read = client.get(f"/entries/{last['id']}/meeting").json()
    jobs = [{"text": "Order tiles @Tom Okafor"}, {"text": "Send the quote @Tom"}]
    client.put(f"/entries/{last['id']}/meeting", json={"base_hash": read["content_hash"], "actions": jobs})
    coming = client.post("/meetings", json={"title": "Refit", "when": "2030-01-05 10:00", "attendees": ["Tom Okafor"]}).json()
    before = client.get(f"/entries/{coming['id']}/meeting/before").json()
    assert [row["owner"] for row in before["last"]["open"]] == ["Tom Okafor", "Tom Okafor"]


def test_a_carried_over_agenda_line_is_not_a_day_waiting_for_a_reminder(client) -> None:
    """The dashboard said "no reminder yet" of a job whose reminder was set, from the next meeting's agenda."""
    client.post("/meetings", json={"title": "Refit", "when": "2030-01-05 10:00", "agenda": ["Ring the plumber on 3 March 2030"]})
    assert [d for d in client.get("/reminders/noted").json()["dates"] if "plumber" in d["text"]] == []


def test_a_first_escape_in_a_box_with_words_stays_on_the_meeting() -> None:
    """Source text: L-general-12250, Escape in Add a decision closed the whole meeting."""
    page = (JS_DIR / "meetings-page.js").read_text(encoding="utf-8")
    assert 'event.stopImmediatePropagation();\n    input.commit();\n  }, true);' in page


#: Hub 24's review of ad1210a3: drafts were plain text, one key for every space and every tab.
_DRAFTS = """
const stored = new Map(), tabStore = new Map();
const prefs = { has: (k) => stored.has(k), get: (k, f) => stored.get(k) ?? f, set: (k, v) => stored.set(k, v),
  setJSON: (k, v) => stored.set(k, JSON.stringify(v)), json: (k, f) => (stored.has(k) ? JSON.parse(stored.get(k)) : f),
  remove: (k) => stored.delete(k), };
const localStorage = new Proxy({}, { ownKeys: () => [...stored.keys()], getOwnPropertyDescriptor: () => ({ enumerable: true, configurable: true }) });
const sessionStorage = { getItem: (k) => tabStore.get(k) ?? null, setItem: (k, v) => tabStore.set(k, v) };
let shut = false, space = "default";
const spacesCache = [{ id: "default" }, { id: "p", is_private: true }];
const activeSpaceId = () => space;
const ensureModule = async () => {};
const heldFilesKeep = { scope: async () => "vault",
  seal: async (text, scope) => (shut ? null : { scope, box: Buffer.from(text).toString("base64") }),
  unseal: async (sealed) => (shut ? null : Buffer.from(sealed.box, "base64").toString()) };
"""


def _drafts(call: str):
    source = (JS_DIR / "meetings.js").read_text(encoding="utf-8")
    block = source[source.index("  const latest = new Map();") : source.index("  Object.assign(kit, { drafts")]
    code = f"{_DRAFTS}\n{block}\n(async () => {{ {call} }})().then((v) => (console.log(JSON.stringify(v)), process.exit(0)));"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr[-900:]
    return json.loads(out.stdout)


def test_no_meeting_draft_is_stored_as_it_was_typed() -> None:
    plain, opened = _drafts(
        "await drafts.put('k', { title: 'secret words' });"
        " const plain = [...stored.values()].join(' '); return [plain, await drafts.open('k')];"
    )
    assert "secret" not in plain and opened == {"title": "secret words"}


def test_with_no_key_nothing_is_written_and_a_locked_draft_stays_shut() -> None:
    assert _drafts(
        "await drafts.put('k', { a: 1 }); shut = true; await drafts.put('n', { a: 2 });"
        " return [[...stored.keys()], await drafts.open('k')];"
    ) == [["k"], None]


def test_the_new_meeting_draft_is_its_spaces_own() -> None:
    assert _drafts("const a = drafts.newKey(); space = 'p'; return [a !== drafts.newKey(), drafts.lock()];") == [True, "space"]


def test_a_live_tabs_half_typed_line_stays_with_it_and_a_closed_tabs_is_taken() -> None:
    live, gone = _drafts(
        "stored.set('meeting-draft:1@other', JSON.stringify({ at: 1, sealed: {} }));"
        " const channel = new BroadcastChannel('meeting-drafts'); channel.onmessage = ({ data }) => data.ask && channel.postMessage({ here: 'other' });"
        " const a = await drafts.claim('meeting-draft:1@'); const live = [stored.has(a), stored.has('meeting-draft:1@other')];"
        " channel.close(); const b = await drafts.claim('meeting-draft:1@');"
        " return [live, [stored.has(b), stored.has('meeting-draft:1@other')]];"
    )
    assert live == [False, True] and gone == [True, False]


LISTENER = '//: A deleted meeting takes its unsent words.'


def test_deleting_or_purging_a_meeting_drops_its_drafts() -> None:
    source = (JS_DIR / "notes-sync.js").read_text(encoding="utf-8")
    code = (
        f"{_DRAFTS}\nlet hear; const document = {{ addEventListener: (kind, run) => (hear = run) }};\n"
        f"{source[source.index(LISTENER) :]}\n"
        "for (const id of [1, 2, 3, 12]) stored.set(`meeting-draft:${id}@t`, 'x');"
        " hear({ detail: 'DELETE/entries/1' }); hear({ detail: 'DELETE/entries/2/purge' });"
        " hear({ detail: 'DELETE/entries/3/links/9' }); console.log(JSON.stringify([...stored.keys()]));"
    )
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr[-900:]
    assert json.loads(out.stdout) == ["meeting-draft:3@t", "meeting-draft:12@t"]


def test_a_mention_in_another_case_still_leaves_the_job() -> None:
    from tessellate.entry import meeting_page

    for text, known, owner in (
        ("Call @priya", ["Priya"], "Priya"), ("Call @SAM", ["Sam"], "Sam"), ("Call @tom okafor", ["Tom Okafor"], "Tom Okafor"),
    ):
        read = meeting_page.as_read(text, NOW, known)
        assert (read["what"], read["owner"]) == ("Call", owner)


def test_a_date_that_is_not_a_day_gives_no_chip() -> None:
    from tessellate.entry import meetings

    day = lambda said: meetings.meeting_day(f"---\ntype: Meeting\ndate: {said}\n---\n# Sync\n")  # noqa: E731
    assert (day("next Tuesday"), day("2026-12-27 14:00")) == ("", "2026-12-27 14:00")


def test_a_draft_is_sealed_under_the_space_its_meeting_was_opened_in() -> None:
    """Hub 25: a private space's meeting left open over a space switch had its draft sealed again under the ordinary
    lock, readable with the private space shut."""
    source = (JS_DIR / "meetings.js").read_text(encoding="utf-8")
    block = source[source.index("  const latest = new Map();") : source.index("  Object.assign(kit, { drafts")]
    model = (JS_DIR / "meetings-page-model.js").read_text(encoding="utf-8")
    code = (
        f"{_DRAFTS}\nconst BroadcastChannel = undefined; const drafts = (() => {{\n{block}return drafts; }})();\n"
        "const window = { MeetingsKit: { drafts }, addEventListener() {} }; const document = { addEventListener() {} };"
        "const apiJson = async () => ({ content_hash: 'h', agenda: [], notes: '', decision_rows: [], actions: [] });"
        f"const voiceLine = () => 'failed';\n{model}\n"
        "(async () => { const page = window.MeetingsKit.page; space = 'p'; const s = await page.load(1);"
        " space = 'default'; s.fields.actions = 'secret'; await page.keep(s);"
        " s.dirty.add('notes'); if (await page.send(s)) throw new Error('sent into another space');"
        " console.log(JSON.stringify([...stored.values()].map((v) => JSON.parse(v).sealed.scope))); process.exit(0); })();"
    )
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr[-900:]
    assert json.loads(out.stdout) == ["space"]
    assert 'addEventListener("spaceleave"' in (JS_DIR / "meetings-page.js").read_text(encoding="utf-8")


def test_a_duplicated_tab_takes_an_id_of_its_own() -> None:
    """A copied tab copies sessionStorage: both held one id, and the copy showed the other's half-typed line."""
    assert _drafts(
        "stored.set('meeting-draft:1@t', JSON.stringify({ at: 1, sealed: {} })); tabStore.set('meeting-tab', 't');"
        " const other = new BroadcastChannel('meeting-drafts'); other.onmessage = ({ data }) => data.ask && other.postMessage({ here: 't' });"
        " const mine = await drafts.claim('meeting-draft:1@'); return [mine.endsWith('@t'), stored.has(mine), stored.has('meeting-draft:1@t')];"
    ) == [False, False, True]
