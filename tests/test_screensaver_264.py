"""Source text: the behaviour was driven in a browser (the sweep's numbers are in the commit message), so this holds the
wiring that would silently stop it: the trigger, the power rule, the wake, the Settings choice and its Help line.

L-documents-264 (the screensaver after the idle lock) and L-documents-265 (the companion's home scene). Since L-general-3386
the start, the wait and the ending are screensaver-control.js's, driven live by tests/test_screensaver_1222.py; what those
tests measure is no longer read here. The room's props and the companion's use of them are redrawn since L-general-4650
(screensaver-home.js) and driven there too.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAVER = (ROOT / "frontend/js/screensaver.js").read_text()
LIST = (ROOT / "frontend/js/screensaver-list.js").read_text()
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
    assert 'LAZY_MODULES.screensaver = ["/js/status-late.js", "/css/screensaver-lazy.css", "/js/screensaver-list.js", "/js/screensaver-control.js"];' in ENTRIES
    assert 'installStandIns({ screensaver: ["screensaverDo"] })' in ENTRIES


def test_every_file_a_scene_names_is_there_and_every_file_there_is_named():
    """A scene's drawing is fetched when it is first seen (L-general-4650), so a wrong name is a black screen that night."""
    listed = json.loads(LIST[LIST.index("= [") + 2 : LIST.rindex("]") + 1])
    drawn = {name for scene in listed for name in scene["files"]}
    shared = set(re.findall(r'"([a-z0-9-]+)"', re.search(r"LAZY_MODULES\.screensaverDraw = \[([^\]]+)\]", ENTRIES)[1]))
    there = {path.stem.removeprefix("screensaver-") for path in (ROOT / "frontend/js").glob("screensaver-*.js")}
    #: `worker` is the thread a place behind the app is drawn in (bg-art-scenes.js names it).
    assert drawn | shared | {"list", "control", "settings", "worker"} == there


def test_power_rule_one_frame_loop_that_hidden_quiet_and_reduced_motion_never_enter():
    """The scenes move all evening (the owner, L-general-4650), so the old "no frame loop at all" is now where the loop may
    run: one place, never when still, hidden or ended; the savers and the control have none. Driven in test_screensaver_1222."""
    scripts = {path.name: path.read_text() for path in (ROOT / "frontend/js").glob("screensaver*.js")}
    assert [name for name, text in scripts.items() if "requestAnimationFrame" in text] == ["screensaver.js"]
    assert not [name for name, text in scripts.items() if "setInterval" in text or "secondTick" in text]
    assert "if (!run.on || run.quiet || document.hidden) return;" in SAVER and "AvatarKit.nameMarkMotionStill" in SAVER
    #: No `!important` (test_style_scale's ratchet only falls); nothing in the sheet moves a scene. Its animations are
    #: the window coming up once, the loading line coming up once, and a waiting picture in Settings; all stop with motion reduced.
    assert "!important" not in CSS
    assert sorted(re.findall(r"animation: ([\w-]+)", CSS)) == ["none", "none", "screensaver-in", "screensaver-in", "shimmer"]
    assert CSS.count('[data-motion="reduced"]') >= 2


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
    for key in ("on", "scene", "wait", "where", "lock", "time", "logo", "dim", "hour", "who", "colours", "moves", "saver", "saverScene", "shuffle", "mix"):
        assert f'id="screensaver-{key}"' in group, key
    #: The scenes are the one list's, drawn by script; what is typed here is held to the record.
    for key in ("where", "hour", "who", "colours", "moves"):
        offered = re.findall(r'value="([^"]+)"', group.split(f'id="screensaver-{key}"')[1].split("</select>")[0])
        taken = re.findall(r'"([^"]+)"', re.search(rf"\b{key}: \[([^\]]+)\]", control)[1])
        assert offered == taken, key
    assert 'id="screensaver-kind"' not in html and "Screensaver after the lock screen" not in html
