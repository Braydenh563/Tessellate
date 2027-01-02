"""Source text: the gap and the answer are pixels and a press, driven by hero1222.js. The banner's pattern line and its middle (L-general-4814, L-general-4815).

The owner, 2026-12-23: "Is this right?" on the pattern line "feels off, in how it is or how it is positioned, there
isn't really a gap", and of the empty middle, "should it be somewhat filled or not". The question's box pulled itself
back over the gap with a negative margin, so 3.9px were left where a focus ring needs four; the answer was never said.
The middle was 56% of the banner at 2000px; it holds what is next today, and nothing on a day with nothing left. The
gap, the answer and its Undo are driven in the browser by scratchpad/ui-sweeps/hero1222.js; `nextToday` runs in node.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._js_run import function, run

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = re.sub(r"/\*.*?\*/", "", (ROOT / "frontend" / "css" / "dash-hero-lazy.css").read_text(encoding="utf-8"), flags=re.S)
HERO = (JS / "dash-hero.js").read_text(encoding="utf-8")
DASH = (JS / "dashboard.js").read_text(encoding="utf-8")


def function_source(text: str, name: str) -> str:
    """A function's own lines, by its indent."""
    found = re.search(rf"^( *)function {name}\(.*?^\1\}}$", text, re.S | re.M)
    assert found, name
    return found[0]


def _rule(selector: str) -> str:
    found = re.search(r"(?:^|\})\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", CSS)
    assert found, selector
    return found[1]


def test_the_question_stands_clear_of_the_pattern():
    row = _rule('#dash-submessage > .dash-sub-bit[data-bit="patterns"]')
    assert "display: flex" in row and "flex-wrap: wrap" in row
    assert re.search(r"\bgap: var\(--space-3\) var\(--space-5\)", row), "8px between lines, 12.8px between words and question"
    assert ".dash-sub-bit > .menu-wrap" not in CSS, "nothing takes the gap back"


#: The line's page stand-ins: enough of an element to be filled, searched and pressed.
PATTERN_PAGE = r"""
const said = [], undos = [], settled = [], backs = [];
const el = (tag) => ({
  tag, kids: [], className: "", textContent: "", isConnected: true,
  classList: { add(...c) { this.owner.className = [this.owner.className, ...c].join(" ").trim(); }, remove() {} },
  get childNodes() { return this.kids; }, get firstElementChild() { return this.kids[0]; },
  append(...k) { this.kids.push(...k); }, appendChild(k) { this.kids.push(k); return k; }, replaceChildren(...k) { this.kids = k; },
  addEventListener() {}, removeAttribute() {}, focus() {}, contains: () => false,
  querySelector(sel) {
    for (const k of this.kids) {
      if (typeof k === "string") continue;
      const hit = sel.startsWith(".") ? k.className.split(" ").includes(sel.slice(1)) : k.tag === sel;
      const found = hit ? k : k.querySelector(sel);
      if (found) return found;
    }
    return null;
  },
});
const make = (tag) => { const node = el(tag); node.classList.owner = node; return node; };
const document = { createElement: make };
const kebabMenu = () => { const menu = make("div"); menu.append(make("button")); return menu; };
kebabMenu.fill = (menu, items) => { menu.items = items; };
const setLabel = () => {}, adaptPace = { rows: () => [] }, renderDashSubmessage = () => {};
const showNotesFilter = () => {}, openTidySheet = () => {}, toast = (m) => said.push(["toast", m]);
const insightVerdictItems = () => [{ label: "Yes", verdict: "confirm" }, { label: "Not right", verdict: "dismiss" }, { label: "Done", verdict: "done" }];
const insightSend = async () => ({ id: 3 });
const insightDone = { back: (pattern, verdict) => async () => backs.push(verdict) };
const announce = (words) => said.push(words);
const pushUndo = (label, undo, redo) => { undos.push({ label, undo, redo }); return undos.at(-1); };
const settleUndoFromToast = (action) => settled.push(action.label);
const smallButton = (label, title, press) => Object.assign(make("button"), { press });
"""


