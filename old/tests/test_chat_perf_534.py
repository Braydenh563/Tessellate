"""Source text: the cost is a style and layout flush in a browser trace and a phone height, which no unit test can run.

L-chat-534 and 542: typing and streaming in Chat at 4x CPU, and the phone answer row, pinned by shape.

Measured at 4x CPU on a 28-message transcript with a fake model (long-task observer, 13 streamed turns' worth of
history): the streamed turn's long tasks came from three style and layout flushes, each gone now.
"""

from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def _body(source: str, head: str) -> str:
    start = source.index(head)
    depth = 0
    for i in range(source.index("{", start), len(source)):
        depth += source[i] == "{"
        depth -= source[i] == "}"
        if depth == 0:
            return source[start : i + 1]
    raise AssertionError(head)


def _code(text: str) -> str:
    return "\n".join(line.split(" // ")[0] for line in text.splitlines() if not line.strip().startswith("//"))


def test_the_chat_pane_scroll_sets_no_root_flag() -> None:
    #: `data-scrolling` on <html> restyles every `li` and woke the companion's picture redraw at each pin of a turn.
    shell = frontend_text("shell-reminders.js")
    start = shell.index('"scroll",', shell.index("let pageScrollingTimer"))
    body = shell[start : start + 1800]
    assert body.index('event.target.id === "chat-messages"') < body.index("setAttribute")


def test_the_companions_picture_ignores_the_scroll_flag() -> None:
    quiet = frontend_text("atlas-flat.js").split("atlasTailCalm.flat.quiet = ")[1].split("\n")[0]
    assert '"data-scrolling"' in quiet


def test_the_jump_pill_reads_before_it_writes() -> None:
    body = _code(_body(frontend_text("chat-agent.js"), "function syncChatJumpLatest("))
    #: the probe by class runs once per window width, behind the kept value, never per call.
    assert "if (kept[width] === undefined) {" in body
    assert body.count('classList.add("has-jump-gap")') == 1  # the probe; the strip itself is toggled by `needed`
    assert body.index("getComputedStyle") > body.index("kept[width] === undefined")


def test_a_status_change_restarts_its_fade_without_a_read() -> None:
    kit = frontend_text("answer-kit.js")
    assert "label.offsetWidth" not in kit and "musing.offsetWidth" not in kit
    assert "progressFadeIn(label" in kit and "progressFadeIn(musing" in kit
    assert "getAnimations" not in _code(_body(kit, "function progressFadeIn("))


def test_a_keystroke_that_offers_no_ghost_writes_nothing() -> None:
    body = _body(frontend_text("chat-ghost.js"), "function chatGhostHide(")
    assert 'contains("hidden")' in body


def test_a_phone_answer_row_is_one_action_and_the_menu() -> None:
    #: L-chat-542: at 390 the head was 118px and the foot 77px; now one line each (44 and 52).
    kit = frontend_text("answer-kit.js")
    assert 'matchMedia("(max-width: 599.98px)")' in _body(kit, "function chatMessageActions(")
    assert "narrow ? 1 : MSG_ACTIONS_VISIBLE" in _body(kit, "function chatMessageActions(")
    css = (ROOT / "frontend" / "css" / "answer-foot-lazy.css").read_text(encoding="utf-8")
    phone = css[css.index("@media (max-width: 599.98px)") :]
    # "Stopped" stays beside the time since the 2026-12-22 review: hidden, a cut answer read as a whole one.
    assert "flex-wrap: nowrap" in phone and "> :not(.msg-meta-time, .msg-meta-stopped)" in phone


def test_a_phone_question_and_next_strip_fit_the_pane() -> None:
    #: L-chat-563 (390x844, getBoundingClientRect): question plus one-line answer plus Next 475px to 340px in a 381px pane;
    #: the strip 145px (four wrapped rows) to 52px (one scroll row), the gap between messages 38px to one group gap.
    css = (ROOT / "frontend" / "css" / "answer-foot-lazy.css").read_text(encoding="utf-8")
    phone = css[css.index("A phone's question and a one-line answer fit") :]
    strip = phone[phone.index(".chat-followups {") : phone.index("}", phone.index(".chat-followups {"))]
    assert "flex-wrap: nowrap" in strip and "overflow-x: auto" in strip
    coarse = phone[phone.index("(pointer: coarse)") :]
    assert "#chat-messages {" in coarse and "gap: var(--space-4)" in coarse
    assert "!important" not in phone
