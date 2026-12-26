"""UI_MODERNISATION 13.2 Chat row (L-ui-modernisation-299): the Ask and Agent
segment explained nothing at rest. The empty chat's one muted line now says
what the mode in use does, one line per mode, and changes with the segment."""
from tests._app_js import frontend_text


def test_one_explanation_line_per_mode():
    chat = frontend_text("chat.js")
    assert "const CHAT_MODE_LINES = {" in chat
    body = chat[chat.index("const CHAT_MODE_LINES = {"):][:900]
    for mode in ("chat:", "agent:", "appTools:"):
        assert mode in body, mode
    assert "function chatModeLine(" in chat and "function syncChatModeLine(" in chat
    empty = chat[chat.index("function renderChatEmptyState("):][:4000]
    assert "blurb.dataset.modeLine" in empty and "chatModeLine(" in empty


def test_the_segment_rewrites_the_line_when_the_mode_changes():
    seg = frontend_text("status-bar.js")
    body = seg[seg.index("function renderChatModeSeg("):][:3500]
    assert "syncChatModeLine(" in body


def test_each_line_fits_one_line():
    """The blurb is capped at 52ch and has to stay one line (chatemptyhelp.js)."""
    import re

    chat = frontend_text("chat.js")
    body = chat[chat.index("const CHAT_MODE_LINES = {"):].split("};", 1)[0]
    lines = re.findall(r'"([^"]+)"', body)
    assert len(lines) >= 5
    assert all(len(text) <= 64 for text in lines), [t for t in lines if len(t) > 64]
