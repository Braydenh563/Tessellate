"""Answer layouts, lane L (L-chat-638 to 641): the statistics tiles are kept with the saved turn."""

from __future__ import annotations

from tessellate.api.conversation_drawn import panels_field
from tests._app_js import frontend_text


def test_a_saved_turn_keeps_the_statistics_marker_and_nothing_else():
    kept = panels_field([{"type": "panel", "panel": "statistics", "onclick": "x"}, {"panel": "calculator", "input": "2+2"}])
    assert kept == {"panels": [{"type": "panel", "panel": "statistics"}]}


def test_the_stream_keeps_the_statistics_panel_with_the_turn():
    assert 'event.panel === "statistics"' in frontend_text("chat-turn-stream.js").split("onPanel:")[1].split("\n")[0]
