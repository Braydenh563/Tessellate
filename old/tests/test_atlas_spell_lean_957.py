"""Source text: the spells lean Atlas with one composited wrapper (L-world-class-957).

The *-body keyframes of five spells animated the registered --atl-lean (and --atl-sy) on
.nm-atlas: every one of the 24 figure layers and the poses under them restyled each frame
(about 70 elements; a stars act at 4x CPU ran 14.6 to 20.8 ms a frame against 10.7 to 11.4
with the lean off). The lean now turns .nm-buddy-char, the figure's one wrapper, about the
poses' own origin (31px 90px), with `rotate` and `scale`, which the compositor runs; the layers
keep the act's static lean and the rings (not leaned before) turn back by the same amount.
`rotate(L) scale(1, k)` on the wrapper over a static `rotate(-S)` puts the inner pose's
`rotate(S) scale(sx, sy0)` at `rotate(L) scale(sx, k * sy0)`, the old pose at each frame.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend" / "css" / "atlas-lazy.css").read_text(encoding="utf-8")
CHARS = (ROOT / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")
JS = ROOT / "frontend" / "js"

# The old curves, (stop, lean deg, sy) from each *-body keyframe; None: not set at that stop.
OLD = {
    "journal": [("0%, 100%", 5, 1), ("30%", 7, None), ("68%", 1, 1.01)],
    "stars": [("0%, 100%", -5, None), ("24%, 30%", -10, None), ("62%", -8, None), ("80%", -4, None)],
    "blanket": [("0%, 100%", 2, 0.97), ("50%", 3, 1)],
    "plant": [("0%, 100%", 2, None), ("30%, 44%", 6, None), ("56%", 0, None)],
    "fish": [("0%, 100%", 2, None), ("3.66%", -5, None), ("5.28%", 6, None), ("94.87%", -3, None)],
}
SPELLS = sorted(OLD)


def _keyframes(name: str) -> dict[str, str]:
    m = re.search(r"@keyframes " + re.escape(name) + r" \{(.*)\}\s*$", CSS, re.M)
    assert m, name
    return {s.strip(): body for s, body in re.findall(r"([\d.%, ]+)\{([^}]*)\}", m.group(1))}


def _static(act: str) -> tuple[float, float]:
    m = re.search(r"^#nm-buddy\.nmb-act-" + act + r" \.nm-atlas \{([^}]*)\}", CSS, re.M)
    assert m, act
    lean = float(re.search(r"--atl-lean: (-?[\d.]+)deg", m.group(1)).group(1))
    sy = re.search(r"--atl-sy: ([\d.]+)", m.group(1))
    return lean, float(sy.group(1)) if sy else 1.0


@pytest.mark.parametrize("act", SPELLS)
def test_no_spell_animates_the_lean_on_every_layer(act: str) -> None:
    assert f"atl-ds-{act}-body" not in CSS
    assert not re.search(r"#nm-buddy\.nmb-act-" + act + r" \.nm-atlas \{ animation", CSS)
    # A name the rest hold (atlas-life.js) keeps playing.
    #: The :is() pair is one selector per line now (nested, CSS bucket caps, f3521c9b2 style): the same two targets.
    rule = re.search(r"#nm-buddy\.nmb-act-" + act + r" \.nm-buddy-char \{([^}]*)\}", CSS)
    assert rule, act
    assert f"animation: atl-ds-{act}-lean " in rule.group(1)
    assert "transform-origin: 31px 90px" in rule.group(1)


@pytest.mark.parametrize("act", SPELLS)
def test_the_wrapper_lean_over_the_static_pose_is_the_old_pose(act: str) -> None:
    s, sy0 = _static(act)
    rule = re.search(r"#nm-buddy\.nmb-act-" + act + r" \.nm-buddy-char \{([^}]*)\}", CSS).group(1)
    assert re.search(r"transform: rotate\((-?[\d.]+)deg\)", rule).group(1) == f"{-s:g}"
    if act == "journal":
        # No static sy of its own (a mood's would show): the inner pose holds 1 while it plays.
        assert re.search(r"#nm-buddy\.nmb-act-journal \.nm-atlas \{ --atl-sy: 1; \}", CSS)
    frames = _keyframes(f"atl-ds-{act}-lean")
    assert list(frames) == [stop for stop, _, _ in OLD[act]]
    for stop, lean, sy in OLD[act]:
        body = frames[stop]
        assert float(re.search(r"rotate: (-?[\d.]+)deg", body).group(1)) == lean
        k = re.search(r"scale: 1 ([\d.]+)", body)
        if sy is None:
            assert k is None
        else:
            assert abs(float(k.group(1)) * sy0 - sy) < 1e-4


@pytest.mark.parametrize("act", SPELLS)
def test_the_rings_and_the_tail_turn_back_by_the_lean(act: str) -> None:
    # The rings had no lean, and the tail (atlas-life.js drives it; its layer's own animation is
    # `none !important`) kept the act's static one: the inverse of the wrapper's turn, about the
    # same origin. The tail's turn-back is a box of its own outside its loop box (atlas.js
    # `atl-lw-unturn`): on the loop box it would sit inside the tail's flow `rotate`, about its root.
    s, _ = _static(act)
    rule = re.search(r"#nm-buddy\.nmb-act-" + act + r" \.atl-figure-box > \.atl-orbits,\s*& #nm-buddy\.nmb-act-" + act + r" \.atl-lw-unturn \{([^}]*)\}", CSS)
    assert rule and f"animation: atl-ds-{act}-unlean " in rule.group(1)
    assert "transform-origin: 31px 90px" in rule.group(1)
    frames = _keyframes(f"atl-ds-{act}-unlean")
    assert list(frames) == [stop for stop, _, _ in OLD[act]]
    for stop, lean, _ in OLD[act]:
        turns = [float(a) for a in re.findall(r"rotate\((-?[\d.]+)deg\)", frames[stop])]
        assert abs(sum(turns) - (s - lean)) < 1e-9


def test_away_pauses_the_wrapper_and_the_rings() -> None:
    away = re.search(r"#nm-buddy\.nmb-away :is\(([^)]*)\)", CSS).group(1)
    assert ".nm-buddy-char" in away and ".atl-orbits" in away.replace(".atl-orbits *", "")


def test_the_tail_sits_in_a_turn_back_box_of_its_own() -> None:
    # The same 64 by 92 at the same place, so the tail is drawn where it was; no inline origin.
    draw = (JS / "atlas.js").read_text(encoding="utf-8")
    assert 'unturn.className = "atl-lw-unturn";' in draw
    assert "unturn.appendChild(box)" in draw and 'frag.appendChild(name === "tail" ? atlasUnturnBox(box) : box);' in draw
    assert re.search(r"\.atl-figure-box > \.atl-lw, \.atl-lw-root, \.atl-lw-unturn, \.atl-lw-unturn > \.atl-lw \{ position: absolute; left: 0; top: 0; width: 64px; height: 92px; \}", CHARS)


def test_the_hand_over_eases_the_turn_backs_with_the_wrapper() -> None:
    # Ending a spell eases the wrapper's turn back (nameMarkBuddyBlend); the rings' box and the
    # tail's are eased with it, or they snapped straight while the wrapper eased and the rings
    # swung by the whole lean (up to 8 degrees). The rings' planets stay skipped (audit HR1).
    blend = (JS / "avatars-work.js").read_text(encoding="utf-8")
    assert 'el.matches(".atl-orbits *")' in blend and 'el.closest(".atl-orbits")' not in blend



def test_off_screen_and_hidden_pause_the_wrapper_and_the_turn_backs() -> None:
    # Boot CSS (05-sidebars-themes.css) pauses the figure's loops under `.atl-off` and
    # `data-atlas-hidden`, with !important, and is at its byte cap; the wrapper is outside the
    # figure box and the turn-backs are new, so their pause is here: in the spells' gated block,
    # after every spell's rule, at the same weight, so it outranks them. Only the spells' own:
    # the wrapper's other loops (a hop, a dance) are not this row's.
    acts = r"#nm-buddy:is\(\.nmb-act-fish, \.nmb-act-journal, \.nmb-act-stars, \.nmb-act-blanket, \.nmb-act-plant\)"
    m = re.search(r"& " + acts + r" :is\(\.nm-buddy-char:has\(> \.atl-figure-box\.atl-off\), \.atl-figure-box\.atl-off > :is\(\.atl-orbits, \.atl-lw-unturn\)\),\s*"
                  r"&\[data-atlas-hidden\] " + acts + r" :is\(\.nm-buddy-char, \.atl-figure-box > :is\(\.atl-orbits, \.atl-lw-unturn\)\) \{ animation-play-state: paused; \}\n\}", CSS)
    assert m
    assert set(re.findall(r"nmb-act-(\w+)", acts)) == set(SPELLS)
    uses = [u.start() for act in SPELLS for u in re.finditer(r"#nm-buddy\.nmb-act-" + act + r" [^{]*\{ animation: atl-ds-" + act + r"-(?:un)?lean ", CSS)]
    assert len(uses) == 2 * len(SPELLS) and m.start() > max(uses)
    away = re.search(r"#nm-buddy\.nmb-away :is\(([^)]*)\)", CSS).group(1)
    assert ".atl-lw-unturn" in away


def test_the_hand_over_turns_the_wrapper_and_its_turn_backs_over_one_span() -> None:
    # The wrapper's `rotate` (held by its animation) and its `transform` (a plain rule) were eased
    # over spans set by each one's own turn, and the turn-backs over theirs: at a stars act's end the
    # rings and the tail swung 4.18 degrees off upright and back (endring.js, 8907). One span for all.
    blend = (JS / "avatars-work.js").read_text(encoding="utf-8")
    body = blend[blend.index("function nameMarkBuddyBlend("):]
    body = body[: body.index("\n  }\n") + 4]
    assert 'const turning = eases.filter((e) => e.el.matches(".nm-buddy-char, .atl-figure-box > .atl-orbits, .atl-lw-unturn"))' in body
    assert body.index("const longest") < body.index("for (const { el, moved, ms: duration } of eases)")


def test_a_nap_slows_the_planets_not_the_rings_turn_back() -> None:
    # The blanket's nap plays the rings at a third (atlas-life.js, INBOX 1770); the rings' own box
    # was caught too, so its turn-back ran at a third of the lean's pace and the rings swung
    # 0.85 degrees each way through the nap (endring.js, 8907).
    life = (JS / "atlas-life.js").read_text(encoding="utf-8")
    assert 'if (el?.closest?.(".atl-orbits") && !el.classList.contains("atl-orbits")) anim.updatePlaybackRate(pace);' in life
    assert 'target?.closest?.(".atl-orbits")) anim.updatePlaybackRate' not in life
