"""Source text: the panel is built in script and only a running app shows it. L-chat-778: with no model connected the pill title and the panel do not describe a running model."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_panel_has_an_off_state():
    js = (ROOT / "frontend/js/gesture-kit.js").read_text()
    body = js[js.index("function showChatModelPanelOff"):]
    assert "aiIsOff()" in body and "if (noModel) return showChatModelPanelOff" in body
    assert "No model is connected" in body and "Connect a model" in body


def test_feature_select_title_says_off():
    js = (ROOT / "frontend/js/ai-tools.js").read_text()
    assert "No model is connected. ${row.label} would use" in js
