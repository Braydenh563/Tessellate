"""Source text: after "showing results for dentist" the rows marked nothing, because only the typed "dentsit" was looked for."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_corrected_words_are_marked_too():
    source = frontend_text("search.js")
    mark = source[source.index("finderState.mark = ") :][:500]
    assert "finderState.corrected.split" in mark
