"""Source text: frontend/index.html, frontend/js/navigation-scroll.js.

L-general-882: every role="tablist" written in the page names the panel each of
its tabs controls and gives each tab an id (the Library strip had 9 tabs, no
aria-controls and 8 without an id), holds one Tab stop (the others tabindex -1)
and the Library strip moves between its tabs with the arrow keys."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
# Written without a panel of their own: the picker's tabs filter one list.
NO_PANEL = {"note-picker-sources"}


def _static_tablists():
    for m in re.finditer(r'<div[^>]*role="tablist"[^>]*>', HTML):
        ident = re.search(r'id="([^"]+)"', m.group(0))
        body = HTML[m.end() : m.end() + 6000]
        end = re.search(r"\n\s*</div>", body)
        tabs = re.findall(r'<button[^>]*role="tab"[^>]*>', body[: end.start() if end else len(body)])
        yield (ident.group(1) if ident else m.group(0)[:60]), tabs


def test_every_tab_of_a_written_tablist_names_its_panel():
    bad = [
        (name, t[:90])
        for name, tabs in _static_tablists()
        if name not in NO_PANEL
        for t in tabs
        if "aria-controls=" not in t
    ]
    assert not bad, bad


def test_the_library_strip_has_ids_one_tab_stop_and_arrow_keys():
    tabs = dict(_static_tablists())["library-subtabs"]
    assert len(tabs) == 10 and all('id="' in t for t in tabs)
    assert sum('tabindex="-1"' not in t for t in tabs) == 1
    js = (ROOT / "frontend" / "js" / "navigation-scroll.js").read_text(encoding="utf-8")
    assert "ArrowRight" in js and "Home" in js and "b.tabIndex" in js
