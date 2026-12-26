"""Source text: both footers are drawn by streaming code node cannot run. A model is named once on an answer (L-chat-3657)."""

from tests._js_run import function, run

NAME = "hf.co/bartowski/Qwen2.5-7B-Instruct-GGUF:Q4_K_M"


def test_the_badge_says_the_short_name_and_keeps_the_full_one_in_its_title():
    short = function("sheets-selects.js", "shortModelName")
    facts = function("reply-kit.js", "replyBylineFacts")
    said = run(short + "\n" + facts, "", f"return replyBylineFacts({{ model: {NAME!r} }});")
    assert said == ["Atlas, Qwen2.5-7B-Instruct-GGUF:Q4_K_M", f"Atlas answered with {NAME}"]


def test_the_footer_leaves_the_name_to_the_badge():
    from tests._app_js import app_js_text

    assert app_js_text().count("messageMetaLine.unnamed(") == 2
