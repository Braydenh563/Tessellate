"""An act card is pressed once and hands focus on (L-chat-2222, L-chat-2225).

Measured by the audit: a second Confirm press posted `/chat/command/run` again
(409, a console error, no message), and after Confirm or Cancel
`document.activeElement` was BODY at 1440 and 390.
"""

from tests._app_js import frontend_text

SRC = frontend_text("ask-compose.js")
BODY = SRC[SRC.index("function renderActCard(") :]
BODY = BODY[: BODY.index("\n}\n")]


def test_a_pressed_card_locks_its_buttons_and_reads_409_as_already_done():
    assert "lock(row, true)" in BODY
    assert "error.status === 409" in BODY
    assert "That was already done." in BODY
    # a failure other than 409 unlocks the card again so the press can be retried
    assert "lock(row, false), toast(error.message, true)" in BODY


def test_confirm_and_undo_pass_their_row_so_both_buttons_lock():
    assert BODY.count("}, row)") == 2


def test_focus_goes_to_the_box_after_confirm_and_cancel_never_to_undo():
    """It went to the card's first button, which after Confirm is Undo: the next Space took the change back (blind test 1222)."""
    assert 'card.querySelector("button") ||' not in BODY
    assert "toolChip.settled(holder, card))) // a settled card never drops focus to BODY" in BODY
    assert 'toolChip.settled(holder, toolChip("ph:x Cancelled: nothing was changed."), card);' in BODY
    settled = frontend_text("answer-tools.js").split("function settledFocus(", 1)[1].split("\n  }\n", 1)[0]
    assert '"command-palette-input"' in settled and '"question"' in settled and '"chat-input"' in settled
    assert "pointer: coarse" in settled, "a finger's press opens no keyboard"
