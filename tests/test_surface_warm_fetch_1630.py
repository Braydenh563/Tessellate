"""Source text: the rule is where each page's markup lives and who fetches it, a fact about files and the warm loop, not browser behaviour.

L-general-1630: Reminders, Timeline, Chat, Graph, Documents, Notes and Library are fetched files, fetched in idle time so their first press finds the text in.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text
from tests._surface_assets import surface_text

RAW = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_bytes().decode("utf-8")


def _stub(name: str) -> str:
    return re.search(rf'<script type="text/x-surface" data-surface="{name}"([^>]*)></script>', RAW).group(1)


def test_each_moved_page_is_a_stub_naming_its_file_and_its_ids():
    for name, file, mark in (
        ("reminders", "reminders", 'id="reminder-compose"'),
        ("timeline", "timeline", 'id="timeline-search"'),
        ("chat", "chat", 'id="chat-sidebar"'),
        ("graph", "graph", 'id="graph-canvas"'),
        ("documents", "documents", 'id="doc-editor"'),
        ("notes", "notes", 'id="sidebar-find"'),
        ("library", "library", 'id="library-subtabs"'),
    ):
        stub = _stub(name)
        assert f'data-src="/surfaces/{file}.html?v=' in stub and " data-warm" in " " + stub.strip(), name
        assert mark not in RAW and mark in surface_text(file), name
        listed = re.search(r'data-ids="([^"]*)"', stub).group(1).split(" ")
        assert listed == list(dict.fromkeys(re.findall(r'\sid="([^"]+)"', surface_text(file)))), name


def test_the_warm_loop_fetches_one_warm_page_a_slot_and_never_retries_a_failure():
    js = frontend_text("settings-body.js")
    warm = js[js.index("  warm() {") :][:3500]
    assert '"warm" in entry.tpl.dataset && !entry.tried' in warm and "SURFACES.load(fetching[0])" in warm
    assert "entry.tried = true" in js
