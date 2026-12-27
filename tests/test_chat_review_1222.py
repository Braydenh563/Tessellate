"""Source text: the faults are heights, widths and overlaps in a real browser, which no unit test lays out.

The Chat design review of 2026-12-22: each pin names the fault measured before it."""

from __future__ import annotations

import re
import shutil

import pytest

from tests._app_js import FRONTEND_DIR, frontend_text
from tests._js_run import function, run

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
    assert "dockAt(`${PHONE_TABS}, (max-height: 520px)`, dockChatTools)" in frontend_text("phone-shell.js")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_welcome_fact_is_whole_or_not_drawn():
    """The 134px pane cut the reminder line through its words."""
    stands = """
    const out = {};
    const at = (offsetTop, offsetHeight = 40) => {
      const set = new Set();
      return { offsetTop, offsetHeight, offsetParent: null,
        classList: { add: (c) => set.add(c), remove: (c) => set.delete(c), contains: (c) => set.has(c) } };
    };
    let fact, chips, room;
    const empty = { ...at(0, 100), dataset: {}, querySelectorAll: () => chips,
      querySelector: (s) => (s === ":scope > .chat-empty-fact" ? fact : null) };
    const pane = { get clientHeight() { return room; }, offsetTop: 0, offsetParent: null,
      querySelector: () => empty, closest: () => null };
    const document = { getElementById: () => pane }, performance = { now: () => 0 };
    """
    seen = run(function("settings-panes.js", "fitChatEmpty"), stands, """
    for (const [label, height, factTop, chipTops] of [
      ["room for all", 300, 20, [70, 120]], ["fact through its words", 134, 110, []],
      ["no room beside the first starter", 100, 20, [70, 120]], ["fits", 134, 20, [70]],
    ]) {
      room = height; fact = at(factTop); chips = chipTops.map((top) => at(top));
      fitChatEmpty();
      out[label] = [fact, ...chips].map((el) => !el.classList.contains("hidden"));
    }
    return out;
    """)
    assert seen == {
        "room for all": [True, True, True],
        "fact through its words": [False],
        #: A starter past the pane is under the composer and cannot be tapped, so it goes and the fact above it stays.
        "no room beside the first starter": [True, False, False],
        "fits": [True, True],
    }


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


def test_the_attach_row_is_the_note_name():
    js = frontend_text("chat-attach.js")
    assert "label: (entry) => noteNamePlain(entry.content, 70)" in js


def test_a_phone_on_its_side_keeps_the_list_in_its_column():
    """At 844x390 the page-flow mode stacked the list over the chat, which began at y 450; only narrow windows flow."""
    css = _css("09-editor.css")
    flow = css[css.index("@media (max-width: 819.98px) and (max-height: 420px) {") :]
    assert "#tab-chat > .layout {\n    display: block" in flow[:1500]
    assert css.count("#tab-chat > .layout {\n    display: block") == 1
