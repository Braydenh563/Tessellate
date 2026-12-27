"""Source text: the functions live in classic scripts with no exports, so each is cut out by name and run in node.

Why a note stands on a day it names (L-timeline-10050): the rows' words and the count's, run in node."""

import json
import subprocess
from pathlib import Path

import pytest

from tests._app_js import md_lists_js

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _cut(name: str, start: str, end: str) -> str:
    text = (JS / name).read_text(encoding="utf-8")
    at = text.index(start)
    return text[at : text.index(end, at) + len(end)]


def _run(script: str):
    return json.loads(subprocess.run(["node", "-e", script], check=True, capture_output=True, text=True).stdout)


@pytest.mark.parametrize(
    ("line", "said"),
    [
        ("Fly out on 2027-01-16.", "Names this day: Fly out on 2027-01-16."),
        ("- [ ] Book the van by 2026-12-30", "To do by this day: Book the van by 2026-12-30"),
        ("- [x] Renew the passport by 2026-12-25", "Done, for this day: Renew the passport by 2026-12-25"),
        ("", ""),
    ],
)
def test_a_row_says_which_line_put_its_note_on_the_day(line, said):
    words = _cut("timeline.js", "timelineRow.names = (entry) => {", "\n};\n")
    plain = r"const stripMarkdownPreview = (t) => t.replace(/^\s*[-*+]\s+(\[[ xX]\]\s+)?/, '');"
    assert _run(f"const timelineRow = {{}}; {md_lists_js()} {plain} {words} console.log(JSON.stringify(timelineRow.names({{names: {json.dumps(line)}}})))") == said


def test_the_count_reads_a_note_on_three_days_as_one_note():
    words = _cut("timeline.js", "function timelineKindsText(rows) {", "\n}\n")
    got = _run(
        "const TIMELINE_KIND_NAMES = {note: 'Note', document: 'Document'}, TIMELINE_KINDS = [{key: 'note'}, {key: 'document'}], nounCount = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;"
        + words
        + """
const n = (id) => ({kind: "note", id});
console.log(JSON.stringify([timelineKindsText([n(1), n(1), n(1), n(2)]), timelineKindsText([n(1), n(2)])]));"""
    )
    assert got == ["2 notes (and 2 more days they name)", ""]


def test_a_day_inside_a_written_range_holds_the_note_once():
    words = _cut("timeline-calendar.js", "  function timelineCalDays(rows) {", "\n  }\n")
    got = _run(
        """
const timelineBucketKey = (d) => d.toISOString().slice(0, 10), timelineCalDate = (k) => new Date(k + "T00:00:00Z");
const timelineSpanAsked = { holds: () => true };  // no range said in the search box
const timelineIsDailyNote = () => false, timelineCalTail = () => null;
const timelineCalSpanKeys = () => ["2027-03-04", "2027-03-05"];
"""
        + words
        + """
const row = {id: 1, kind: "note", key: "note:1", when: timelineCalDate("2027-03-03"), until: "2027-03-05", alsoOn: ["2027-03-05", "2027-04-01"]};
console.log(JSON.stringify([...timelineCalDays([row])].map(([k, d]) => [k, d.rows.length]).sort()));"""
    )
    assert got == [["2027-03-03", 1], ["2027-03-04", 1], ["2027-03-05", 1], ["2027-04-01", 1]]


def test_the_date_strips_room_is_held_under_the_placeholders():
    #: L-timeline-10150: placeholders 1396 px wide over rows of 1306, once the strip was drawn.
    hold = _cut("timeline.js", "timelineRecall.holdStrip = () => {", "\n};\n")
    got = _run(
        """
let kept = "", timelineRows = []; const timelineRecall = {}, prefs = {get: () => kept};
let on = new Set(["hidden"]);
const classList = {contains: (c) => on.has(c), remove: (c) => on.delete(c), toggle: (c, to) => (to ? on.add(c) : on.delete(c))};
const $ = () => ({classList});
"""
        + hold
        + """
const out = [];
for (const [was, drawn] of [["", []], ["plain", []], ["ticks", []], ["ticks", [{}]]]) {
  kept = was; timelineRows = drawn; on = new Set(["hidden"]); timelineRecall.holdStrip(); out.push([...on]);
}
console.log(JSON.stringify(out));"""
    )
    assert got == [["hidden"], [], ["has-ticks"], ["hidden"]]
    assert 'prefs.set("timeline-strip", show ? (timelineTicksWanted() ? "ticks" : "plain") : "")' in (JS / "timeline-ticks.js").read_text(encoding="utf-8")


def test_a_week_across_months_names_every_month_and_year_it_touches():
    months = _cut("timeline.js", "const timelineMonthsText = (", "\n};\n")
    got = _run(months + """
console.log(JSON.stringify([timelineMonthsText(new Date(2026, 11, 28), new Date(2027, 0, 3)), timelineMonthsText(new Date(2026, 10, 30), new Date(2026, 11, 6))]));""")
    assert got == ["Dec 2026 to Jan 2027", "Nov to Dec 2026"]
    assert "timelineMonthsText(from, to)" in (JS / "timeline-calendar.js").read_text(encoding="utf-8")


def test_a_write_makes_the_year_menu_count_again():
    #: The year menu kept "2027 (5)" after the note was deleted, until the next session.
    text = (JS / "timeline.js").read_text(encoding="utf-8")
    heard = text[text.index('document.addEventListener("notebook-written"') :][:400]
    assert 'timelineRecall.day = "";' in heard[: heard.index("});")]
