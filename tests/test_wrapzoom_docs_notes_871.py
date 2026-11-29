"""Documents, Notes and Library keep their rows, rings and labels apart at every
zoom and resolution (L-world-class-871; the owner, 2026-11-11: "make sure the
wrapping and ui issues arent an issue anywhere else from zoom or resolution").

Measured by `scratchpad/ui-sweeps/wrapzoom-docs.js` and `wrapzoom-notes.js`
over ten viewports. These pin what each fix rests on.
"""

from __future__ import annotations

from tests._app_js import documents_text


def test_the_strip_fits_with_its_own_group_at_the_end_of_the_row():
    """The note strip's group was mounted before the extras (pairs, menu), so
    the fit measured its right edge mid-row (1053 of 1222) and folded nothing;
    the trim then moved it to the end and the row ran 185px past its column
    (scroll 1088, client 903 at 1280x720). The group goes last before the fit
    measures."""
    docs = documents_text()
    fit = docs[docs.index("function fitDocToolbarRow") :]
    fit = fit[: fit.index("\n  //: More says")] if "\n  //: More says" in fit else fit
    put_back = fit.index("bar.appendChild(tools)")
    assert put_back < fit.index("const measurable"), "the group is moved after it is measured"
    trim = docs[docs.index("function trimDocToolbarGroup") :]
    trim = trim[: trim.index("const shown = ")]
    assert "bar.appendChild(tools)" not in trim, "one put-back, in the fit, not two"
