"""Find anything's quick answer reads as text, on the list's own inset.

Source text: what draws it is the browser, so the words are all there is here.
"""

from pathlib import Path

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parent.parent


def test_the_answer_is_drawn_as_markdown():
    assert "appendInline(text, got.answer.text)" in app_js_text()


def test_the_answer_has_the_list_inset():
    css = (ROOT / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")
    rule = css.split(".finder-answer {", 1)[1].split("}", 1)[0]
    assert "var(--card-pad-x)" in rule


def test_a_sum_is_worked_out_with_the_calculator_route():
    js = app_js_text()
    body = js.split("async function finderAnswerLine", 1)[1].split("const run = ++finderState.run", 1)[0]
    assert "/utilities/work?q=" in body and "copyToClipboard" in body
