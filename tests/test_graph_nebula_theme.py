"""The nebula's additive blend follows the ground the map paints on, not the data-theme attribute (L-graph-26): the "system" theme has no attribute."""

from __future__ import annotations

from tests._app_js import raw_with_pieces

REGIONS = raw_with_pieces("graph-canvas-regions.js")


def test_the_nebula_reads_dark_from_the_card_token_not_the_attribute_alone() -> None:
    body = REGIONS[REGIONS.index("function gcDrawNebulae(") :]
    head = body[: body.index("const groups")]
    assert "gcTokens.card" in head and "gcHexToRgb" in head
    assert head.count('getAttribute("data-theme")') == 1 and "? " in head
