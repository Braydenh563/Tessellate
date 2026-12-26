"""Source text: L-chat-1655, a speech bubble with a "Set a reminder" button ran past the enlarged companion card.

Owner report: in the enlarged companion panel the bubble's right edge sat 35px past the card's (bubble 675 to 931
against the card's 544 to 896 at 1440 wide), and the card clips, so the button was cut off. The bubble hangs from
the figure's corner and was clamped only to the window. Now it is kept inside the card (translate, measured after the
fit settles): bubble 632 to 888 in the same card, and 362 to 618 against 274 to 626 at 900 wide."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "frontend/js/avatars-lines.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/characters-lazy.css").read_text(encoding="utf-8")


def test_the_bubble_is_kept_inside_the_enlarged_card():
    fit = re.search(r"const fitInCard = \(bubble, card\) => \{(.*?)\n    \};", JS, re.S)
    assert fit, "the in-card clamp is gone"
    body = fit.group(1)
    assert "card.getBoundingClientRect()" in body and "edge.right" in body and "edge.left" in body
    assert "style.translate" in body
    say = re.search(r"function nameMarkSay\(.*?\n  \}", JS, re.S).group(0)
    assert 'closest(".nm-viewer-card")' in say and "fitInCard(bubble, card)" in say


def test_the_clamp_is_repeated_once_the_figures_fit_has_settled():
    say = re.search(r"function nameMarkSay\(.*?\n  \}", JS, re.S).group(0)
    assert re.search(r"setTimeout\(\(\) => bubble\.isConnected && fitInCard\(bubble, card\), \d+\)", say)


def test_the_viewer_rule_leaves_translate_free_for_the_clamp():
    rule = re.search(r"\.nm-viewer-stage \.nm-say \{([^}]*)\}", CSS).group(1)
    assert "translate: none" in rule
