"""Opening the graph's help moves nothing (owner, 2026-10-12: "the graph still
shifts when I open that tooltip dropdown"). The help panel was watched like a
side panel, so the map refitted around it: measured, the camera moved 215px.
It is a menu over the map, like the gear's options and the dock."""

from tests._js_scope import canvas_text

JS = canvas_text()


def test_the_help_panel_floats_and_is_not_watched_for_the_refit():
    line = next(ln for ln in JS.splitlines() if ln.startswith("const GC_FLOATING"))
    assert "#graph-help-panel" in line


def test_the_help_panel_is_not_part_of_the_fit():
    """Until 2026-12-22 this asserted the opposite (a Fit kept clear of the open panel). The owner asked
    that a layout never depend on an open panel: the fit it left was kept after the panel closed."""
    block = JS[JS.index("const GC_FIT_OVERLAYS") : JS.index("];", JS.index("const GC_FIT_OVERLAYS"))]
    assert "#graph-help-panel" not in block
