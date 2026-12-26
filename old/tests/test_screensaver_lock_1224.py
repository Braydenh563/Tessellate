"""Source text: the start needs a browser (tests/_screensaver_live.js, `lockFirst`, skipped on CI), so the order is run here
under node. The owner, 2026-12-24: with "lock when it starts" on, the shortcut "just skips the screensaver and locks"."""

from pathlib import Path
from tests._js_run import function, run

STANDS = """
const said = [];
const NOW = "screensaver-now";
let locking = false;
const sessionStorage = { setItem: (...pair) => said.push(pair) };
const lockNow = async () => said.push("lock", locking);
const screensaverDo = (act) => said.push([act, locking]);
const setTimeout = (then, ms) => { said.push(ms); then(); };
"""


def test_the_scene_is_kept_for_the_page_the_lock_opens_before_it_locks():
    got = run(function("screensaver-control.js", "lockFirst"), STANDS, 'await lockFirst("clock"); return said;')
    assert got[0] == ["screensaver-now", "clock"], "written before the lock reloads the page"
    assert got[1:3] == ["lock", True], "the wait cannot arm, and forget it, while the lock is under way"
    assert got[3] == 3000 and got[4] == ["arm", False], "a lock that failed leaves the wait running again"


def test_the_wait_does_not_arm_while_it_locks():
    text = Path("frontend/js/screensaver-control.js").read_text(encoding="utf-8")
    assert "if (locking) return false;" in text
    assert "if (rec.lock && canLock() && !lockMode()) return lockFirst(scene);" in text
