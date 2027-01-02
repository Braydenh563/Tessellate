"""Source text: the browser draws Find anything's quick answer, so what draws it is all there is to check."""

from pathlib import Path

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parent.parent


def test_the_answer_is_drawn_as_markdown():
    assert "appendInline(text, got.answer.text)" in app_js_text()


def test_the_answer_has_the_list_inset():
    css = (ROOT / "frontend/css/search-lazy.css").read_text(encoding="utf-8")
    rule = css.split(".finder-answer {", 1)[1].split("}", 1)[0]
    assert "var(--card-pad-x)" in rule


def test_a_sum_is_worked_out_with_the_calculator_route():
    js = app_js_text()
    #: A sum is the box's first row now (L-general-8506), not the line a question gets.
    body = js.split("function paletteUtilityAnswer", 1)[1][:2400]
    assert "/utilities/work?q=" in body and "copyToClipboard" in body
