"""Source text: the ui sweeps drive the companion's internals from outside
avatars.js, whose file is an IIFE now; they reach them through `nmb`, so the
handles have to exist (L-ui-modernisation-75)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_companion_internals_the_sweeps_call_are_on_nmb_sweep():
    """One handle object since the base's `nmb.sweep` (merged 2026-11-22): the tick and the pat ride on it."""
    text = (ROOT / "frontend" / "js" / "avatars-sync.js").read_text(encoding="utf-8")  # moved out of avatars.js in its split
    line = next(row for row in text.splitlines() if row.startswith("  nmb.sweep = {"))
    for name in (
        "nameMarkBuddyTick",
        "nameMarkBuddyPet",
        "nameMarkBuddyIndexReset",
        "nameMarkBuddyBeat",
        "nameMarkBuddyCheck",
        "nameMarkBuddyDrift",
        "nameMarkBuddySeen",
        "NMB_EXPR_EVENTS",
    ):
        assert name in line


def test_phone_sidebar_openers_mount_as_each_surface_is_built():
    text = (ROOT / "frontend" / "js" / "phone-shell.js").read_text(encoding="utf-8")
    # One call per surface: tests/test_phone_sidebar_openers_lazy.py pins each builder by name.
    for surface in ("notes", "chat", "documents", "library"):
        assert f'onSurface("{surface}", mountPhoneSidebarOpeners);' in text


def test_notes_sidebar_is_wired_when_its_surface_is_built():
    text = (ROOT / "frontend" / "js" / "sidebar-resize.js").read_text(encoding="utf-8")  # moved out of sheets-selects.js
    assert (
        'for (const name of ["notes", "documents", "chat", "library"]) onSurface(name, wire);'
        in text
    )


def test_floating_new_buttons_follow_their_surfaces_for_notes_and_library():
    text = (ROOT / "frontend" / "js" / "phone-shell.js").read_text(encoding="utf-8")
    assert (
        'for (const name of ["notes", "notesTasks", "notesPromises", "library", "reminders", "timeline", "graph"]) onSurface(name'
        in text
    )


def test_graph_hit_testing_is_reachable_for_the_sweeps():
    text = (ROOT / "frontend" / "js" / "graph-canvas-pane.js").read_text(encoding="utf-8")  # moved out of graph-canvas.js in its split
    # The hook is a multi-line object keyed by short names since the sweeps were repointed (L-world-class-412).
    start = text.index("  renderGraphCanvas.sweep = {")
    block = text[start : text.index("\n  };", start)]
    for key, name in (
        ("bowPoint", "gcBowPoint"),
        ("curvedLinks", "gcCurvedLinks"),
        ("edgeAtWorld", "gcEdgeAtWorld"),
        ("nodeAtWorld", "gcNodeAtWorld"),
        ("selectionChanged", "gcSelectionChanged"),
        ("worldPoint", "gcWorldPoint"),
    ):
        assert f"{key}: {name}," in block


def test_editor_hint_is_applied_as_each_surface_is_built():
    text = (ROOT / "frontend" / "js" / "editor-boot.js").read_text(encoding="utf-8")
    # The loop names its variable `name` now; the call per built surface is the same.
    assert 'onSurface(name, editorHintAllPlaceholders);' in text
