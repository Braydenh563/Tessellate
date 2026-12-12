"""Source text: the picker is wired in the browser by date-field.js and sheets-selects.js, which pytest cannot run.

INBOX 904 B16: a date field drawn after boot is still the app's own picker.

The owner: "the properties panel popups like with the date select aren't the
custom style used in the reminders tab". `watchForSelects` enhanced the date
and time inputs in the page at boot and only `<select>`s that were added later,
so the document properties panel (a typed field, `type: book` -> "finished"),
which draws its inputs when a document opens, got the browser's grey calendar.
The browser check is `scratchpad/ui-sweeps/docpropdate.js`.
"""

from __future__ import annotations

from tests._app_js import with_pieces


def test_the_observer_enhances_date_fields_added_later():
    selects = with_pieces("sheets-selects.js")
    watch = selects[selects.index("function watchForSelects()"):]
    watch = watch[: watch.index("\n}\n")]
    observer = watch[watch.index("bodyNodesAdded.records.push"):]
    assert "enhanceDateField(" in observer
    assert 'input:is([type="date"], [type="time"], [type="datetime-local"])' in observer


def test_datetime_local_fields_are_the_app_picker_too():
    """L-ui-modernisation-413: the New meeting dialog's When opened Windows' grey picker."""
    import re
    from pathlib import Path

    selects = with_pieces("sheets-selects.js")
    assert "date|time|datetime-local" in selects
    # Every place that selects the date and time inputs by type names datetime-local as well.
    for chunk in re.findall(r"input:is\(\[type=\"date\"\][^)]*\)", selects):
        assert "datetime-local" in chunk, chunk
    wire = (Path(__file__).resolve().parent.parent / "frontend/js/date-field.js").read_text()
    assert 'input.type === "datetime-local"' in wire
