"""What a first-time tester met on people and meetings (L-general-8508, L-general-8509), each kept fixed."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests.test_meeting_page_js_8509 import _drafts_js

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _js(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _run(code: str) -> object:
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr[-900:]
    return json.loads(out.stdout.strip().splitlines()[-1])


MODEL = """
const on = {};
const document = { addEventListener: (kind, run) => (on[kind] = run) };
const window = { MeetingsKit: { page: {}, drafts }, addEventListener: (kind, run) => (on[kind] = run) };
const structured = (value) => JSON.parse(JSON.stringify(value));
const pushUndo = () => {}, offerUndo = () => {}, toastAction = () => {}, refreshEntries = async () => {};
const voiceLine = () => "Could not save.";
let up = true;
const puts = [];
const page = { content_hash: "a", agenda: [], notes: "", decision_rows: [], actions: [] };
async function apiJson(path, options) {
  if (!options) return page;
  if (!up) throw new TypeError("Can't reach Tessellate.");
  puts.push(JSON.parse(options.body));
  return { ...page, notes: JSON.parse(options.body).notes, content_hash: "b" };
}
"""


def test_words_typed_while_the_server_was_gone_are_sent_when_it_is_back() -> None:
    """A failed save waited for the next edit, and a reload before that lost it without a word."""
    said = _run(
        _drafts_js() + MODEL + _js("meetings-page-model.js") + """
(async () => {
  const { load, touch, flush } = window.MeetingsKit.page;
  const s = await load(7);
  const leaving = () => { let asked = false; on.beforeunload({ preventDefault: () => (asked = true) }); return asked; };
  const out = [leaving()];
  up = false; s.model.notes = "Devon sends it"; touch(s, "notes"); await flush(s);
  out.push(puts.length, leaving());
  up = true; on["server-back"](); await s.saving;
  out.push(puts.map((p) => p.notes), leaving());
  console.log(JSON.stringify(out));
  process.exit(0);
})();"""
    )
    assert said == [False, 0, True, ["Devon sends it"], False]


def test_an_action_the_server_has_not_read_is_nobodys_yet() -> None:
    """"Devon sends the invoice" said "You" until it was saved."""
    line = re.search(r"const whoSaid = .*;", _js("meetings-page.js")).group(0)
    rows = [{"text": "Devon sends it"}, {"owner": None, "due": "by Monday"}, {"owner": "Devon", "due": None}]
    assert _run(f"{line} console.log(JSON.stringify({json.dumps(rows)}.map(whoSaid)))") == ["", "You, by Monday", "Devon"]


def test_the_who_of_a_new_meeting_offers_the_people_there_are() -> None:
    """Source text: the list needs a page; its rows and keys are the tags field's own, tried there."""
    meetings, lists = _js("meetings.js"), _js("tag-suggest.js")
    assert "openTagSuggest(input, WHO)" in meetings and '"/contacts/people"' in meetings
    #: A chip already made is not offered again, and a press alone lists nobody.
    assert "input.heldTags = () => people;" in meetings
    assert "if (!wanted && source !== TAGS) names.length = 0;" in lists


def test_a_meeting_named_on_the_dashboard_opens_its_page() -> None:
    """Source text: which opener a line of the day and a tile call; they opened the note the meeting is stored in."""
    day = _js("dash-day.js")
    assert 'meetings: (line) => openThing("meeting", line.source.entry_id)' in day
    assert 'source.entry_id && line.part !== "meetings" ? () => flashEntry' in day
    assert "openMeetingSheet(fact.go.meeting)" in _js("dashboard.js")


def test_a_phones_more_leads_to_contacts() -> None:
    """Source text: the row is one press of controls that have their own tests."""
    more = _js("phone-more.js")
    row = more[more.index('"Contacts"') :][:220]
    assert 'switchTab("library")' in row and '"library-subtab-contacts"' in row


def test_the_persons_hexagon_keeps_its_shape_over_the_rows_circle():
    head = (JS_DIR.parent / "css/file-preview-lazy.css").read_text(encoding="utf-8").split(".contact-pane-head {")[1]
    mark = head.split("& > .contacts-avatar {")[1].split("}")[0]
    assert "height: auto" in mark and "aspect-ratio: 0.9" in mark
