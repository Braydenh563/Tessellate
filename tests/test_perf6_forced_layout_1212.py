"""L-general-500 to 503: four forced layouts from the 2026-12-12 perf audit, pinned by shape.

Measured at 4x CPU on 200 notes (long-animation-frame, forcedStyleAndLayoutDuration per script):
the theme toggle forced 148, 227 and 50 ms from a `getComputedStyle` flush, and closing the finder
forced 74, 99 and 80 ms from `focus()` right after the overlay's class write; both read 0 ms after.
The Notes subtab switch no longer restarts its fade by a width read (it was fixed under
L-general-435/440), and the help popover's reads now all come before its writes.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def _body(source: str, head: str) -> str:
    start = source.index(head)
    depth = 0
    for i in range(source.index("{", start), len(source)):
        depth += source[i] == "{"
        depth -= source[i] == "}"
        if depth == 0:
            return source[start : i + 1]
    raise AssertionError(head)


def test_subtab_switch_restarts_its_fade_without_a_read() -> None:
    nav = frontend_text("navigation-tabs.js")
    assert "arriving.offsetWidth" not in nav
    assert "void arriving" not in nav


def test_theme_repaint_does_not_flush_style_in_the_click() -> None:
    body = _body(frontend_text("settings.js"), "function repaintThemeAtOnce(")
    code = "\n".join(line for line in body.splitlines() if not line.strip().startswith("//"))
    assert "getComputedStyle" not in code
    assert "theme-switching" in body, "transitions stay suppressed by the class"


def test_closing_the_finder_does_not_focus_in_the_closing_frame() -> None:
    body = _body(frontend_text("search.js"), "function closeFinder(")
    assert "setTimeout" in body
    assert body.index("setTimeout") < body.index("opener.focus(")
    assert "preventScroll: true" in body


def test_help_popover_reads_before_it_writes() -> None:
    body = _body(frontend_text("menus-help.js"), "function placeHelpPopover(")
    first_write = body.index("panel.style.maxHeight")
    for read in ("panel.scrollHeight", "panel.clientHeight", "getBoundingClientRect()"):
        assert body.rindex(read) < first_write or read not in body[first_write:], read
