"""Source text: wiring and focus order need a browser, the sweep measured them.

L-ui-modernisation-351: one copy path that restores focus and announces, a region toggle that says if it is open,
and a Guide New chat that can be undone."""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _text(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_every_copy_ends_in_the_one_helper_that_restores_focus_and_says_copied() -> None:
    """Every copy ends in the one helper that restores focus and says copied: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    chat = _text("chat.js")
    done = chat[chat.index("function copyDone(") : chat.index("async function copyToClipboard")]
    assert "from.focus(" in done and 'announce("Copied")' in done
    body = chat[chat.index("async function copyToClipboard") :]
    body = body[: body.index("\n}\n")]
    assert body.count("return copyDone(button, from);") == 2 and "flashCopied(" not in body


def test_the_sidebar_fold_button_reports_open_or_folded() -> None:
    """The sidebar fold button reports open or folded: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    text = _text("sidebar-resize.js")
    assert 'collapseBtn.setAttribute("aria-expanded", String(!folded));' in text
    assert 'collapseBtn.setAttribute("aria-controls", aside.id);' in text


def test_the_guide_new_chat_offers_undo_and_puts_the_turns_back() -> None:
    """The guide new chat offers undo and puts the turns back: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    text = _text("help-chat.js")
    body = text[text.index("function helpChatNewChat()") : text.index("function renderHelpChatMenu")]
    assert '["Undo"' in body and "helpChatHistory = keptHistory;" in body


def test_a_closing_field_returns_focus_to_its_row_and_holds_single_keys_for_300_ms() -> None:
    """L-ui-modernisation-349."""
    folders = _text("chat-folders.js")
    rename = folders[folders.index("function renameInline(") : folders.index("async function renameFolder(")]
    assert rename.count("focusFolderRow(") == 3 and "typingBurst.closedAt = performance.now();" in rename
    wiring = _text("settings-wiring.js")
    assert "now - typingBurst.closedAt < 300" in wiring and '"focusout"' in wiring
