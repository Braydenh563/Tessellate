"""Source text: the sentence is built by one function, asserted by reading Ask's file. L-chat-777: the no-model banner says one sentence."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_ask_notice_is_not_rewritten_with_the_product_or_an_address():
    js = (ROOT / "frontend/js/ask-compose.js").read_text()
    assert "ai-offline-text" not in js
    assert "Ask shows the matching records below.`" not in js
