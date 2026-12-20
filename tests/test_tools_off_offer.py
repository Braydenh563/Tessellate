"""L-chat-839: a model whose tool requests failed twice is offered tool-free chat."""

from __future__ import annotations

from tessellate.ai import agent
from tessellate.ai.provider import ToolsUnsupportedError


class _Card:
    def end_round(self, *args):
        return iter(())


def _event(declared: bool) -> dict:
    exc = ToolsUnsupportedError("x", declared=declared)
    return next(e for e in agent._unsupported_events(_Card(), "m", exc) if e["type"] == "unsupported")


def test_two_failures_offer_tools_off():
    assert _event(False)["offer"] == "tools_off"


def test_a_model_that_declares_no_tools_gets_no_offer():
    assert _event(True)["offer"] is None


def test_the_notice_wires_the_offer_to_chat_mode():
    from tests._app_js import all_js_text

    js = all_js_text()
    assert 'event.offer === "tools_off"' in js and 'await setChatMode("chat")' in js
