"""Source text: the behaviour was driven in a browser (the sweep's numbers are in the commit message), so this holds the
wiring that would silently stop it: the trigger, the power rule, the wake, the Settings choice and its Help line.

L-documents-264 (the screensaver after the idle lock) and L-documents-265 (the companion's home scene). Since L-general-3386
the start, the wait and the ending are screensaver-control.js's, driven live by tests/test_screensaver_1222.py; what those
tests measure is no longer read here.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAVER = (ROOT / "frontend/js/screensaver.js").read_text()
CONTROL = (ROOT / "frontend/js/screensaver-control.js").read_text()
ENTRIES = (ROOT / "frontend/js/lazy-entries.js").read_text()
APP = (ROOT / "frontend/js/app.js").read_text()
CSS = (ROOT / "frontend/css/screensaver-lazy.css").read_text()
CHARS = (ROOT / "frontend/css/characters-lazy.css").read_text()


def test_the_lock_screen_asks_for_the_screensaver_once_it_has_stood_a_while():
    assert "screensaverArm();" in APP
    arm = ENTRIES[ENTRIES.index("const screensaverArm") :]
    arm = arm[: arm.index("\n};")]
    assert 'classList.contains("hidden") || screensaverDo("arm", wait)' in arm and "20000" in arm
    assert '"/js/screensaver.js", "/js/screensaver-control.js"]' in ENTRIES and 'installStandIns({ screensaver: ["screensaverDo"] })' in ENTRIES


def test_power_rule_no_frame_loop_and_rest_for_still_and_reduced_motion():
    for text in (SAVER, CONTROL):
        assert "requestAnimationFrame" not in text and "setInterval" not in text and "secondTick" not in text
    assert 'quiet: preview || rec.scene === "still" || still()' in SAVER and "AvatarKit.nameMarkMotionStill" in SAVER
    # Hidden window: no step is scheduled and a walk under way pauses; what is timed draws behind a frame (a sleeping display has none).
    assert "document.hidden ||" in SAVER and "walk?.pause()" in SAVER and SAVER.count("afterFrames(") == 3
    #: No `!important` (test_style_scale's ratchet only falls): a figure's sheet loops are gated on `.nm-live`; its script ones are paused.
    assert 'figure.querySelectorAll(".nm-live")' in SAVER and "dataset.still" in SAVER and "!important" not in CSS


def test_companion_shows_in_the_home_only_while_locked():
    #: The flag is the script's (test_companion_physics_cost): a visiting companion is not covered by the lock.
    assert '#nm-buddy[data-cover="lock"] {' in CHARS
    assert 'const cover = lock && !nmb.visit ? "lock"' in (ROOT / "frontend/js/avatars-place.js").read_text()
    assert re.search(r"nameMarkBuddyVisit,", (ROOT / "frontend/js/companion-menu.js").read_text())


def test_the_settings_group_offers_every_choice_of_the_record():
    #: L-general-3386: one control per key, each `<option>` one the record takes; the choices are in one place only.
    html = (ROOT / "frontend/surfaces/settings.html").read_text()
    group = html[html.index('id="screensaver-group"') :].split("</details>")[0]
    control = (ROOT / "frontend/js/screensaver-control.js").read_text()
    for key in ("on", "scene", "wait", "where", "lock", "time", "dim", "hour", "who", "colours", "moves"):
        assert f'id="screensaver-{key}"' in group, key
    for key in ("scene", "where", "hour", "who", "colours", "moves"):
        offered = re.findall(r'value="([^"]+)"', group.split(f'id="screensaver-{key}"')[1].split("</select>")[0])
        taken = re.findall(r'"([^"]+)"', re.search(rf"\b{key}: \[([^\]]+)\]", control)[1])
        assert offered == taken, key
    assert "screensaver-kind" not in html and "Screensaver after the lock screen" not in html


def test_room_props_follow_the_hour_and_add_no_loops():
    #: L-documents-312: a window, a rug and a lamp on the page's tokens; the sky and lamp follow `data-time`, nothing animates.
    assert '["floor", "window", "rug", "lamp"]' in SAVER and "screensaver-${name}" in SAVER
    for name in ("window", "rug", "lamp"):
        assert f".screensaver-{name} {{" in CSS
    for time in ("dawn", "dusk", "night"):
        assert f'.screensaver-view[data-time="{time}"]' in CSS
    assert "animation" not in CSS and "--screensaver" not in CSS


def test_companion_uses_the_props_from_the_walk_loop():
    #: L-general-562 activity set: the existing step picks a prop, walks to its centre and does the app's own act; no new timer or loop.
    assert 'const USES = { rug: "lie", lamp: "read", window: "look" }' in SAVER
    assert "propX(use, layer, bounds)" in SAVER and "nameMarkBuddyAct(USES[use]" in SAVER
    assert SAVER.count("setTimeout(") == 1, "every timer goes through `run.later`, which a hidden window stops"
    for act in ("lie", "read", "look"):
        assert f'"{act}"' in (ROOT / "frontend/js/avatars-acts.js").read_text() or f"{act}:" in (ROOT / "frontend/js/avatars-acts.js").read_text()
