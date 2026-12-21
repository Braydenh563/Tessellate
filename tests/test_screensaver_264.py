"""Source text: the behaviour was driven in a browser (the sweep's numbers are in the commit message), so this holds the
wiring that would silently stop it: the trigger, the power rule, the wake, the Settings choice and its Help line.

L-documents-264 (the screensaver after the idle lock) and L-documents-265 (the companion's home scene).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAVER = (ROOT / "frontend/js/screensaver.js").read_text()
ENTRIES = (ROOT / "frontend/js/lazy-entries.js").read_text()
APP = (ROOT / "frontend/js/app.js").read_text()
CSS = (ROOT / "frontend/css/screensaver-lazy.css").read_text()
CHARS = (ROOT / "frontend/css/characters-lazy.css").read_text()


def test_trigger_is_armed_only_by_an_unlock_lock_and_not_when_off():
    assert "screensaverArm();" in APP
    arm = ENTRIES[ENTRIES.index("const screensaverArm") :]
    arm = arm[: arm.index("\n})();")]
    assert 'lock.classList.contains("hidden")' in arm and 'dataset.mode !== "unlock"' in arm
    assert 'prefs.get("screensaver", "home") === "off"' in arm
    assert "3 * 60 * 1000" in arm
    assert 'LAZY_MODULES.screensaver = ["/css/screensaver-lazy.css", "/js/screensaver.js"]' in ENTRIES


def test_power_rule_no_frame_loop_and_rest_for_still_and_reduced_motion():
    assert "requestAnimationFrame" not in SAVER and "setInterval" not in SAVER
    assert 'kind === "still" || still()' in SAVER and "AvatarKit.nameMarkMotionStill" in SAVER
    # Hidden window: no step is scheduled and a walk under way pauses.
    assert "document.hidden" in SAVER and "walk?.pause()" in SAVER
    #: No `!important` (test_style_scale's ratchet only falls): every loop of a figure is gated on `.nm-live`, so the still kind takes that class off.
    assert 'if (rest) figure.querySelectorAll(".nm-live")' in SAVER and "!important" not in CSS


def test_wake_puts_the_lock_back_with_its_field_focused():
    for ev in ("keydown", "pointerdown", "pointermove", "wheel", "touchstart"):
        assert f'"{ev}"' in SAVER
    assert 'getElementById("lock-password")?.focus' in SAVER
    assert 'setAttribute("inert", "")' in SAVER and 'removeAttribute("inert")' in SAVER
    assert "if (home) home();" in SAVER, "the companion goes back to its perch"


def test_companion_shows_in_the_home_only_while_locked():
    #: The flag is the script's (test_companion_physics_cost): a visiting companion is not covered by the lock.
    assert '#nm-buddy[data-cover="lock"] {' in CHARS
    assert 'const cover = lock && !nmb.visit ? "lock"' in (ROOT / "frontend/js/avatars-place.js").read_text()
    assert re.search(r"nameMarkBuddyVisit,", (ROOT / "frontend/js/companion-menu.js").read_text())


def test_settings_choice_and_help_line():
    html = (ROOT / "frontend/surfaces/settings.html").read_text()
    assert 'id="screensaver-kind"' in html and 'value="still"' in html and 'value="off"' in html
    rows = (ROOT / "frontend/js/settings-rows.js").read_text()
    assert 'prefs.get("screensaver", "home")' in rows and 'prefs.remove("screensaver")' in rows
    assert "Screensaver after the lock screen: companion home, companion at rest or off" in (ROOT / "src/tessellate/ai/help_topics_more_front.py").read_text()


def test_room_props_follow_the_hour_and_add_no_loops():
    #: L-documents-312: a window, a rug and a lamp on the page's tokens; the sky and lamp follow `data-time`, nothing animates.
    assert '["window", "rug", "lamp"]' in SAVER and "screensaver-${name}" in SAVER
    for name in ("window", "rug", "lamp"):
        assert f".screensaver-{name} {{" in CSS
    for time in ("dawn", "dusk", "night"):
        assert f'.screensaver[data-time="{time}"]' in CSS
    assert "animation" not in CSS and "--screensaver" not in CSS


def test_companion_uses_the_props_from_the_walk_loop():
    #: L-general-562 activity set: the existing step picks a prop, walks to its centre and does the app's own act; no new timer or loop.
    assert 'const USES = { rug: "lie", lamp: "read", window: "look" }' in SAVER
    assert "propX(use, bounds)" in SAVER and "nameMarkBuddyAct(USES[use]" in SAVER
    assert SAVER.count("setTimeout(") == 4 and "requestAnimationFrame" not in SAVER
    for act in ("lie", "read", "look"):
        assert f'"{act}"' in (ROOT / "frontend/js/avatars-acts.js").read_text() or f"{act}:" in (ROOT / "frontend/js/avatars-acts.js").read_text()
