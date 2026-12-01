"""Source text: the rule is which attribute writes wake the rig observer, a code shape the suite cannot drive without a browser; the idle CPU numbers are the sweep. L-ui-modernisation-217: a mood write alone does not wake the arm frame loop.

An idle expression (every ~12 s) flips `data-atlas-mood`; waking `atlasRigFrame`
for it doubled the style recalcs (idle 100 to 275 ms/s against 63 to 101).
Only a seated feminine figure's sleepy arm rule reads the mood.
"""
from tests._app_js import app_js_text

JS = app_js_text()


def _observer():
    i = JS.index("rig.observer = new MutationObserver")
    return JS[i : i + 1800]


def test_mood_record_wakes_rig_only_for_seated_feminine():
    src = _observer()
    assert 'r.attributeName === "data-atlas-mood" ? armsFollowMood' in src
    assert 'dataset?.pose === "sit"' in src and 'atlasLook === "feminine"' in src


def test_mood_only_records_wake_the_tail_not_the_rig():
    src = _observer()
    assert "else if (records.some((r) => r.attributeName === \"data-atlas-mood\")) atlasTailWake(box);" in src


def test_sleepy_arm_rule_still_exists_for_the_seated_feminine():
    from pathlib import Path

    css = Path("frontend/css/07-whiteboard-misc.css").read_text()
    assert '[data-atlas-look="feminine"][data-atlas-mood="sleepy"]) .nmb-arm-r' in css


def test_easing_class_is_not_a_rig_wake():
    assert "atl-(?:blinking|easing)" in _observer()
