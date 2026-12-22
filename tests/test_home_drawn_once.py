"""Source text: the home page is drawn in a browser, so its catch-up is lifted and run under node with a fake grid.

A notebook past 1,200 notes opened on a home page drawn from its first 50, then drawn whole again when the
rest landed: every widget's body and every request twice. Only the widgets that read the notes list draw
again now, in place, so the list of those (`whole` in DASH_WIDGETS) must name each one."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _readers(pattern: str) -> set[str]:
    """The widget renderers whose code matches `pattern`."""
    readers = set()
    for path in sorted(JS.glob("dash*.js")):
        name = None
        for line in path.read_text(encoding="utf-8").split("\n"):
            made = re.match(r"\s{0,2}(?:async )?function (render\w+Widget)\b", line) or re.match(r"DASH_WIDGETS\.(\w+)\.render =", line)
            if made:
                name = made.group(1)
            elif re.match(r"(?:async )?function |const \w+ =", line):
                name = None
            if name and re.search(pattern, line) and not line.lstrip().startswith(("//", "*")):
                readers.add(name)
    return readers


def _named(flag: str) -> set[str]:
    """The renderers of the widgets marked `flag` in DASH_WIDGETS."""
    table = (JS / "dashboard.js").read_text(encoding="utf-8").split("const DASH_WIDGETS = {")[1].split("\n};")[0]
    named = set()
    for entry in re.split(r"\n  (?=\"?[\w-]+\"?: \{)", table):
        if f"{flag}: true" in entry:
            named.add(re.search(r"render\w+Widget", entry.split("render:")[1]).group(0))
    return named


def test_every_widget_that_reads_the_notes_list_is_named_whole():
    readers = _readers(r"\bdashEntries\(|\ballEntries\b")
    assert "renderPinnedWidget" in readers and len(readers) > 5
    assert _named("whole") == readers


def test_every_widget_that_paints_a_category_colour_is_named():
    """The categories land while the first draw fills, and the page was drawn whole again for their colours."""
    assert _readers(r"\bcategory(Dot)?Colour\(") | {"renderArtWidget"} == _named("colours") == {"renderArtWidget", "renderCategoriesWidget"}


def _grown(state: str) -> dict:
    text = (JS / "dashboard-activity.js").read_text(encoding="utf-8")
    body = "".join(re.findall(r"^renderDashboard\.(?:filled|grown) = .*?^\};\n", text, re.M | re.S))
    assert "renderDashboard.grown" in body and "renderDashboard.filled" in body
    script = f"""
const calls = [];
let _entriesLoadGeneration = 3, dashEditMode = false, dashGraphInflight = null, dashGraphAt = 0, veil = 0, cards = true, hidden = false;
const renderDashboard = () => {{ calls.push("page"); }};
renderDashboard.drawn = {{ seen: "first 50", at: 1 }};
renderDashboard.load = 3;
renderDashboard.away = () => hidden;
renderDashboard.seen = () => "whole";
const grid = {{ classList: {{ contains: () => veil-- > 0 }}, querySelector: () => (cards ? {{}} : null) }};
const $ = () => grid, dashGridShape = () => "", dashLayout = () => ({{}});
const afterFrames = (done) => {{ calls.push("wait"); setTimeout(done, 0); }};
const renderDashGlance = () => calls.push("glance"), renderDashMore = () => calls.push("more");
const refreshDashWidgets = (g, only) => calls.push([only({{ whole: true }}) === true, !only({{}})]);
{body}
{state}
renderDashboard.grown().then(() => process.stdout.write(JSON.stringify({{ calls, drawn: renderDashboard.drawn }})));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_rest_of_the_list_refreshes_only_the_widgets_that_read_it():
    got = _grown("veil = 2;")
    assert got["calls"] == ["wait", "wait", "glance", "more", [True, True]], "after the first draw's veil is down"
    assert got["drawn"]["seen"] == "whole"


@pytest.mark.parametrize(
    ("state", "calls"),
    [
        ("renderDashboard.load = 2;", ["page"]),  # drawn before this load: a space switch, an unlock
        ("renderDashboard.drawn = null;", ["glance", "more", [True, True]]),  # every start writes something of its own
        ("dashEditMode = true;", ["page"]),
        ("cards = false; renderDashboard.drawn = null;", ["glance", "more"]),  # its own draw is on the way
        ("hidden = true;", []),
    ],
)
def test_a_page_it_cannot_catch_up_is_drawn_whole_or_left_to_the_draw_on_its_way(state, calls):
    assert _grown(state)["calls"] == calls


def test_the_end_of_a_load_does_not_draw_the_page_again():
    load = (JS / "notes-list-load.js").read_text(encoding="utf-8")
    assert "renderDashboard()" not in load and "renderDashboard.grown()" in load
