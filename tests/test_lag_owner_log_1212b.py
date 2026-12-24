"""Source text: slow inputs in the owner's lag log of 2026-12-12b (L-general-440, Windows).

A forced layout is a read placed after a write, which no test without a browser can time; the
shape that fixed each is pinned here. The timing comes from a probe with Event Timing, the
long-animation-frame API and a trace, at 4x CPU with 300 notes; its numbers are on each test.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from tests.test_lag_attribution_1031 import _node as _lag_node

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _fn(source: str, name: str) -> str:
    start = source.index(f"function {name}(")
    depth = 0
    for i in range(source.index(") {", start) + 2, len(source)):
        depth += source[i] == "{"
        depth -= source[i] == "}"
        if depth == 0:
            return source[start : i + 1]
    raise AssertionError(name)


def test_a_notes_subtab_switch_styles_the_arriving_panel_once() -> None:
    # keydown on the active #notes-subtabs button: `void arriving.offsetWidth` restarted the fade
    # with a forced style and layout of the panel (39 + 20 ms at 4x), adding the class after it
    # styled the same ~300 elements again (22 ms), `getAnimations()` forced a third pass, and
    # `focus()` inside the button loop forced one more per button. The fade now starts because the
    # panel goes from `display: none` to shown with the class on (it is taken off when hidden).
    show = _fn((JS / "navigation-tabs.js").read_text(encoding="utf-8"), "showNotesSection")
    assert "offsetWidth" not in show and "getAnimations" not in show
    loop = show.index('for (const button of document.querySelectorAll("#notes-subtabs button"))')
    loop_end = show.index("}", show.index("button.tabIndex", loop))
    assert ".focus(" not in show[loop:loop_end]
    assert show.index(".focus(", loop_end) > loop_end
    fade = (JS / "navigation-tabs.js").read_text(encoding="utf-8").split("pageArrives.fade = ", 1)[1].split("\n};", 1)[0]
    assert "pageArrives.fade(arriving)" in show and "offset" not in fade and "getAnimations" not in fade


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_hover_that_ran_no_work_of_its_own_is_not_a_slow_input() -> None:
    # pointerout on #whiteboard-container: 352 ms, 343 of them after its handlers. At 4x CPU the
    # same move ran 0 ms of handlers in 16 to 48 ms; its delay is the frame it queued behind,
    # which has its own row. A hover that ran work (the 255 ms strip `pointerover`) still logs.
    out = _lag_node(
        r"""