def test_an_answer_is_said_in_place_and_can_be_undone():
    #: Each verdict pressed from the pattern's own menu, then its Undo button, in node.
    source = "\n".join(function("dash-day.js", name) for name in ("dashPatternBit", "dashPatternSettled"))
    seen = run(source, PATTERN_PAGE, """
    const seen = {};
    for (const at of [0, 1, 2]) {
      said.length = undos.length = settled.length = backs.length = 0;
      const bit = make("span");
      bit.append("Pattern: ");
      dashPatternBit(bit, { short: "you write at night" });
      bit.kids[1].items[at].run();
      await new Promise((done) => setTimeout(done, 0));
      const stayed = Boolean(bit.querySelector(".dash-pattern-words")), note = bit.querySelector(".dash-pattern-said").textContent;
      bit.querySelector(".dash-pattern-ask").press();
      await new Promise((done) => setTimeout(done, 0));
      seen[at] = { said: [...said], stayed, note, undos: undos.map((u) => u.label), settled: [...settled], backs: [...backs],
        asked: Boolean(bit.querySelector(".dash-pattern-ask")) && !bit.querySelector(".dash-pattern-said") };
    }
    return seen;
    """)
    for at, verdict, words in (("0", "confirm", "Confirmed."), ("1", "dismiss", "Not right, so it won't be shown again."),
                               ("2", "done", "Marked done everywhere it shows.")):
        assert seen[at] == {"said": [words], "stayed": True, "note": words, "undos": ["Answered a pattern"],
                            "settled": ["Answered a pattern"], "backs": [verdict], "asked": True}, verdict


DRIVER = r"""
const clockOptions = () => ({ hour12: false });
const nounCount = (n, noun) => `${n} ${noun}${n === 1 ? "" : "s"}`;
%s
const now = new Date(2026, 11, 23, 9, 30);
const at = (h, m = 0, d = 23) => new Date(2026, 11, d, h, m).toISOString();
const run = (data) => { const n = nextToday({ now, ...data }); return n && [n.kind, n.label, n.hint]; };
const meeting = { id: 9, title: "Plan the week", content: "---\ntype: meeting\ndate: 2026-12-23 11:00\n---\n" };
const early = { id: 8, title: "Stand-up", content: "---\ntype: meeting\ndate: 2026-12-23 09:00\n---\n" };
const call = { id: 1, text: "Call the bank", due_at: at(13), done: false };
const goal = { id: 4, title: "Send the draft", target_date: "2026-12-23" };
console.log(JSON.stringify({
  empty: run({}),
  tomorrow: run({ reminders: [{ id: 2, text: "Later", due_at: at(9, 0, 24), done: false }], goals: [{ id: 5, title: "x", target_date: "2026-12-24" }] }),
  done: run({ reminders: [{ ...call, done: true }] }),
  one: run({ reminders: [call] }),
  soon: run({ reminders: [{ ...call, due_at: at(9, 31) }] }),
  first: run({ reminders: [call], entries: [early, meeting], goals: [goal] }),
  goal: run({ goals: [goal, { ...goal, id: 6, done_at: at(8) }] }),
  missed: run({ reminders: [{ ...call, due_at: at(8) }] }),
  past_meeting: run({ entries: [early] }),
}));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node runs the function")
def test_what_is_next_today():
    source = function_source(HERO, "nextToday") + "\n" + function_source(DASH, "dashMeetingWhen")
    out = subprocess.run(["node", "-e", DRIVER.replace("%s", source)], capture_output=True, text=True, timeout=30, check=True).stdout
    got = json.loads(out)
    assert got["empty"] is None and got["tomorrow"] is None and got["done"] is None and got["past_meeting"] is None
    assert got["one"] == ["reminder", "Call the bank", "Due at 13:00, in 4 hours"]
    assert got["soon"][2] == "Due at 09:31, in 1 minute"
    assert got["first"] == ["meeting", "Plan the week", "Starts at 11:00, in 2 hours · 2 more today"]
    assert got["goal"] == ["goal", "Send the draft", "Goal due today"]
    assert got["missed"] == ["reminder", "Call the bank", "Was due at 08:00"]


def test_the_tile_says_it_once_and_only_in_full():
    paint = function_source(HERO, "paintNext")
    assert "quickLinkButton(" in paint and "apiJson(" not in paint, "the glance's reads, no request of its own"
    assert '#tab-dashboard:not([data-density="full"]) .dash-next' in CSS
    assert ".dash-fact.is-next" in CSS and '#dash-hero[data-ahead-all] [data-bit="reminders"]' in CSS
