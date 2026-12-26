"""A collapsed sidebar peeked open keeps its head's controls clear of the pin.

INBOX 495 (the owner, with a screenshot): "when the skill logs sidebar is
collapsed and temporarily expanded, the clear button and pin button clash".
Measured at 1440, the gap between Clear and the pin was 6.4px pinned open and
-5.6px peeked (an overlap), from two causes the stylesheet cannot show at a
glance: the peek moved the toggle 4px further in than the pinned position
the head's reserve is measured from, and an id rule that folds Skill logs'
children toward the right edge out-ranked the peek's `transform: none`, so
its head stayed shifted 8px under the toggle. The sweep that measures it is
`scratchpad/ui-sweeps/skillslogshead.js`; this holds the two rules.
"""

from __future__ import annotations

from tests._css_paths import CSS_DIR
import re


def _css(name: str) -> str:
    return (CSS_DIR / name).read_text(encoding="utf-8")


def _body(css: str, selector: str) -> str:
    at = css.find(selector)
    assert at >= 0, selector + " is gone"
    start = css.index("{", at)
    return css[start + 1:css.index("}", start)]


def test_the_peeked_toggle_stays_where_the_rail_had_it():
    """Was "sits where the pinned one does", at the right. A press on the rail's button first opened the peek, which
    moved the button 200px away and put Notes' "Hide categories" under the pointer, so the sidebar never opened again
    (blind test, w-dsgn-notes-1222). What INBOX 495 wants still holds: the head's reserve is on the toggle's side."""
    css = _css("07-whiteboard-misc.css")
    toggle = _body(css, ".layout-sidebar-collapsed>.sidebar-collapsed:hover .sidebar-collapse-toggle")
    assert "left: var(--space-2)" in toggle and "right: auto" in toggle
    head = _body(css, ".layout-sidebar-collapsed>.sidebar-collapsed:hover > :is(.sidebar-head, .doc-sidebar-tabs)")
    assert "padding-inline: var(--sidebar-toggle-lane) 0" in head


def test_skill_logs_rail_is_on_the_right_and_keeps_its_toggle_there():
    css = _css("07-whiteboard-misc.css")
    rail = ".layout-sidebar-collapsed > #skills-sidebar.sidebar-collapsed > "
    toggle = dict(re.findall(r"([\w-]+):\s*([^;]+);", _body(css, rail + ".sidebar-collapse-toggle")))
    head = dict(re.findall(r"([\w-]+):\s*([^;]+);", _body(css, rail + ".sidebar-head")))
    #: Pinned to the right edge (the base rule's `left` let go), so the head keeps its lane on that side and none on the other.
    assert toggle["left"] == "auto" and toggle["right"] not in ("auto", "0")
    assert head["padding-inline"].split() == ["0", "var(--sidebar-toggle-lane)"]


def test_skill_logs_peeked_head_is_not_shifted():
    """The peek is a variable the aside sets (07-whiteboard-misc.css says why), so the id rule's
    own `--sb-peek-transform` must be reset by an id selector of the same rank, hover and focus."""
    css = _css("07-whiteboard-misc.css")
    for state in (":hover", ":is(:focus-visible, :has(:focus-visible))"):
        at = css.find(".layout-sidebar-collapsed > #skills-sidebar[data-resizable].sidebar-collapsed" + state)
        assert at >= 0, "the id-specific fold transform on #skills-sidebar needs its own peek reset: " + state
        body = css[css.index("{", at) :]
        assert "--sb-peek-transform: none" in body[: body.index("}")]
    fold = css.index("#skills-sidebar[data-resizable].sidebar-collapsed {")
    assert "--sb-peek-transform: translateX(var(--space-3))" in css[fold : css.index("}", fold)]
