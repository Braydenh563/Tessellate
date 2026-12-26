"""Audit 1031 class 26 (N27, N37, N46): a dock keeps its list controls.

N27: Sort, Cards or Rows and Select sat in the dock's ⋯ at 1440 (a count
rule: past seven items a dock folds). Every dock now folds by width alone
(INBOX 1520). N37: a suggested tag is a button (class 28 made it one), and a batch
act hands focus back to Select. N46: a note opened from the list is a step of
the one history, so Back names the view before it."""

from __future__ import annotations

from pathlib import Path
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def _js(name: str) -> str:
    return (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")


def test_every_dock_folds_by_width_and_never_by_count():
    """INBOX 1520 (the owner, N27): items fold into the ⋯ only when the row runs out of room."""
    text = frontend_text("phone-shell.js")
    assert "DOCK_FOLD_PAST" not in text and "dockItemCount" not in text and "DOCK_KEEPS_ABOVE" not in text
    fit = text.split("function fitDock(dock)", 1)[1].split("\n}\n", 1)[0]
    # Everything shown first, so the answer depends on the width alone; then the arrange zone, then the actions.
    #: A dock with nothing folded is already "everything shown", so it may ask
    #: `dockTight` before the unfold and write nothing (INBOX 1534); a folded one
    #: unfolds before it asks.
    unfold = fit.index("foldDockArrange(dock, false)")
    assert unfold < fit.index("dockTight(dock)", unfold) < fit.index("dockFits.step(dock, 1)")
    assert '!dock.querySelector(".dock-arrange-slot, .dock-action-slot, [data-folded-from]") && !dockTight(dock)' in fit
    #: L-ui-modernisation-400: the same two steps, now also recording how far it folded (`level`).
    arrange = fit.index("dockFits.step(dock, 1)")
    assert arrange < fit.index("dockFits.note(dock, width, 1, dockTight(dock))", arrange) < fit.index("dockFits.step(dock, 2)")
    #: The two steps are the arrange zone then the actions, or the other way round for a dock that asks (Notes, 2026-12-22).
    assert '((n === 1) === !dock.matches?.("[data-fold-actions-first]") ? foldDockArrange : foldDockActions)(dock, true)' in text
    assert "new ResizeObserver" in text and "contentRect.width" in text


def test_a_dock_in_a_template_surface_is_watched_once_it_is_built():
    """C20 (W34): Notes is a `<template data-surface>` built on its first open (X15), so its dock was not
    in the page when `initDockFolding` looked: nothing watched it and, with the connections rail open, it
    wrapped to two rows (82 px against 46) at 1366 to 1500. Each surface's docks are watched as it is built."""
    text = frontend_text("phone-shell.js")
    init = text.split("function initDockFolding()", 1)[1].split("\n}\n", 1)[0]
    assert "watchDocks" in init and "onSurface(" in init and "SURFACES" in init
    assert "WeakSet" in init, "a dock is observed once, however many surfaces build around it"


def test_a_batch_act_hands_focus_back_to_select():
    text = _js("skills.js")
    body = text.split("function exitSelectMode()", 1)[1].split("\n}\n", 1)[0]
    assert 'restoreFocusTo(() => ($("select-btn").offsetParent ? $("select-btn")' in body


def test_a_note_opened_from_the_list_is_a_step_of_the_one_history():
    text = _js("capture-ask-more.js")
    assert 'recordTabVisit("notes", `note:${id}`' in text
    nav = frontend_text("navigation.js")
    assert "title: prev ? `Back to ${entryLabel(prev)}`" in nav


def test_a_dock_that_is_not_shown_is_not_measured():
    """L-general-165: a hidden dock reported width 0 and `fitDock` read `offsetParent` on it, a
    layout read per hidden dock per tab switch (4 to 12 fits a press, 7 of 12 on a hidden dock)."""
    init = frontend_text("phone-dock-folding.js").split("function initDockFolding()", 1)[1]
    #: L-ui-modernisation-396 moved the check into the dock's resize-phase `read`, still ahead of
    #: the `offsetParent` read and of `fitDock`: a dock reporting 0 with no width is not moved.
    #: `size` is the box's width, or its height said negative when it has none (2026-12-22).
    read = init.split("write: (width) => width && fitDockNarrower(owner, width)", 1)[0]
    #: `size` is the zone's width, or its height where a phone's strut has none (2026-12-22).
    assert "if (size || owner.clientWidth) moved = true;" in read and "const size = contentRect.width || -contentRect.height;" in read
    assert read.index("owner.clientWidth) moved") < read.index("moved && !!owner.offsetParent")


def test_focus_is_given_again_after_a_bulk_delete_has_redrawn_the_list():
    # Source text: the run needs the whole notes list; measured in Chromium, focus went to <body>.
    body = frontend_text("skills.js").split("async function batchDelete()", 1)[1].split("\n}\n", 1)[0]
    assert body.index("await refreshEntries(ids)") < body.index("restoreFocusTo(() => document.querySelector(\"#entry-list > li[data-id]\")")
