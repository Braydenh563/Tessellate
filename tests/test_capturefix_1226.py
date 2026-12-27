"""Source text: a width, events and a redraw only a browser shows, beside behaviour tests of the other faults a
second reader and a first use found in "Earlier notes like this one" (2026-12-26)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tessellate.entry import manager_wiki
from tessellate.entry.link_wording import says_little

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_common_verbs_carry_no_match():
    assert all(says_little(w) for w in ("came", "went", "got", "made", "took", "said"))
    assert not says_little("sourdough")


def test_many_links_are_looked_up_in_one_read(session):
    from tessellate.entry.manager import create_entry

    made = [create_entry(session, c) for c in ("# Bread day\n\nx", "Bread day in June", "# Figs.\n\ny", "Other words")]
    session.commit()
    names = ["Bread day", "figs", "nothing here", "Bread day#Crumb"] + [f"missing {i}" for i in range(10)]
    one_by_one = {e.id for n in names if (e := manager_wiki.find_by_wiki_name(session, n))}
    assert made[0].id in one_by_one
    reads = []
    real = session.execute
    session.execute = lambda *a, **k: (reads.append(1), real(*a, **k))[1]
    try:
        assert manager_wiki.find_linked(session, names) == one_by_one
    finally:
        session.execute = real
    assert len(reads) == 1


def _node(script: str) -> str:
    return subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout.strip()


def _cut(name: str, start: str, end: str) -> str:
    source = (JS / name).read_text(encoding="utf-8")
    at = source.index(start)
    return source[at : source.index(end, at) + len(end)]


def test_every_toast_joins_a_name_and_a_stop_with_one_stop():
    rule = _cut("status.js", "toast.oneStop =", ";\n")
    said = ["Linked figs..", "Moved “Figs.”.", "Wait... done", "see ../x"]
    out = _node(f"const toast = {{}}; {rule} console.log(JSON.stringify({json.dumps(said)}.map(toast.oneStop)))")
    assert json.loads(out) == ["Linked figs.", "Moved “Figs”.", "Wait... done", "see ../x"]
    status = "".join((JS / name).read_text(encoding="utf-8") for name in ("status.js", "status-late.js"))
    assert status.count("toast.oneStop(") >= 3  # the notice, the one with a button, and the running job's own


def test_a_notes_arrival_is_named_for_the_sub_tab_on_screen():
    """Left unnamed, a note opened from Capture replaced the step, and Back went past the draft to the Dashboard."""
    rule = _cut("navigation-tabs.js", "switchTab.nameNotesStep =", "\n};")
    out = _node(
        "const switchTab = {}; const tabHistory = {index: 0, stack: [{tab: 'notes', section: null}]};"
        "const activeNotesSection = () => 'capture'; const paintTabHistory = () => {}; const routerOnVisit = () => {};"
        f"{rule} switchTab.nameNotesStep(); console.log(tabHistory.stack[0].section)"
    )
    assert out == "capture"


def test_the_server_coming_back_is_seen_at_once():
    """Source text: the wait between tries, the events that cut it short and the pill's own read."""
    banners = (JS / "status-banners.js").read_text(encoding="utf-8")
    assert '["online", "focus"]' in banners
    assert "refreshModelStatus();" in banners[banners.index("function noteServerUp") : banners.index("function scheduleServerDownRetry")]


def test_the_notes_tabs_fit_beside_the_connections_column():
    """Source text: a width only a browser measures. At 1280 touch the eight tabs ran 721px in 706 and "Promises" was cut."""
    css = (JS.parent / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
    assert re.search(r"\(pointer: coarse\) \{\s*#notes-subtabs > button \{\s*padding-inline: var\(--space-2\);", css)


def test_a_redrawn_list_asks_the_back_to_top_arrow_to_stand_clear():
    """Source text: the arrow rose off small buttons only when the page was scrolled, so rows drawn under it stayed covered."""
    close = (JS / "capture-close.js").read_text(encoding="utf-8")
    assert 'if (document.querySelector(".scroll-top.visible")) ensureModule("navLate").then(() => liftScrollTop());' in close
