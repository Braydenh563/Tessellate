"""Source text: layout widths need a browser; the sweeps are in the CHANGELOG line.

Lane WL (the owner, 2026-12-13, Windows, dark, about 940 to 1000 wide):
the tab strip took a second row, read as a black slab, the sidebar rail touched
the content, and the chat sidebar's heading was cut to "C.". Measured with
Playwright every 5px from 600 to 1300 at DPR 1, 1.25 and 1.5."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "frontend" / "css"


def _read(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (CSS / name).read_text(encoding="utf-8"), flags=re.S)


def _block(text: str, head: str) -> str:
    """The body of the first at-rule whose prelude is `head`, braces balanced."""
    i = text.index(head)
    j = text.index("{", i) + 1
    depth = 1
    k = j
    while depth:
        depth += {"{": 1, "}": -1}.get(text[k], 0)
        k += 1
    return text[j : k - 1]


SHELL = _read("00-tokens-shell.css")
RESP = _read("10-responsive.css")
MISC = _read("07-whiteboard-misc.css")


def test_switcher_name_leaves_below_1100():
    """941 to 955 wrapped once the name came back (82px); it now returns at 1100, a Phase 9 line."""
    i = MISC.index(".space-switcher-name {\n    display: none;")
    assert MISC.rindex("@media", 0, i) == MISC.rindex("@media (max-width: 1099.98px)", 0, i)


def test_narrowest_labelled_band_closes_a_step():
    """820 to 849 needed 437px in 410 to 435: band 2's tab sides and the 940 band's bar gap close a step, no new width query."""
    band = _block(RESP, "@media (min-width: 820px) and (max-width: 1199.98px)")
    assert re.search(r"#tab-bar button\s*\{[^}]*padding-inline: var\(--space-2\)", band)
    narrow = _block(SHELL, "@media (max-width: 940px)")
    assert re.search(r"header#top-bar\s*\{\s*gap: var\(--space-1\)", narrow)


def test_the_tab_strip_is_no_dark_well():
    """`--field-inset` was black at 28% in dark. The rule moved with L-ui-modernisation-6950: the strip has no ground
    in either mode (DESIGN.md, "Page anatomy" 5), so there is no well to be too dark."""
    m = re.search(r"\n#tab-bar\s*\{([^}]*border-radius: var\(--radius-lg\)[^}]*)\}", SHELL)
    assert m and "background" not in m.group(1) and "box-shadow" not in m.group(1)


def test_parked_sheet_rail_keeps_the_gutter():
    """Below 820 the rail sat at x 0 against the content; now x 8 to 68, content at 76."""
    i = MISC.index("clip-path: inset(0 0 0 calc(100% - max(")
    band = _block(MISC[MISC.rindex("@media (max-width: 819.98px)", 0, i):], "@media (max-width: 819.98px)")
    assert "clip-path: inset(0 0 0 calc(100% - max(" in band and "inset) - 100%));" in band
    assert "left: var(--page-gutter)" in band
    #: The phone's sheet takes `left: 0` again (it opened 13px in, phonesidebar.js
    #: in CI), so -100% parks it wholly off as -110% did past the gutter.
    assert re.search(r"#skills-sidebar\s*\{\s*left: 0;\s*\}\s*#sidebar:not\(\.sidebar-sheet-open\)", MISC)
    assert re.search(r"#skills-sidebar:not\(\.sidebar-sheet-open\)\s*\{\s*transform: translateX\(-100%\);", MISC)
    assert "clip-path: none" in band
    assert band.count("+ var(--page-gutter)") >= 2


def test_chat_sidebar_heading_rule_targets_the_view_menu():
    """The old `.select-shell` selector matched nothing once the sort became a menu."""
    side = _read("05-sidebars-themes.css")
    rule = _block(side, "@container sidebar (max-width: 13rem)")
    assert "#chat-sidebar .sidebar-head .chat-sidebar-view" in rule
    assert ".sidebar-head .select-shell" not in rule
