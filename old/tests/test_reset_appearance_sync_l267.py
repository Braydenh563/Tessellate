"""Source text: the sync is browser timing (a 15 s save hold, a focus pull, an unlock seed) that a fake transport cannot order, so the order is asserted on the code.

L-documents-267: after Reset appearance the removed keys read as "this browser has none", and the seed takes the
notebook's older copy back (the owner's theme returned after an unlock). The reset now sends its copy at once and a
pull never runs over a change that is still waiting to be sent.
"""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_reset_appearance_sends_the_notebook_copy_at_once():
    text = (JS / "settings-appearance.js").read_text(encoding="utf-8")
    body = text[text.index("function resetAppearance()") :].split("\n  }\n")[0]
    #: In the frame after the press, which it once held 526 ms at 4x: still ahead of the 15 s hold.
    assert body.index("prefs.remove(key)") < body.index("afterFrames(resetAppearance.after)")
    after = text[text.index("resetAppearance.after = ") :].split("\n  };\n")[0]
    assert after.index("clearTimeout(uiStateSaveTimer)") < after.index("flushUiState()")


def test_a_pull_waits_while_a_change_is_unsent():
    text = (JS / "ai-tools.js").read_text(encoding="utf-8")
    body = text[text.index("async function pullLookFromNotebook()") :].split("\n}\n")[0]
    assert "|| uiStateSaveTimer) return;" in body
