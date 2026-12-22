"""Source text: the welcome is drawn by a browser-only script, so its strings are read from the source. L-chat-775 and L-chat-956: the welcome says what works with no model, never claims filing waits for one,
keeps the raw data path behind a press, and the first-run name field is not clipped by its own placeholder."""
from tests._app_js import app_js_text


def test_the_welcome_says_what_works_without_a_model():
    js = app_js_text()
    assert "files your notes by their words and finds them again when you ask" in js
    assert "an AI on your computer files your thoughts" not in js


def test_no_slide_says_filing_catches_up_once_a_model_is_on():
    assert "filing catches up" not in app_js_text()  # L-general-71 measured it false


def test_the_data_path_sits_behind_a_press():
    js = app_js_text()
    # The label carries the disclosure's caret since 2026-12-21 (`ph:caret-right Where is it kept?`).
    # It sits under the name field since 2026-12-22, so it names the notes: "it" read as the name.
    assert 'caret-right Where are my notes kept?"' in js and "disclosure-row" in js.split("Where are my notes kept?")[0][-400:]


def test_the_name_placeholder_fits_its_field():
    from pathlib import Path

    # "Type it": 49 px in the three-column card, so "Your first name" and "First name" both clip.
    assert 'input.placeholder = "Type it"' in Path("frontend/js/first-run.js").read_text(encoding="utf-8")
