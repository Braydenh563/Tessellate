"""Source text: the sizes are CSS cascade rules and a title string in index.html; no layout engine runs in pytest (measured separately with getBoundingClientRect).

UX audit sizes, document dock and graph zoom (L-world-class-370 to 374).

Measured at 390/1024/1440 with getBoundingClientRect; these pin the cascade
that produced each number, since a lint cannot see a rendered page.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._css_paths import css08_text

CSS_DIR = Path("frontend/css")


def _css(name: str) -> str:
    return (CSS_DIR / name).read_text(encoding="utf-8")


def _rule(text: str, selector: str) -> str:
    start = text.index(selector + " {")
    return text[start : text.index("}", start)]


def test_view_seg_buttons_are_a_finger_wide_and_tall_on_a_phone_370():
    """Edit and Read measured 37.1x36 in a 44px seg beside 44x44 neighbours."""
    # The phone document rules moved from 10-responsive.css to 07 on the other branch (merge of PR 227).
    css = _css("07-whiteboard-misc.css")
    # The wide-touch rule (L-ui-modernisation-1364) comes after this one, so the phone rule is the last one under max-width.
    start = css.rindex("  #tab-documents :is(#doc-view-seg, #doc-diagram-seg) > button {", 0, css.index("@media (pointer: coarse) and (min-width: 820px)"))
    rule = css[start : css.index("}", start)]
    assert "(max-width: 599.98px)" in css[css.rindex("@media", 0, start) :][:40]
    assert "min-height: var(--target-min)" in rule
    assert "min-width: var(--target-min)" in rule


def test_doc_dock_keeps_the_dock_recipe_padding_on_a_phone_371():
    """The 4px phone override left the doc dock at 4px, the writing room's
    dock at 8px 9.6px; both now take the recipe's tokens."""
    for name in ("10-responsive.css", "07-whiteboard-misc.css"):
        assert not re.search(r"#tab-documents \.dock\.doc-dock \{[^}]*padding", _css(name)), name
    # `.dock {` opens more than one rule (the recipe, the surface, the sticky one); the surface rule holds the padding.
    sheet = css08_text()
    rules = [sheet[m.start() : sheet.index("}", m.start())] for m in re.finditer(r"(?m)^\.dock \{", sheet)]
    assert any("padding: var(--space-3) var(--space-4);" in rule for rule in rules)


def test_collapsed_doc_dock_icons_are_as_wide_as_the_row_is_tall_372():
    """Format, AI edit and Snippets collapsed to 28x32 beside 32x32 buttons."""
    css = _css("library-lazy.css")
    assert "flex: 0 0 var(--target-min);" not in css[css.index("container: docdock") :]
    # The sizing is now two shared rules (the text-hidden one and the code-file one) rather than one per button, so the pin
    # is that each of the three buttons sits in a selector list whose body carries the width.
    sized = " ".join(m.group(1) for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]*)\{[^{}]*flex: 0 0 max\(var\(--control-h\), var\(--target-min\)\);", css))
    for button in ("#doc-ai", "#doc-format-show", "#doc-code-snippets-open"):
        assert button in sized, button


def test_graph_zoom_buttons_follow_the_control_token_with_no_px_override_373():
    """33.6px at 1440 is 2rem under a larger text size, not a 34px literal:
    the only size rules are the token formula and the phone floor."""
    base = _rule(_css("02-chat-graph.css"), ".graph-zoom-btn")
    assert "width: max(var(--control-h-lg), var(--target-min))" in base
    assert "height: max(var(--control-h-lg), var(--target-min))" in base
    for name in sorted(p.name for p in CSS_DIR.glob("*.css")):
        for chunk in _css(name).split("}"):
            head, _, body = chunk.partition("{")
            if "graph-zoom" in head:
                assert not re.search(r"(?:width|height):\s*\d+(?:\.\d+)?px", body), name


def test_graph_zoom_in_title_names_ctrl_plus_374():
    html = Path("frontend/index.html").read_text(encoding="utf-8")
    assert 'id="graph-zoom-in" class="icon-only graph-zoom-btn" title="Zoom in (Ctrl+Plus or Ctrl+=)"' in html
    from tessellate.ai.help_chat import HELP_TOPICS

    body = str(next(t["body"] for t in HELP_TOPICS if t["id"] == "graph"))
    assert "Ctrl+Plus" in body and "Ctrl+0" in body
