"""Source text: `nameMarkBuddyCheck` is a browser-global function over live DOM and pointer state; the text pins the guard a companion sweep measured.

L-general-106: the companion's own placement check leaves it alone while its size grip is held.

`nameMarkBuddyCheck` stepped the figure aside mid-pull, so the grip's origin moved under the pointer and the size read
low (companionlife sweep: 1.24 against 1.3). Dragging and walking were already excused; sizing now is too.
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _check_body(src: str) -> str:
    """The whole of `nameMarkBuddyCheck`: its gates gained comments and an earlier walk gate, so a fixed-length slice
    from its start lost the guard (the guard itself is unchanged)."""
    start = src.index("function nameMarkBuddyCheck() {")
    return src[start : src.index("\n  }\n", start)]


def test_the_placement_check_waits_for_the_size_grip() -> None:
    check = (JS / "avatars-place.js").read_text(encoding="utf-8")
    body = _check_body(check)
    guard = body[body.index("if (!buddy || nmb.pinned"):][:420]
    assert 'buddy.classList.contains("nmb-sizing")' in guard
    # The class the guard reads is the one the grip sets and clears.
    build = (JS / "avatars-build.js").read_text(encoding="utf-8")
    assert 'buddy.classList.add("nmb-sizing")' in build and 'buddy.classList.remove("nmb-sizing")' in build


def test_the_placement_check_does_not_end_a_toss_in_the_air() -> None:
    """`nameMarkBuddyMoveTo` ends a flight where it is, so a look that moved the figure mid-toss left it with no
    landing and no kept spot (companioninteract failed 2 of 3 runs, traced to nameMarkBuddyPerchGone)."""
    check = (JS / "avatars-place.js").read_text(encoding="utf-8")
    body = _check_body(check)
    guard = body[body.index("if (!buddy || nmb.pinned"):][:420]
    assert "nmb.flight) return;" in guard
    travel = (JS / "avatars-travel.js").read_text(encoding="utf-8")
    assert "nmb.flight?.stop();" in travel[travel.index("function nameMarkBuddyMoveTo"):][:600]


def test_the_beat_waits_for_the_size_grip_too() -> None:
    """The beat's own placement stepped the figure aside mid-pull (companionlife "size drag": contact 486 to 863, the
    saved size stayed 1.3); its busy list now holds `.nmb-sizing` as the check's gate does."""
    src = (JS / "avatars-place.js").read_text(encoding="utf-8")
    beat = src[src.index("function nameMarkBuddyBeat() {") :][:2200]
    assert '".nm-buddy-dragging, .nmb-walking, .nmb-poofing, .nmb-sizing"' in beat
