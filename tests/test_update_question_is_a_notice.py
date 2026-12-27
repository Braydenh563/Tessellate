"""Source text: the question is drawn by the browser, so what it is built from is what can be asserted here.

A tester: the update question covered a draft brought back by a reload, and was a modal on the second start.
It is a notice under the top bar, which waits and covers nothing (measured in the running app).
"""

from tests._app_js import app_js_text


def _body(name: str) -> str:
    js = app_js_text()
    start = js.index(f"function {name}(")
    return js[start : js.index("\n}\n", start)]


def test_the_question_opens_no_dialog_and_takes_no_focus():
    built = _body("askUpdateChoiceOnce") + _body("updateChoiceNotice")
    for word in ("confirmDialog", "modal-overlay", "aria-modal", "dialogLife", ".focus("):
        assert word not in built, word
    assert '"notice update-bar"' in built


def test_it_keeps_the_two_answers_and_can_be_hidden_without_one():
    built = _body("updateChoiceNotice")
    assert '"Check automatically"' in built and '"Don\'t check"' in built
    assert '"data-dismiss", "notice"' in built and "sessionStorage" in built
    assert "done(undefined)" in built


def test_a_second_start_does_not_stack_a_second_question():
    """Lock and unlock runs the start again while the question is still up."""
    js = app_js_text()
    body = js[js.index("async function updateChoiceNotice()") :]
    body = body[: body.index("return new Promise(")]
    assert body.index("updateChoiceNotice.up?.isConnected") > body.index("await lazyScript(")
