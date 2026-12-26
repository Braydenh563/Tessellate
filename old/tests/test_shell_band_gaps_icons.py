"""Two owner reports from a Windows window about 800 CSS px wide (2026-12-13).

1. The header tab strip showed only the chosen tab: from 600 to 820 the
   inactive tabs' captions are hidden (the 1717 zoom pass, "the others are
   icons"), but `.tab-icon` is `display: none` everywhere above 600, so each
   inactive tab was an empty 44px box. Any band that hides the captions must
   show the icons. Measured before the fix at 800 and 600: icon and caption
   both `display: none` on six of seven tabs.
2. Below 820 the sidebars are fixed sheets pinned to the header and the status
   bar, so the rail ran flush into both while the main card beside it keeps the
   page's own insets (`--page-top`, `--page-bottom`, 8px at 800).
"""

from __future__ import annotations

import re

from tests._css_paths import CSS_FILES

CSS = "\n".join(p.read_text(encoding="utf-8") for p in CSS_FILES if p.exists())
CLEAN = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)


def _blocks(text: str):
    """Yield (prelude, body) for each top-level @media block, then ("", every top-level rule)."""
    plain, depth, start, open_at = [], 0, 0, 0
    for i, c in enumerate(text):
        if c == "{":
            if depth == 0:
                open_at = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                head = text[start:open_at].strip()
                if head.startswith("@media"):
                    yield head, text[open_at + 1 : i]
                elif not head.startswith("@"):
                    plain.append(text[start : i + 1])
                start = i + 1
    yield "", "\n".join(plain)


def _range(prelude: str) -> tuple[float, float] | None:
    """The width range of a plain width query, or None for anything else (print, hover, height)."""
    if not prelude:
        return (0, 1e9)
    q = prelude[len("@media") :].strip()
    if re.search(r"print|hover|pointer|height|prefers|forced|not ", q):
        return None
    lo = re.search(r"min-width:\s*([\d.]+)px", q)
    hi = re.search(r"max-width:\s*([\d.]+)px", q)
    if not lo and not hi:
        return None
    return (float(lo.group(1)) if lo else 0, float(hi.group(1)) if hi else 1e9)


def _rules(body: str):
    for sel, decl in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", body):
        yield " ".join(sel.split()), decl


def test_a_band_that_hides_the_captions_shows_the_icons():
    hiding, showing = [], []
    for prelude, body in _blocks(CLEAN):
        rng = _range(prelude)
        if rng is None:
            continue
        for sel, decl in _rules(body):
            disp = re.search(r"display:\s*([a-z-]+)", decl)
            if not disp:
                continue
            parts = [s.strip() for s in sel.split(",")]
            if "#tab-bar button:not(.active) .tab-label" in parts and disp.group(1) == "none":
                hiding.append(rng)
            if disp.group(1) != "none" and any(p.endswith(".tab-icon") and ".active" not in p.replace(":not(.active)", "") for p in parts):
                showing.append(rng)
    assert hiding, "the caption-hiding rule was not found: has the tab strip moved?"
    for lo, hi in hiding:
        assert any(slo <= lo and shi >= hi for slo, shi in showing), (
            f"captions hidden from {lo} to {hi}px with no icon shown: inactive tabs are empty"
        )


def _sheet_rules(band: str) -> list[str]:
    out = []
    for prelude, body in _blocks(CLEAN):
        if prelude.replace(" ", "") != f"@media(max-width:{band}px)":
            continue
        for sel, decl in _rules(body):
            if sel.startswith("#sidebar, #chat-sidebar, #doc-sidebar") and re.search(r"\b(top|bottom):", decl):
                out.append(decl)
    return out


def test_the_sidebar_sheet_keeps_the_page_insets_below_820():
    rules = _sheet_rules("819.98")
    assert rules, "the sidebar sheet rule was not found in the 819.98px band"
    decl = " ".join(rules)
    assert re.search(r"top:\s*calc\(var\(--header-h\)\s*\+\s*var\(--page-top\)\)", decl), decl
    assert re.search(r"bottom:\s*calc\(var\(--status-bar-h\)\s*\+\s*var\(--page-bottom\)\)", decl), decl


def test_the_phone_sheet_keeps_the_bottom_inset_above_the_tab_bar():
    decl = " ".join(_sheet_rules("599.98"))
    m = re.search(r"bottom:\s*([^;]+);", decl)
    assert m and "--bottom-tabs-h" in m.group(1) and "--page-bottom" in m.group(1), decl
