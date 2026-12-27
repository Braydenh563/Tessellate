"""The meeting page's own rules (L-general-8509), `meetings-page*.js` run in node: the typed marks, the fields that add a
line, and the clock, which is stored start times and not a counter."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

#: The page's script up to the model: the clock and its words need no page.
SOURCE = "".join((JS_DIR / name).read_text(encoding="utf-8") for name in ("meetings-page-model.js", "meetings-page.js"))


def _block(start: str, end: str) -> str:
    begin = SOURCE.index(start)
    return SOURCE[begin : SOURCE.index(end, begin) + len(end)]


def _run(code: str, call: str):
    out = subprocess.run(
        ["node", "-e", f"{code}\nconsole.log(JSON.stringify((() => {{ {call} }})()))"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_a_line_starting_with_a_mark_is_a_decision_or_a_job() -> None:
    code = _block("function typedMark(line) {", "\n  }\n")
    lines = ["! Ship on Friday", "[] Send the deck", "[ ] Book the room", "  !  Drop the beta  ", "!important", "[]x", "a ! b", "! "]
    assert _run(code, f"return {json.dumps(lines)}.map(typedMark)") == [
        {"part": "decisions", "text": "Ship on Friday"},
        {"part": "actions", "text": "Send the deck"},
        {"part": "actions", "text": "Book the room"},
        {"part": "decisions", "text": "Drop the beta"},
        None,
        None,
        None,
        None,
    ]


ADD_FIELD = """
const el = () => ({ on: {}, value: "", dataset: {}, setAttribute() {}, addEventListener(kind, run) { this.on[kind] = run; } });
"""


def test_enter_adds_a_line_and_pasted_lines_are_one_each() -> None:
    #: A pasted task box is read by the app's one reader of a task line.
    lists = (JS_DIR / "markdown.js").read_text(encoding="utf-8").split("// MD-LISTS-BEGIN")[1].split("// MD-LISTS-END")[0]
    code = lists + ADD_FIELD + _block("function addField(label, placeholder, add,", "\n  }\n")
    call = (
        'const got = []; const field = addField("Add", "Add", (text) => got.push(text));'
        ' field.value = "  Ship  "; field.on.keydown({ key: "Enter", preventDefault() {}, stopPropagation() {} });'
        ' field.on.keydown({ key: "Enter", preventDefault() {}, stopPropagation() {} });'
        ' field.on.paste({ clipboardData: { getData: () => "- one\\n2. two\\n\\n- [ ] three" }, preventDefault() {} });'
        " return new Promise((done) => setTimeout(() => done({ got, left: field.value }), 0));"
    )
    out = subprocess.run(
        ["node", "-e", f"{code}\n(() => {{ {call} }})().then((v) => console.log(JSON.stringify(v)))"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert out.returncode == 0, out.stderr[-600:]
    assert json.loads(out.stdout) == {"got": ["Ship", "one", "two", "three"], "left": ""}


def _clock(call: str):
    return _run(_block("const usedMs =", ";\n") + _block("function clockMove(", "\n  }\n") + _block("function clockRemap(", "\n  }\n") + _block("function timeSaid(", "\n  }\n"), call)


def test_the_time_is_said_in_words_and_over_is_said_as_over() -> None:
    assert _clock("return [timeSaid(4 * 60000 + 59000, 10), timeSaid(10 * 60000, 10), timeSaid(12 * 60000, 10), timeSaid(60000, null)]") == [
        "4 of 10 min",
        "10 of 10 min",
        "2 min over (12 of 10)",
        "1 min so far",
    ]


def test_moving_to_another_point_keeps_the_time_of_the_one_left() -> None:
    got = _clock("const c = clockMove({ at: 0, since: 1000, spent: {} }, 1, 61000); return [c.at, c.since, c.spent, usedMs(c, 0, 121000), usedMs(c, 1, 121000)]")
    assert got == [1, 61000, {"0": 60000}, 60000, 60000]


def test_reordered_points_take_their_times_with_them() -> None:
    got = _clock('const a = {}, b = {}, c = {}; return clockRemap({ at: 0, since: 5, spent: { 1: 7 } }, [a, b, c], [b, a], 9)')
    assert got == {"at": 1, "since": 5, "spent": {"0": 7}}
    #: The point being timed was removed: nothing is being timed.
    assert _clock('const a = {}, b = {}; return clockRemap({ at: 0, since: 5, spent: {} }, [a, b], [b], 9)')["at"] == -1


def test_one_timer_at_most_and_none_while_hidden() -> None:
    """Source text: `run` stops before it sets, and closing the page stops it and saves."""
    ticker = _block("function ticker(s) {", "\n  }\n")
    run = ticker[ticker.index("const run = () => {") :]
    assert run.index("stop();") < run.index("setTimeout") and "document.hidden) return" in run
    assert "setInterval(" not in SOURCE and SOURCE.count("function ticker(") == 1
    assert "clockRun.stop();" in _block("function listen(s, clockRun) {", "\n  }\n")
    closing = _block("return () => {\n      unlisten();", "\n    };\n")
    assert "flush(s)" in closing


def test_a_meetings_words_are_kept_sealed_or_not_at_all() -> None:
    """What waits for the server (L-general-12002) is sealed for every meeting, private or not (hub 24: it was on the
    lock screen's storage as typed), so `keep` hands the words to `kit.drafts` and writes none itself."""
    assert "clockWrite(s.id, { at: first, since: now, started: now, spent: {} })" in SOURCE
    block = _block("const keptKey =", "\n") + _block("function keep(s) {", "\n  }\n")
    assert "prefs." not in block and "kit.drafts.put(key" in block and "kit.drafts.drop(key)" in block


def _node(code: str):
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr[-900:]
    return json.loads(out.stdout)


def _drafts_js() -> str:
    """`kit.drafts` as meetings.js has it, over a seal that only scrambles, for scripts that keep a draft."""
    source = (JS_DIR / "meetings.js").read_text(encoding="utf-8")
    block = source[source.index("  const latest = new Map();") : source.index("  Object.assign(kit, { drafts")]
    return (
        "const stored = {}; const prefs = { has: (k) => k in stored, get: (k, d) => stored[k] ?? d, set: (k, v) => (stored[k] = v),"
        " json: (k, d) => (k in stored ? JSON.parse(stored[k]) : d), setJSON: (k, v) => (stored[k] = JSON.stringify(v)),"
        " remove: (k) => delete stored[k], keys: (p) => Object.keys(stored).filter((k) => k.startsWith(p)) };"
        " const sessionStorage = { getItem: () => 't', setItem() {} }; const BroadcastChannel = undefined;"
        " const spacesCache = []; const activeSpaceId = () => 'default'; const ensureModule = async () => {};"
        " const heldFilesKeep = { scope: async () => 'vault', seal: async (text) => ({ box: Buffer.from(text).toString('base64') }),"
        " unseal: async (held) => Buffer.from(held.box, 'base64').toString() };\n"
        "const drafts = (() => {\n" + block + "return drafts; })();\n"
    )


def test_words_left_in_an_adder_are_added_and_kept_until_then() -> None:
    """L-general-12002: Finish, Back and Escape dropped words typed but not entered."""
    code = (
        "const el = () => ({ on: {}, value: '', dataset: {}, setAttribute() {}, addEventListener(kind, run) { this.on[kind] = run; } });"
        "const document = { activeElement: null };"
        + _block("function addField(label, placeholder, add,", "\n  }\n")
        + "let kept = 'half a job'; const got = [];"
        " const field = addField('A', 'A', async (text) => got.push(text), { get: () => kept, set: (words) => (kept = words) });"
        " const back = field.value; field.value = 'half a job more'; field.on.input(); const typed = kept;"
        " field.on.blur({ relatedTarget: null });"
        " setTimeout(() => console.log(JSON.stringify({ back, typed, got, left: field.value, kept })), 0);"
    )
    assert _node(code) == {"back": "half a job", "typed": "half a job more", "got": ["half a job more"], "left": "", "kept": ""}


def test_a_change_with_the_server_away_is_made_and_kept_once() -> None:
    """The model's own script, run whole: an act keeps the change (it threw on a name it never took), and words already
    in their part are not put back in the adder as well, which added them a second and third time."""
    model = (JS_DIR / "meetings-page-model.js").read_text(encoding="utf-8")
    code = (
        _drafts_js() + "const window = { MeetingsKit: { drafts }, addEventListener() {} }; const document = { addEventListener() {} };"
        "let away = false; const apiJson = async () => { if (away) throw new Error('away');"
        " return { content_hash: 'h', agenda: [], notes: '', decision_rows: [], actions: [] }; };"
        "const voiceLine = () => 'failed';\n" + model + "\n(async () => { const kit = window.MeetingsKit.page;"
        " const s = await kit.load(1); s.draw = { all() {}, failed() {}, saved() {} }; away = true; s.fields.actions = 'away job';"
        " await kit.change(1, (m) => (m.actions.push({ line: null, text: 'away job', done: false }), 'actions'));"
        " away = false; s.dirty.clear(); s.fields = {}; await kit.load(1);"
        " console.log(JSON.stringify({ actions: s.model.actions.map((a) => a.text), fields: s.fields })); })();"
    )
    assert _node(code) == {"actions": ["away job"], "fields": {}}


def test_a_clash_that_turns_out_the_same_leaves_no_draft_behind() -> None:
    """A reload right after typing: the dying page's save lands, the new page's is refused, both say the same words. The
    draft stayed with its old hash, came back on the next load and the words typed after it were lost."""
    model = (JS_DIR / "meetings-page-model.js").read_text(encoding="utf-8")
    code = (
        _drafts_js() + "const window = { MeetingsKit: { drafts }, addEventListener() {} }; const document = { addEventListener() {} };"
        "let now = { content_hash: 'old', agenda: [], notes: '', decision_rows: [], actions: [] };"
        "const apiJson = async (url, o) => { if (o) throw Object.assign(new Error('moved'), { status: 409 }); return now; };"
        "const refreshEntries = async () => {}; const voiceLine = () => 'failed';\n" + model
        + "\n(async () => { const page = window.MeetingsKit.page; const s = await page.load(1);"
        " s.model.notes = 'R9'; s.dirty.add('notes'); page.keep(s); now = { ...now, content_hash: 'new', notes: 'R9' };"
        " await page.flush(s); await new Promise((done) => setTimeout(done, 20)); console.log(JSON.stringify({ hash: s.hash, left: Object.keys(stored) })); })();"
    )
    assert _node(code) == {"hash": "new", "left": []}


def test_the_new_meeting_form_comes_back_until_it_is_made_or_cancelled() -> None:
    """L-general-12002: Escape or a press outside closed New meeting and everything typed in it was gone. Hub 24: what
    comes back is never in storage as typed."""
    source = (JS_DIR / "meetings.js").read_text(encoding="utf-8")
    start = source.index("  const heldForm = ")
    code = (
        _drafts_js() + "const lockNow = { open: true }; const authToken = () => 'k';\n"
        + source[source.index("  const blankForm = ") : source.index("\n", source.index("  const blankForm = "))]
        + "\n" + source[start : source.index("//: **New meeting** (decision 1)", start)]
        + "const on = {}; const card = { addEventListener: (kind, run) => (on[kind] = run) }; let title = 'secret roof';"
        " const settle = () => new Promise((done) => setTimeout(done, 20));"
        " (async () => { const forget = keepForm(card, true, () => ({ title })); on.input(); await settle();"
        " const raw = JSON.stringify(stored); const back = await heldForm({}, true);"
        " forget(); title = 'late'; on.focusout(); await settle();"
        " console.log(JSON.stringify([blankForm({}), blankForm({ title: 'x' }), raw.includes('secret'), back, stored])); })();"
    )
    assert _node(code) == [True, False, False, {"title": "secret roof"}, {}]


def test_a_time_that_cannot_be_read_is_asked_again_with_the_words_in_the_box() -> None:
    """Source text: "whenever idk" closed the dialog and only a toast said why; what was typed was gone."""
    source = (JS_DIR / "meetings.js").read_text(encoding="utf-8")
    assert "const first = when || `tomorrow at ${presetDate.says()}`" in source
    assert 'note: when ? error.message : ""' in source
