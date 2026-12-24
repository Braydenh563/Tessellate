"""L-chat-706: the Compress button never does nothing.

The owner clicked it and saw nothing. Measured cause: the "not enough yet"
reply was a plain toast, and a plain toast is dropped while notifications are
muted (status.js `toast`, the `notificationsMuted()` line). A reply to the
person's own click is not a notification. With the model off the reply named
no way forward; it now carries a button to Settings, Models.
"""

from tests.test_no_report_on_expected import _function, with_pieces


def _body() -> str:
    return _function(with_pieces("chat.js"), "async function compressChatContext(")


def test_the_too_short_reply_is_shown_even_when_notifications_are_muted():
    body = _body()
    branch = body[body.index("if (covered < 2) {") : body.index("return;")]
    assert "exempt: true" in branch
    assert ", true," not in branch  # still a notice, never an error


def test_the_too_short_reply_says_how_much_is_needed_and_how_much_there_is():
    body = _body()
    assert "Compress needs ${KEEP_RECENT_TURNS + 2} exchanges or more. This chat has ${chatConv.turns.length}." in body


def test_the_model_being_off_leads_to_the_model_picker():
    body = _body()
    branch = body[body.index("} catch (error) {") : body.index("} finally {")]
    assert "error?.status === 503" in branch
    assert 'toastAction(' in branch and '"Open Settings, Models"' in branch
    assert 'openSettingsModal("models")' in branch
