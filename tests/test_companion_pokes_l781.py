"""Source text: the pokes are drawn by browser-only scripts, so the rule is read from them (the measured run is in the ledger line).
L-chat-781: a poke alternates the notebook's news with a mood line, and a mood line draws from its own pair plus the common lines."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_a_single_remark_does_not_answer_every_poke():
    js = (ROOT / "frontend/js/companion-remark.js").read_text(encoding="utf-8")
    assert "askNext % (askRemarks.length + 1)" in js and "if (turn === askRemarks.length) return mood();" in js


def test_every_mood_has_ten_or_more_lines_to_draw_from():
    js = (ROOT / "frontend/js/avatars-lines.js").read_text(encoding="utf-8")
    common = js.split("const NAME_MARK_COMMON = [")[1].split("];")[0]
    assert common.count('"') // 2 >= 8  # eight common lines beside each mood's own two
    assert "...NAME_MARK_COMMON" in js
