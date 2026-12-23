"""Source text: the frontend has no JS runner here, and the timing is covered live by perchall.js.

A perched companion looks again when content is added under it, and when a walk dropped the look.

`perchall.js` "content grew": a list filled a scrolling section, so no size changed and no size observer fired; a card
title slid under the figure on the status bar and was found only on the next beat. The views observer now queues a
throttled look for child changes, and the look dropped while the figure walks is asked again on a timer.
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_child_changes_in_a_tab_queue_a_look():
    src = (JS / "avatars-views.js").read_text()
    assert "function nameMarkBuddyContentLook" in src
    assert 'r.type === "childList"' in src and "nameMarkBuddyContentLook();" in src
    assert "nmbContentLookAt + 300" in src, "the look must be throttled"


def test_typing_in_an_editor_is_not_content_that_needs_a_look():
    """L-general-671: CodeMirror rewrites its line and cursor nodes on every key; each childList record queued a full
    look (elementsFromPoint and a box per control), 28 of them in 40 keys on a 190k-character document at 4x."""
    src = (JS / "avatars-views.js").read_text()
    assert "records.some(nmbContentMoved)" in src
    moved = src.split("const nmbContentMoved = ", 1)[1].split(";\n", 1)[0]
    assert "!r.target.closest?.(NMB_NOT_CONTENT)" in moved
    assert "n.nodeType === 1" in moved, "a status or count rewritten as text is not content"
    assert '".tab-page.hidden"' in moved, "a hidden tab's build is under nothing"
    sel = src.split("const NMB_NOT_CONTENT = ", 1)[1].split(";", 1)[0]
    assert "#nm-buddy" in sel and ".cm-editor" in sel and "[contenteditable]" in sel


def test_an_editor_key_does_not_undo_the_clear_look():
    """L-general-671: every key stamped `pageAt`, which the clear guard and the glued poll read as a changed page, so
    each look scanned again (472 ms of a 7.4 s typing profile at 4x). They read `contentAt`, which editor text skips."""
    views = (JS / "avatars-views.js").read_text()
    assert "if (records.some(nmbContentWrite)) nmb.contentAt = nmb.pageAt;" in views
    assert "!r.target.closest?.(NMB_NOT_CONTENT) : nmbContentMoved(r)" in views
    assert "nmb.contentAt <= clear.at" in (JS / "avatars-place.js").read_text()
    assert "if (nmb.contentAt <= nmbFollow.pollAt" in (JS / "avatars-travel.js").read_text()


def test_a_look_dropped_on_a_walk_is_asked_again():
    src = (JS / "avatars-place.js").read_text()
    body = src[src.index("function nameMarkBuddyCheck()"):]
    # L-general-113: a poof under way is a walk here too (the look read the face mid-poof and restarted the move).
    walk = body.index('contains("nmb-walking")) && !nmb.pinned')
    assert 'classList.contains("nmb-poofing") || ' in body[walk - 60:walk]
    assert "setTimeout(queueNameMarkBuddyCheck, 300)" in body[walk:walk + 400]
    assert walk < body.index("nmb.pinned || nmb.away"), "the walk branch must come before the dropping gate"


def test_a_face_scan_is_not_repeated_over_a_page_being_written():
    """L-ui-modernisation-367: three scans in the half second after a Library press laid out a page still being drawn."""
    src = (JS / "avatars-place.js").read_text()
    body = src[src.index("function nameMarkBuddyCheck()"):]
    gate = body.index("nmb.faceScan === scanned")
    assert "performance.now() - nmb.pageAt < 100" in body[gate:gate + 120]
    assert "setTimeout(queueNameMarkBuddyCheck, 150)" in body[gate:gate + 300]
    assert gate < body.index("nameMarkBuddyFaceControls(buddy, cut)"), "before the read"
    # Stricter since perchall's stuck hang: only a look that found nothing under the face AND nothing under the legs
    # stands in for the next one (a face-only empty answer kept a figure on the Timeline's buttons).
    clear = body.index("nmb.faceScan = scanned;")
    assert "!under.length && !nameMarkBuddyCoversOne(" in body[clear - 260:clear], "only a wholly clear look stands in for the next look"
    assert "nameMarkBuddyHits(" in src[src.index("function nameMarkBuddyCoversOne("):][:400], "which asks the legs too"
    assert 'nmb.faceScan = "";' in body[clear:clear + 300]


def test_clear_is_stamped_only_by_a_look_that_measured_it():
    """perchall (CI shard 2 and 1 run in 3 here): stamped before the scan, a look skipped as "page being written" left a
    clear it never measured; the look 150ms on took it, and the figure hung over the Timeline's view buttons for a minute."""
    src = (JS / "avatars-place.js").read_text()
    body = src[src.index("function nameMarkBuddyCheck()"):]
    body = body[: body.index("\n  function ", 10)]
    stamps = [i for i in range(len(body)) if body.startswith("nmb.lastClear = { same", i)]
    assert len(stamps) == 1, "one stamp, in the clear branch"
    assert body.index("nameMarkBuddyFaceControls(buddy, cut)") < stamps[0], "after the read, never before the skip"
    assert body.index("nmbChurnClear(\"cover\")") > stamps[0]


def test_the_row_window_retune_reads_after_the_frame_that_draws_the_rows():
    src = (JS / "row-window.js").read_text()
    assert "afterFrames(() => { if (!off) rowWindowRetune(" in src
