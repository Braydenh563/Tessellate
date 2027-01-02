"""Source text: which part of Atlas's face each mood draws; the suite has no browser, and the renders are
scratchpad/ui-sweeps/figuresheet.js's.

L-general-8500, a hard look at every mood at 24 to 300px: love read as bloodshot eyes, a smile as a tired
pouch, and four small signs were scratches.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
BODY = (JS / "atlas-body.js").read_text(encoding="utf-8")
PARTS = (JS / "atlas-parts.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")
LAZY = (ROOT / "frontend" / "css" / "atlas-lazy.css").read_text(encoding="utf-8")


def _mood(name: str) -> str:
    return re.search(r'^\.nm-atlas\[data-atlas-mood="%s"\] \{([^}]*)\}' % name, CSS, re.M).group(1)


def test_loves_heart_is_the_whole_eye_at_every_size():
    love = _mood("love")
    assert "--atl-open: 0" in love and "--atl-hearteye: 1" in love
    eye = PARTS[PARTS.index("function atlasEye("):]
    heart = eye.index('atlasGroup(eye, "atl-heart-eye"')
    assert "if (!tiny" not in eye[heart - 200:heart]
    assert ".atl-tiny .atl-iris" not in CSS


def test_a_squint_is_an_arch_with_its_line_and_the_line_hears_the_mood():
    assert re.search(r'"atl-liner atl-liner-lift"', PARTS)
    for reader in (".atl-liner-low", ".atl-liner-lift"):
        assert f":where(.nm-atlas {reader})" in LAZY, reader


def test_no_waking_mood_wears_half_shut_lids():
    """The owner: Atlas is not to look half asleep. Sleepy, cosy and shy may lower a lid."""
    for mood in ("thinking", "miffed", "smirk", "focused", "worried", "curious"):
        lid = re.search(r"--atl-lid: ([\d.]+)", _mood(mood))
        assert not lid or float(lid.group(1)) <= 0.08, mood


def test_a_small_sign_is_a_filled_shape_or_a_bold_one():
    """At 24px a cue is about six pixels across: one thin open line there is a scratch."""
    cues = BODY[BODY.index("const ATLAS_CUES"):BODY.index("function atlasCue(")]
    for mood in ("miffed", "smirk", "focused", "playful"):
        row = re.search(rf"^  {mood}: (.*?)(?=^  \w+: |^  //|^\}})", cues, re.S | re.M).group(1)
        assert re.search(r"atl-(heart|cue-dot|cue-flame|cue-ink-fill)", row), mood
