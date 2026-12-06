"""The companion reads boxes after the frame's own layout, never in a timer after it (L-ui-modernisation-367).

Measured with a one-off sweep (forced367.js, not kept: the scratchpad is at its file cap; 4x CPU,
CDP trace, median of 5; forced layout is a Layout event with a JS stack, the companion's when a frame
of it is a nameMarkBuddy*, atlas* or avatars* function): Library press 3.9 ms, chip click 2.1,
companion pointermove 9.6 before; 0 on all four acts after. The timer after the frame (`nmb.afterClean`'s hop, the rub judge's frame callback, the rig's
first look) found whatever the app wrote since and laid it out; a size observer's callback runs inside
the frame's update after its layout.
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import all_js_text

JS = all_js_text()
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _between(start: str, end: str) -> str:
    i = JS.index(start)
    return JS[i : JS.index(end, i)]


def test_after_clean_reads_in_the_layout_hook_not_a_timer() -> None:
    clean = _between("  afterClean(fn, tries = 6", "\n    },\n")
    assert "(nmb.afterLayout || setTimeout)(function nameMarkBuddyAfterCleanTask()" in clean
    assert "setTimeout(function nameMarkBuddyAfterCleanTask" not in clean


def test_rub_judge_and_the_rig_look_read_after_layout() -> None:
    assert "rubJudge = nmb.afterLayout(judgeRub)" in JS
    assert "afterFrames(judgeRub" not in JS
    paint = _between("atlasRigWake.afterPaint = (callback, frames) => {", "\n  };\n")
    assert 'typeof nmb === "object" && nmb.afterLayout' in paint


def test_controls_in_a_skipped_card_are_not_measured() -> None:
    controls = _between("function nameMarkBuddyControlsIn(root, boxes) {", "\n  }\n")
    skip = controls.index("checkVisibility({ contentVisibilityAuto: true })")
    assert skip < controls.index("nameMarkBuddyShown(el)"), "a skipped card is passed over before its box is read"


@needs_node
def test_after_layout_runs_one_read_a_frame_in_the_observers_second_pass() -> None:
    observer = _between("  function nameMarkBuddyObserver() {", "\n  nmb.afterLayout = ")
    hook = _between("  nmb.afterLayout = (fn) => {", "\n  };\n") + "\n  };\n"
    script = r"""
const root = { name: "root" }, body = { name: "body" };
globalThis.document = { documentElement: root, body };
let observed = new Set(), callback = null;
globalThis.ResizeObserver = class { constructor(cb) { callback = cb; } observe(el) { observed.add(el); } unobserve(el) { observed.delete(el); } disconnect() { observed.clear(); } };
const nmbFollow = { observer: null, laid: [], sizes: new Map() };
const nmb = { glue: null };
let checks = 0;
const queueNameMarkBuddyCheck = () => { checks += 1; };
const nameMarkBuddyKeepUp = () => {};
__OBSERVER__
__HOOK__
// One frame: pass 1 reports what is observed; a later pass reports only deeper targets (the body).
const frame = () => {
  const passes = [];
  let pass = [...observed].filter((el) => el === root);
  if (pass.length) { passes.push("root"); callback(pass.map((target) => ({ target }))); }
  pass = [...observed].filter((el) => el === body);
  if (pass.length) { passes.push("body"); callback(pass.map((target) => ({ target }))); }
  return passes;
};
const ran = [];
nmb.afterLayout(() => ran.push("a"));
nmb.afterLayout(() => ran.push("b"));
const out = { f1: frame(), r1: ran.slice(), f2: frame(), r2: ran.slice(), f3: frame(), checks };
process.stdout.write(JSON.stringify(out));
""".replace("__OBSERVER__", observer).replace("__HOOK__", hook)
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-1500:]
    out = json.loads(run.stdout)
    assert out["f1"] == ["root", "body"], "the read waits for the second pass, laid out after the first's callbacks"
    assert out["r1"] == ["a"], "one read a frame"
    assert out["r2"] == ["a", "b"], "the next read in the next frame"
    assert out["f3"] == [], "nothing observed once the queue is empty"
    assert out["checks"] == 0, "the hook's own reports are not a perch that moved"
    assert re.search(r"if \(any && moved\)", observer)
