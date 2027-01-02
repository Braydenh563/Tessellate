"""Source text: the save buttons need a browser to press; the limit is read from the text (L-ui-modernisation-331)."""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text


def test_client_limit_matches_the_server() -> None:
    """Client limit matches the server: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    schemas = (Path(__file__).parents[1] / "src/tessellate/entry/schemas.py").read_text()
    server = int(re.search(r"MAX_NOTE_CONTENT = ([\d_]+)", schemas).group(1).replace("_", ""))
    js = frontend_text("capture-ask.js")
    assert f"const over = text.length - {server};" in js


def test_every_save_path_checks_it() -> None:
    #: Too long is offered as a document (note-over-limit.js), never sent.
    assert frontend_text("capture-save.js").count("if (captureNeedsWords.overLimit(content)) return lazyScript(\"/js/note-over-limit.js\")") == 2
    assert "captureNeedsWords.overLimit(text, " in frontend_text("capture-card.js")
