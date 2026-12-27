"""Source text: layout is measured in a browser, which this suite does not run; the rules that were measured there are held here.

Shared surfaces, design pass 2026-12-22: the notifications foot, the find bar on a
phone, the palette's field, the agent popup's groups, the tray and sheet heads."""
from __future__ import annotations

import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
JS = FRONTEND / "js"
CSS = FRONTEND / "css"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_the_notification_lists_two_actions_are_words() -> None:
    foot = _read(FRONTEND / "index.html").split('class="notif-tools-acts"', 1)[1].split("</span>", 1)[0]
    words = [re.sub(r"<[^>]+>", "", b).strip() for b in re.findall(r"<button.*?</button>", foot, flags=re.S)]
    assert words == ["Read all", "Clear all"]
    assert "icon-only" not in foot


def test_a_rows_toggle_draws_what_a_press_does() -> None:
    js = _read(JS / "notifications.js")
    assert 'unread ? "ph:envelope-open" : "ph:envelope-simple"' in js


def test_the_find_bar_spans_a_phone() -> None:
    css = _read(CSS / "01-forms-settings.css")
    phone = [b for b in css.split("@media (max-width: 599.98px)")[1:] if "#global-find-bar {" in b[:900]]
    assert phone and "inset-inline: var(--space-4)" in phone[0][:900]


def test_the_palettes_field_is_the_search_field_recipe() -> None:
    html = _read(FRONTEND / "index.html")
    before, after = html.split('id="finder-input"', 1)
    assert "search-field-icon" in before[-400:]
    assert "search-field-input" in after[:200]


def test_a_starters_heading_keeps_its_own_margins() -> None:
    """`.command-palette-intro p` outranked `.starter-verb`, so each heading sat 6px under
    the group above and 14px over its own rows; now 16px and 10px."""
    css = _read(CSS / "07-whiteboard-misc.css")
    assert re.search(r"^\.command-palette-intro > p \{", css, flags=re.M)
    assert not re.search(r"^\.command-palette-intro p \{", css, flags=re.M)


def test_an_empty_tray_offers_nothing_to_clear() -> None:
    draw = _read(JS / "obj-tray.js").split("function objTrayDraw", 1)[1].split("\n}\n", 1)[0]
    line = next(row for row in draw.splitlines() if "Clear all" in row)
    assert "length" in line or "length" in draw[: draw.index("Clear all")]


def test_a_sheets_title_and_its_help_take_the_room_together() -> None:
    css = _read(CSS / "07-whiteboard-misc.css")
    assert re.search(r"\.sheet-head > \.help-head \{\s*flex: 1 1 auto;", css)
    assert re.search(r"\.sheet-head > \.help-head > \.sheet-title \{\s*flex: 0 1 auto;", css)


def test_a_toasts_repeat_count_never_breaks() -> None:
    css = _read(CSS / "01-forms-settings.css")
    rule = css.split(".toast-msg > .toast-count {", 1)[1].split("}", 1)[0]
    assert "white-space: nowrap" in rule
