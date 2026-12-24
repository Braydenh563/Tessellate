"""Source text: the behaviour is in the browser and was measured there; this pins the wiring. L-graph-1813: a note opened from the graph (or any jump) keeps a mark once the flash is gone."""

from pathlib import Path

from tests._app_js import app_js_text

CSS = Path("frontend/css/01-forms-settings.css").read_text()


def test_flash_entry_marks_the_opened_row_and_clears_the_last_one() -> None:
    js = app_js_text()
    at = js.index("async function flashEntry")
    body = js[at : at + 5000]
    assert 'classList.add("is-opened")' in body
    assert 'card.closest?.(".entry-list")?.querySelectorAll("li.is-opened")' in body


def test_the_opened_mark_is_the_selected_fill_and_does_not_move_the_row() -> None:
    rule = CSS[CSS.index(".entry-list li.is-opened {") :].split("}")[0]
    # The mark moved from a side stripe to the selected fill every other list uses (docs/DESIGN.md).
    assert "background: var(--accent-soft);" in rule and "border" not in rule and "box-shadow" not in rule
