"""Source text: the faults are heights, widths and overlaps in a real browser, which no unit test lays out.

The Chat design review of 2026-12-22: each pin names the fault measured before it."""

from __future__ import annotations

import re

from tests._app_js import FRONTEND_DIR, frontend_text

CSS = FRONTEND_DIR / "css"


def _css(name: str) -> str:
    return (CSS / name).read_text(encoding="utf-8")


def test_the_phone_chat_list_is_not_cut_to_a_strip():
    """Measured at 390x844: the open sheet gave the list 96px (one and a half chats) and hid the way to the rest."""
    assert "max-height: calc(3 * var(--control-h-lg))" not in _css("02-chat-graph.css")
    after = _css("02-chat-graph.css").split("conv-browse-all")[1:]
    assert not any("display: none" in part.split("}")[0] for part in after)
    assert not re.search(r"#conversation-list \{\s*max-height: 40vh", _css("05-sidebars-themes.css"))


def test_a_short_window_puts_the_composer_on_one_row():
    """Measured at 720x450 (200% zoom of 1440x900): the thread was 134px tall, and 195px after."""
    css = _css("04-chat-dock-appearance.css")
    block = css[css.index("@media (min-width: 600px) and (max-height: 520px) {\n  .chat-dock {") :]
    assert "grid-template-columns: minmax(0, 1fr) auto" in block[:200]
    assert "window.matchMedia(`${PHONE_TABS}, (max-height: 520px)`)" in frontend_text("phone-shell.js")


def test_the_welcome_fact_is_whole_or_not_drawn():
    """The 134px pane cut the reminder line through its words."""
    fit = frontend_text("settings-panes.js").split("function fitChatEmpty()")[1].split("\n}\n")[0]
    assert ":scope > .chat-empty-fact, #chat-suggest > .chip-interactive" in fit


def test_an_expired_offer_has_no_dead_buttons():
    js = frontend_text("ask-compose.js")
    ask = js.split("const ask = () => {", 1)[1]
    assert 'if (event.state === "expired") return void row.remove();' in ask
    #: 43f4d707a0 puts every card in the page in one place after `ask()`, so the card still shows, without the row.
    assert ask.index("else ask();") < ask.index("if (card.childElementCount) holder.appendChild(card);")


def test_send_is_the_one_filled_button():
    """Resume and Run it were filled beside Send: three primaries on one screen."""
    row = frontend_text("chat-turn.js").split("function continueRunControls(")[1][:500]
    assert 'button.className = "ghost small"' in row
    act = frontend_text("chat-nudge.js").split("const act = smallButton(")[1].split("const dismiss")[0]
    assert "}, false)" not in act


def test_a_saved_turn_with_only_thinking_says_it_stopped():
    js = frontend_text("chat-list.js")
    rule = js.split("replaySavedAssistantMessage.ended = ")[1].split("\n};")[0]
    assert "message.content ||" in rule and "message.stopped || message.thinking || message.steps?.length" in rule


def test_stopped_stays_in_the_phone_foot():
    assert "> :not(.msg-meta-time, .msg-meta-stopped)" in _css("answer-foot-lazy.css")
    assert 'metaItem("Stopped", { kind: "stopped" })' in frontend_text("answer-kit.js")


def test_an_answer_takes_the_whole_column():
    """At 1440 the answer ended at x 1153 and the question and composer at 1312 and 1322."""
    rule = _css("03-dashboard-widgets.css").split("#chat-messages > .msg.assistant {")[1].split("}")[0]
    assert "width: 100%" in rule and "max-width: 100%" in rule


def test_the_attach_row_is_the_note_name():
    js = frontend_text("chat-attach.js")
    assert "label: (entry) => noteNamePlain(entry.content, 70)" in js


def test_a_phone_on_its_side_keeps_the_list_in_its_column():
    """At 844x390 the page-flow mode stacked the list over the chat, which began at y 450; only narrow windows flow."""
    css = _css("09-editor.css")
    flow = css[css.index("@media (max-width: 819.98px) and (max-height: 420px) {") :]
    assert "#tab-chat > .layout {\n    display: block" in flow[:1500]
    assert css.count("#tab-chat > .layout {\n    display: block") == 1
