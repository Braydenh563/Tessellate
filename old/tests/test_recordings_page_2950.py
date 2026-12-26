"""Source text: no browser runs in this suite; measured by hand at 390, 1024, 1440 and 2000 on 2026-12-23. Recordings has the
chosen recording's page beside its list (L-ui-modernisation-2950), as Files, Bookmarks and Contacts have; under its row on a phone."""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import app_js_text, frontend_text

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
PAGE = frontend_text("meetings-recordings-page.js")
ROWS = frontend_text("meetings-recordings.js")
CSS = (FRONTEND / "css/meetings-lazy.css").read_text(encoding="utf-8")


def test_the_page_is_the_shared_side_pane_and_comes_with_the_bundle():
    bundle = re.search(r"\n  meetings: \[(\W/css.*?)\],\n", app_js_text()).group(1)
    assert bundle.index("side-pane.js") < bundle.index("meetings-recordings-page.js")
    assert "file-preview-lazy.css" in bundle and "pane = sidePane({" in PAGE
    html = (FRONTEND / "surfaces/library.html").read_text(encoding="utf-8")
    section = html[html.index('id="library-view-recordings"') :]
    assert 'class="card glass beside"' in section[:200]
    assert '<div class="beside-list"><ul id="recordings-list"' in section


def test_a_row_is_its_name_and_facts_and_the_rest_is_the_page():
    row = ROWS[ROWS.index("function recordingRow(rec, was) {") : ROWS.index("function recordingRowAgain(")]
    assert "li.append(play, name, facts, more);" in row
    assert "recordingWave(" not in row and "recordingSpeed(" not in row
    for part in ("recordingWave(rec, audio, time)", "recordingSpeed(audio)", 'part("Marks"', 'part("Transcript"', "kit.askTranscribe(rec)"):
        assert part in PAGE, part
    assert "recording-fold" not in ROWS + PAGE + CSS, "no fold is left over"


def test_a_list_drawn_again_does_not_cut_off_what_plays():
    """Each redraw made a new audio element: what was playing went on with no button that could stop it."""
    assert 'was?.audio || document.createElement("audio")' in ROWS
    render = ROWS[ROWS.index("async function renderRecordings()") :]
    assert "row.recording.audio.pause()" in render[: render.index("//: **A redrawn list keeps its place**")]


def test_a_transcript_line_reads_from_the_left_in_plain_weight():
    """A line is a button, and a button centres its words in bold: every line began somewhere else."""
    line = re.search(r"\n\.recording-line \{[^}]*\}", CSS).group(0)
    assert "justify-content: flex-start" in line and "font-weight: 400" in line
