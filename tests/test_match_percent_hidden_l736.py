"""L736 (owner, 2026-11-12): match numbers stay out of the found notes while the answer is written; the title keeps them."""

from tests._app_js import frontend_text
from tests._js_run import function, run


def test_percent_held_while_streaming_and_revealed_at_the_end():
    kit = frontend_text("answer-kit.js")
    assert "matchReasonBadge.hold = (root) => {" in kit and "if (!chatController && !askController) return;" in kit
    assert "matchReasonBadge.reveal = () => {" in kit
    assert "matchReasonBadge.reveal();" in frontend_text("chat-turn.js")
    assert "matchReasonBadge.reveal();" in frontend_text("ask-compose.js")
    for name in ("chat-turn.js", "ask-compose.js"):
        assert "matchReasonBadge.hold(" in frontend_text(name)


def test_the_number_stays_in_the_hover_text():
    """A chip whose visible number is held back (`scored` false) still says it on hover and to a screen reader."""
    source = function("answer-kit.js", "MATCH_REASON_LABEL") + "\n" + function("answer-ground.js", "matchReasonBadge")
    stands = """
    const Kit = {};
    const document = { createElement: () => ({ setAttribute(k, v) { this[k] = v; } }) };
    const setLabel = (el, text) => { el.label = text; };
    """
    seen = run(source, stands, """
    Kit.MATCH_REASON_LABEL = MATCH_REASON_LABEL;
    return ["semantic", "hybrid"].map((type) => matchReasonBadge({ type, score: 0.42, terms: ["shed"] }, false));
    """)
    for badge in seen:
        assert "42%" not in badge["label"] and "Similar" in badge["label"], badge
        assert "42%" in badge["aria-description"], badge
    assert "42%" in seen[0]["title"], "the meaning chip's hover"
