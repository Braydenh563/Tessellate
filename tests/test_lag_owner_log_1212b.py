"""Source text: slow inputs in the owner's lag log of 2026-12-12b (L-general-440, Windows).

A forced layout is a read placed after a write, which no test without a browser can time; the
shape that fixed each is pinned here. The timing comes from a probe with Event Timing, the
long-animation-frame API and a trace, at 4x CPU with 300 notes; its numbers are on each test.
"""

from __future__ import annotations

from pathlib import Path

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
    assert 'card.classList.remove("section-arriving")' in show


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
    # 234 ms (218 forced) on Notes. Both now start inside `nmb.afterClean`, on a page just laid out.
    notice = (JS / "avatars-notice.js").read_text(encoding="utf-8")
    wave = notice[notice.index("nmb.waveRest = ") :]
    wave = wave[: wave.index("NMB_WAVE_IDLE);")]
    assert "setTimeout(() => nmb.afterClean(" in wave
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
