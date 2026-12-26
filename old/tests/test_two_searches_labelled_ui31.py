"""Source text: the frontend has no JS test runner here; a browser sweep shows the behaviour, and this pins the code path that gives it.

Ctrl+K and Ctrl+P each say what the other is for (L-ui-modernisation-31).

The trust read found two overlapping searches with no stated difference.
Decision (hub-delegated 2026-11-30): label, not merge. The palette is for
commands and places with a few notes; Find anything searches everything kept,
with filters. Each help names the other, and so does the Guide topic.
"""

from __future__ import annotations

from pathlib import Path
from tests._guide import guide

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


def _block(open_tag: str) -> str:
    at = HTML.index(open_tag)
    return HTML[at : HTML.index("</div>", at)]


def test_the_palette_help_points_to_find_anything() -> None:
    block = _block('id="palette-help"')
    assert "Find anything searches all you keep" in block and 'data-keys="findAnything"' in block


def test_find_anything_help_points_to_the_palette() -> None:
    assert "command palette" in guide("find-anything", "search")


def test_the_guide_topic_says_which_is_for_what() -> None:
    from tessellate.ai.help_topics_more import MORE_TOPICS  # noqa: PLC0415

    body = next(t["body"] for t in MORE_TOPICS if t["id"] == "find-anything")
    assert "The command palette (Ctrl+K) is for commands and places" in body
