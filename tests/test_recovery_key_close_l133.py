"""Source text: the one-time recovery key does not close on Escape or a stray Enter (L-general-133).

The key is shown once and wiped on close; replacing a key voids the old one. So a key not yet copied or
downloaded asks before it goes, focus starts on Copy (not on the closing button), and focus goes back to the
control that opened the dialog.
"""
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
recovery = (JS / "account-recovery.js").read_text()


def test_escape_and_the_x_are_held_until_the_key_was_copied_or_downloaded():
    wired = recovery.split("function wireRecoveryDialog() {", 1)[1].split("\n  }\n", 1)[0]
    assert 'dialog.addEventListener("cancel"' in wired and "event.preventDefault()" in wired
    assert "RECOVERY.keyTaken = true" in wired  # set by Copy and by Download
    assert wired.count("RECOVERY.keyTaken = true") >= 2
    assert "[data-close-dialog]" in wired and "stopPropagation" in wired
    assert "Copy or download the key first" in wired


def test_the_done_button_still_closes_and_focus_starts_on_copy_not_done():
    assert '$("recovery-key-done").addEventListener("click", () => dialog.close())' in recovery
    assert '$("recovery-key-done").focus()' not in recovery
    assert recovery.count('$("recovery-key-copy").focus()') == 3  # the hold, showRecoveryKey and the offer's made path


def test_focus_returns_to_the_opener_and_the_flag_resets_per_key():
    assert "RECOVERY.opener = document.activeElement" in recovery
    # Focus goes back through the shared `focusBackTo` (L-ui-modernisation-338), which falls back when the opener is gone.
    assert "focusBackTo(back" in recovery
    assert "RECOVERY.keyTaken = false" in recovery
