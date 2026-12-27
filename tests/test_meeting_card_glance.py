"""A meeting card shows a glance, not its raw `## Agenda` text (ledger
libr-1011 row 1238). `meetingGlance` is run in node on the writer's own shape
(`entry/meetings.py`); the card wiring and CSS are read as source."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from tests._app_js import md_lists_js
from tests._js_scope import unwrapped
from tests._things import THINGS_JS

import pytest
from tests._app_js import day_words_js

ROOT = Path(__file__).resolve().parents[1]
CARDS = ((ROOT / "frontend/js/note-cards.js").read_text(encoding="utf-8") + unwrapped((ROOT / "frontend/js/entry-card.js").read_text(encoding="utf-8")))
REMINDERS = (ROOT / "frontend/js/shell-reminders.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/03-dashboard-widgets.css").read_text(encoding="utf-8")

MEETING = """---
type: Meeting
date: 2026-10-11 14:00
---
# Weekly sync

## Agenda
- budget review
- hiring

## Notes
we talked

## Decisions
- ship on friday
- drop the beta

## Action items
- [ ] Send the deck @Sam by Friday
- [x] Book the room
- [ ] Call Priya
"""


def _block(source: str, start: str, end: str) -> str:
    begin = source.index(start)
    return source[begin : source.index(end, begin) + len(end)]


def _glance(content: str, types=("Meeting",), **props):
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    script = (
        md_lists_js()
        + THINGS_JS
        + "thingKind.link = (kind, id, words) => words;\n"
        + "const clockOptions = () => ({ hour12: false });\n"
        + day_words_js()
        + _block(REMINDERS, "function stripFrontmatter(text) {", "\n}\n")
        + _block(CARDS, "const MEETING_GLANCE_SECTIONS = {", "};\n")
        + _block(CARDS, "const MEETING_EMPTY_ITEM =", ";\n")
        + _block(CARDS, "const meetingByTypeOrTag =", ";\n")
        + _block(CARDS, "function meetingAgendaGlance(", "\n}\n")
        + _block(CARDS, "function meetingGlance(entry) {", "\n}\n")
        + "\nconst [content, types, props] = JSON.parse(process.argv[1]);\n"
        "process.stdout.write(JSON.stringify(meetingGlance({ content, properties: { type: types, ...props } })));\n"
    )
    out = subprocess.run([node, "-e", script, json.dumps([content, list(types), props])], capture_output=True, text=True, timeout=60, check=False)
    assert out.returncode == 0, out.stderr
    #: The people are presses among the words (L-general-3325): the line as it reads.
    return [{**row, "text": "".join(row["text"]) if isinstance(row["text"], list) else row["text"]} for row in json.loads(out.stdout) or []] or None


def test_the_four_sections_read_for_one_line_each():
    rows = _glance(MEETING)
    assert rows == [
        {"label": "Agenda", "text": "budget review (+1)"},
        {"label": "Decisions", "text": "2: ship on friday"},
        {"label": "Open actions", "text": "2: Send the deck @Sam by Friday"},
    ]


def test_a_finished_list_says_so_and_an_empty_meeting_says_nothing_yet():
    done = "## Action items\n- [x] one\n- [x] two\n"
    assert _glance(done) == [{"label": "Actions", "text": "all 2 done"}]
    assert _glance("# Standup\n\n## Agenda\n\n## Notes\n\n## Decisions\n\n## Action items\n") == [{"label": "", "text": "Nothing written yet."}]


def test_blank_list_placeholders_are_not_decisions_or_actions():
    """L-world-class-48: a template's empty `- ` and `- [ ] ` lines counted as 1 decision and 1 open action."""
    blank = "## Decisions\n- \n-\n\n## Action items\n- [ ] \n- [ ]\n* [x] \n1. \n"
    assert _glance(blank) == [{"label": "", "text": "Nothing written yet."}]
    mixed = "## Decisions\n- \n- ship it\n\n## Action items\n- [ ] \n- [ ] call Priya\n"
    assert _glance(mixed) == [
        {"label": "Decisions", "text": "1: ship it"},
        {"label": "Open actions", "text": "1: call Priya"},
    ]


def test_only_a_meeting_gets_one():
    assert _glance("## Agenda\n- x", types=("Recipe",)) is None
    assert _glance("## Agenda\n- x", types=()) is None


def test_the_card_holds_glance_and_body_and_a_class_says_which_shows():
    assert "const glance = meetingGlance(entry);" in CARDS
    assert "const isLong = !glance && (" in CARDS
    assert 'li.classList.toggle("meeting-open", expandedNotes.has(entry.id) || searchHighlightTerms(entry.id).length > 0);' in CARDS
    assert ".meeting-card:not(.meeting-open):not(.row-expanded) > .entry-content" in CSS
    assert ".meeting-card.row-expanded > .meeting-glance" in CSS
    glance_code = _block(CARDS, "if (glance) {", "li.appendChild(content);\n  }")
    assert "innerHTML" not in glance_code


def test_when_and_who_come_first_from_the_properties():
    """L662: a meeting card says when and with whom before what was settled."""
    rows = _glance(MEETING, date=["2026-11-20 14:00"], attendees=["Sam", "Ana", "Priya", "Lee"])
    assert [r["label"] for r in rows] == ["When", "Agenda", "Decisions", "Open actions"]
    assert "14:00" in rows[0]["text"] and "20" in rows[0]["text"]
    assert rows[0]["text"].endswith("· with Sam, Ana, Priya and 1 more")
    empty = _glance("# Standup\n\n## Agenda\n\n## Notes\n", attendees=["Sam"])
    assert empty == [{"label": "With", "text": "Sam"}, {"label": "", "text": "Nothing written yet."}]


def test_a_meeting_card_says_when_and_who_once():
    """Audit a3: the properties table repeated the When line and the meeting chip; L-general-12005: nor the raw
    "finished" stamp."""
    assert re.search(r"filter\(\(\[key\]\) => !\(glance && /\^\(type\|date\|attendees\|finished\)\$/\.test\(key\)\)\)", CARDS)