let t = 9_000_000; Date.now = () => (t += 1000);
const board = el("DIV", "whiteboard-container", root);
run("lagInput")({ name: "pointerout", duration: 352, target: board, startTime: 0, processingStart: 0, processingEnd: 9 });
run("lagInput")({ name: "pointerover", duration: 300, target: board, startTime: 0, processingStart: 5, processingEnd: 260 });
run("lagInput")({ name: "pointerup", duration: 456, target: board, startTime: 0, processingStart: 0, processingEnd: 4 });
console.log(JSON.stringify(run("LAG.queue").map((e) => e.cause)));
"""
    )
    assert out == ["pointerover on div#whiteboard-container", "pointerup on div#whiteboard-container"]


def test_glide_strip_animates_before_it_writes_the_glide_properties() -> None:
    # The resize write phase (prefs.js runResizeJobs) ran `strip.animate` after the `--glide-*`
    # writes: animate on a pseudo-element settles style first, a pass over every descendant that
    # inherits the properties (3.4 to 10.3 ms UpdateLayoutTree at 4x, L-world-class-952). Started
    # before the writes it finds style clean; the frame paints both together.
    source = (JS / "shell-reminders.js").read_text(encoding="utf-8")
    # L-general-568 moved the animate into `measure` (the observer's read phase), still before every
    # write the `write` phase makes (inline there since 2026-12-23); the intent (animate first, then the `--glide-*` writes) is unchanged.
    measure = source.index("const measure = ")
    draw = source.index("write: (seen) =>", measure)
    place = source.index("const slide = ", draw)
    animate = source.index("strip.animate(", measure)
    assert animate < draw
    assert "strip.animate(" not in source[draw:place]
    assert source.index('strip.style.setProperty(`--glide-${k}`', draw) > animate
    assert source.index('strip.classList.add("has-glide")', draw) > animate
def _avatars() -> str:
    return "".join(p.read_text(encoding="utf-8") for p in sorted(JS.glob("avatars*.js")))


def test_b_companion_tempo_kick_reads_after_layout() -> None:
    # L-general-439, dashboard with the companion, a window resize at 4x: a kick of the pacer
    # (`setTimeout(nameMarkBuddyTempo, 0)`, an act or walk starting) read `getAnimations` in a timer,
    # 89.8 ms forced style of 912 elements. Every kick now waits for the layout hook (`nameMarkBuddyTempoLaid`).
    src = _avatars()
    assert "setTimeout(nameMarkBuddyTempo," not in src
    kick = src[src.index("nmb.tempoNow = ") :]
    assert "setTimeout(nameMarkBuddyTempoLaid, 0)" in kick[: kick.index("};")]
    assert src.count("nmb.tempoNow()") >= 4 and "setTimeout(nameMarkBuddyTempo," not in (JS / "companion-travel.js").read_text(encoding="utf-8") + (JS / "companion-menu.js").read_text(encoding="utf-8")


def test_c_window_refit_reads_after_layout() -> None:
    # L-general-439: the resize's refit ran 150 ms on in a timer and its controls read
    # (`nameMarkBuddyControlsIn`, `checkVisibility`) laid out the resized page: 94.6 ms forced, 937 elements.
    sync = (JS / "avatars-sync.js").read_text(encoding="utf-8")
    assert "setTimeout(nameMarkBuddyRefit" not in sync
    assert "nmb.afterLayout(nameMarkBuddyRefit)" in sync


def test_d_timer_acts_start_after_layout() -> None:
    # L-general-439: a wave at a resting pointer (`nmb-act-wavepointer`) and the window's resize reaction
    # started their act in a timer; the hand-over's first read (`nameMarkBuddyBlend`, `getAnimations`)
    # settled the page the app had just written, 97.8 ms forced at 4x on a resize, and the owner's
    # 234 ms (218 forced) on Notes. Both now start inside `nmb.afterClean` (the wave by `nmb.afterCalm`,
    # which is afterClean with a calm wait, the hub's cbb18bd58), on a page just laid out.
    notice = (JS / "avatars-notice.js").read_text(encoding="utf-8")
    wave = notice[notice.index("nmb.waveRest = ") :]
    wave = wave[: wave.index("NMB_WAVE_IDLE);")]
    assert "setTimeout(() => nmb.afterCalm(" in wave
    mind = (JS / "avatars-mind.js").read_text(encoding="utf-8")
    react = mind[mind.index("timer = setTimeout(", mind.index("onViewportResize(")) :]
    assert react.startswith("timer = setTimeout(() => nmb.afterClean(")


def test_e_refit_asks_before_it_moves() -> None:
    # L-general-439, Dashboard resized at 4x: the refit moved the figure (`nameMarkBuddyGo`'s classes restyle its
    # ~950 elements) and then read the controls under its new place, 59 to 94 ms forced (937 elements) in the
    # layout hook. The controls are read first; with no `buddy`, `nameMarkBuddyRefitClear` only asks.
    refit = _fn((JS / "avatars-act.js").read_text(encoding="utf-8"), "nameMarkBuddyRefit")
    ask = refit.index("const over = nameMarkBuddyRefitClear(null, [x, y]);")
    assert ask < refit.index("nameMarkBuddyPut(buddy, x, y);") and ask < refit.index("nameMarkBuddyGo(")
    assert "nameMarkBuddyRefitClear(buddy)) nameMarkBuddyQueuePlace" not in refit
