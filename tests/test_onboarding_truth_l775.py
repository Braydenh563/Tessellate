"""Source text: the welcome is drawn by a browser-only script, so its strings are read from the source. L-chat-775 and L-chat-956: the welcome says what works with no model, never claims filing waits for one,
keeps the raw data path behind a press, and the first-run name field is not clipped by its own placeholder."""
from tests._app_js import app_js_text


def test_the_welcome_says_what_works_without_a_model():
    js = app_js_text()
    # The first note has nothing to be filed by, so the promise starts at a few (blind test 2026-12-22).
    assert "Once there are a few, it files new ones by their words." in js
    assert "an AI on your computer files your thoughts" not in js


def test_no_slide_says_filing_catches_up_once_a_model_is_on():
    assert "filing catches up" not in app_js_text()  # L-general-71 measured it false


def test_the_data_path_sits_behind_a_press():
    js = app_js_text()
    # The label carries the disclosure's caret since 2026-12-21 (`ph:caret-right Where is it kept?`).
    # It sits under the name field since 2026-12-22, so it names the notes: "it" read as the name.
    assert 'caret-right Where are my notes kept?"' in js and "disclosure-row" in js.split("Where are my notes kept?")[0][-400:]


def test_the_name_field_is_named_beside_it_and_not_inside_it():
    from pathlib import Path

    # A row since 2026-12-22: its words are the label, where a placeholder had 49 px and clipped.
    js = Path("frontend/js/first-run.js").read_text(encoding="utf-8")
    assert "input.placeholder" not in js and 'label: "Add your name"' in js
