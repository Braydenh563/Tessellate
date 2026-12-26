"""Source text: DOM builders inside sheets and menus, with no DOM here to run them.

Audit b3 and c3, the graph's small ones: suggested links name notes by their
title, "Link N at 70% or more" shows only when a pair qualifies, "Link to one" does
not offer the picked notes themselves, and the node menu puts the hover card
away."""

from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).parent.parent


def test_a_suggested_pair_is_named_by_its_titles() -> None:
    src = (ROOT / "src/tessellate/api/routes_entries_relations.py").read_text(encoding="utf-8")
    for side in ("a", "b"):
        assert f"manager_text.display_title(candidates[{side}].content, 60)" in src


def test_link_all_counts_and_hides() -> None:
    src = frontend_text("suggestions-inbox.js")
    assert "`ph:link Link ${sureCount} at ${Math.round(LINK_ALL_AT * 100)}% or more`" in src
    assert "linkSure.hidden = !sureCount;" in src


def test_link_to_one_leaves_the_picked_notes_out() -> None:
    assert "new Set(nodes.map((node) => node.id))" in frontend_text("graph-canvas-select.js")
    assert "!leaveOut?.has(e.id)" in frontend_text("selection.js")


def test_the_node_menu_puts_the_hover_card_away() -> None:
    menu = frontend_text("graph-canvas-select.js").split("function gcShowNodeMenu(")[1][:200]
    assert "gcHoverCardDismiss(s)" in menu
