"""Source text: each fix was measured in the running app, and the browser cannot run in the suite, so the source is what stays pinned.

Audit 1221 UI findings (L-ui-modernisation-2060 to 2063, L-general-2071), pinned as source facts.

Each was reproduced and measured in the running app (HANDOVER/CHANGELOG carry the numbers); these keep the cause fixed.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _css(name: str) -> str:
    return (ROOT / "frontend" / "css" / name).read_text(encoding="utf-8")


def _js(name: str) -> str:
    return (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")


def test_the_connections_rail_follows_the_filtered_list():
    load = _js("notes-list-load.js")
    assert "noteEngine.shown?.find((entry) => entry.id === notesRailId" in load
    assert "noteEngine.shown = visible;" in _js("notes-list-view.js")


def test_the_tidy_count_never_covers_the_glyph():
    """The fault was the count over the broom. It stood above it; now it sits beside the word, in the flow (design pass,
    2026-12-22), so nothing places it over anything."""
    block = re.search(r"#notes-tidy > \.tab-badge \{(.*?)\}", _css("05-sidebars-themes.css"), re.S).group(1)
    assert "position: absolute" not in block and "top:" not in block
    page = (ROOT / "frontend" / "surfaces" / "notes.html").read_text(encoding="utf-8")
    tidy = page[page.index('id="notes-tidy"') :]
    tidy = tidy[: tidy.index("</button>")]
    assert tidy.index("ph-broom") < tidy.index('class="dock-word"') < tidy.index('id="notes-tidy-count"')


def test_the_phone_mic_switches_do_not_bleed_past_the_host():
    css = _css("meetings-lazy.css")
    assert '#settings-modal .settings-group .mic-controls label.setting-check:has(> input[type="checkbox"])' in css


def test_a_wrong_password_names_the_way_out():
    line = "That password is wrong. Try again, or use Forgot your password."
    assert f'WRONG_PASSWORD_LINE = "{line}"' in (ROOT / "src/tessellate/api/routes_auth.py").read_text(encoding="utf-8")


def test_the_sidebar_resize_handle_is_itself_a_24px_target():
    css = _css("05-sidebars-themes.css")
    block = re.search(r":is\(#sidebar, #chat-sidebar, #doc-sidebar, #skills-sidebar\) > \.sidebar-resize,\n\.web-panel-resize \{(.*?)\}", css, re.S).group(1)
    assert "width: 1.5rem" in block


def test_2070_favouriting_announces_and_flashes_the_moved_row():
    from tests._app_js import app_js_text

    js = app_js_text()
    start = js.index("function favouriteButton(entry)")
    body = js[start : start + 3500]
    assert "announce(was ?" in body and "noteRowFor(entry.id)" in body and 'classList.add("flash")' in body
