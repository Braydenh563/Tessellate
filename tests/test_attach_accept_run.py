"""Source text: a lost function body in a merge shows only as a missing definition across two lazy-loaded scripts, so the test pins that the hand-off and its body both exist in the source.

A file pasted, dropped or picked into a note box: settings-wiring.js's `handleFileUpload` hands the work to
`handleFileUpload.run` in the lazy attach-accept.js. A merge of the base (f82b262f5) kept the hand-off and dropped
the body, so every paste threw "handleFileUpload.run is not a function"."""

from tests._app_js import raw_with_pieces
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_the_upload_hand_off_has_its_body() -> None:
    wiring = raw_with_pieces("settings-wiring.js")
    accept = (JS / "attach-accept.js").read_text(encoding="utf-8")
    assert "return attachAcceptRun(textarea, files);" in wiring
    assert "const run = async function (textarea, files) {" in accept and "attachAcceptRun: run" in accept
    # The staged path and the inline upload both survive the move.
    assert 'const canStage = textarea.id === "entry-content";' in accept
    assert 'apiJson("/media/upload"' in accept


def test_attach_accept_loads_on_the_desk_window_where_handle_file_upload_does_not_exist():
    """L-ui-modernisation-350: the desk page has no capture-upload.js, so an unguarded `handleFileUpload.run =`
    threw ReferenceError on the card's open and ATTACH_ACCEPT was never defined for capture-stage.js."""
    text = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "attach-accept.js").read_text(encoding="utf-8")
    # L-general-460: the hand-off is a global of its own; a property set on `handleFileUpload` at boot landed on
    # the lazy stand-in and every paste, drop and pick threw. The test's intent (loads on the desk, hand-off exists)
    # is unchanged; the mechanism it pins moved.
    assert "window.handleFileUpload.run = run" not in text
    assert "Object.assign(window, { ATTACH_ACCEPT, attachAcceptRun: run });" in text
