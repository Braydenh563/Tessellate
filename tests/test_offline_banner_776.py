"""Source text: the sheet is CSS and JS the app serves, asserted by reading it (the measured 480px to 237px is in the ledger row). L-chat-776 / 777: the no-model banner keeps its action beside the close, and says one sentence."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_split_action_does_not_grow_with_the_words():
    css = (ROOT / "frontend/css/offline-split-lazy.css").read_text()
    rule = css[css.index(".ai-offline-note.notice > .ai-offline-split"):].split("}")[0]
    assert "flex: none;" in rule and "margin-inline-start: auto;" in rule


def test_ask_notice_is_not_rewritten_with_the_product_or_an_address():
    js = (ROOT / "frontend/js/ask-compose.js").read_text()
    assert "ai-offline-text" not in js
    assert "Ask shows the matching records below.`" not in js
