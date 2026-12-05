"""L-general-83: the companion's own placement check leaves it alone while its size grip is held.

`nameMarkBuddyCheck` stepped the figure aside mid-pull, so the grip's origin moved under the pointer and the size read
low (companionlife sweep: 1.24 against 1.3). Dragging and walking were already excused; sizing now is too."""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_the_placement_check_waits_for_the_size_grip() -> None:
    check = (JS / "avatars-place.js").read_text(encoding="utf-8")
    body = check[check.index("function nameMarkBuddyCheck() {"):][:1400]
    guard = body[body.index("if (!buddy || nmb.pinned"):][:300]
    assert 'buddy.classList.contains("nmb-sizing")' in guard
    # The class the guard reads is the one the grip sets and clears.
    build = (JS / "avatars-build.js").read_text(encoding="utf-8")
    assert 'buddy.classList.add("nmb-sizing")' in build and 'buddy.classList.remove("nmb-sizing")' in build
