"""L-ui-modernisation-3258: a phone's dock is written in the order drawn, for readers that ignore reading-flow."""

from tests._app_js import frontend_text


def test_the_phone_moves_the_actions_before_the_search():
    shell = frontend_text("phone-shell.js")
    assert "find.before(actions)" in shell and "dock.append(actions)" in shell
