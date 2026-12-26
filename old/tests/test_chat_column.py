"""Source text: a stylesheet's layout cannot be asserted without a browser (measured by hand at 390, 1280, 1920, 2560). The owner 2026-12-13, "at more zoomed out should the chat panel stay the full width??": the chat thread and its
composer card share one centred column (a 56rem column: an answer line of about 92 characters; was 66rem, 109 characters, w-uipass-chat 2026-12-21) on a wide pane; a narrower pane is untouched."""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _rule(text: str, selector: str) -> str:
    return re.search(re.escape(selector) + r" \{([^}]*)\}", text).group(1)


def test_the_thread_and_the_composer_card_share_one_56rem_column() -> None:
    dock_css = (CSS / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    thread = re.findall(r"#chat-messages \{([^}]*)\}", dock_css)[0]
    assert "calc((100% - 56rem) / 2)" in thread and "padding-inline: max(0.4rem" in thread
    card = _rule(dock_css, "\n.chat-dock")
    assert "max-width: 56rem" in card and "margin-inline: auto" in card and "width: 100%" in card
    assert "!important" not in thread + card
