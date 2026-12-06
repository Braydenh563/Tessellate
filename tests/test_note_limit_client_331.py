"""The note limit is checked before Save (L-ui-modernisation-331)."""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text


def test_client_limit_matches_the_server() -> None:
    schemas = (Path(__file__).parents[1] / "src/tessellate/api/schemas.py").read_text()
    server = int(re.search(r"MAX_NOTE_CONTENT = ([\d_]+)", schemas).group(1).replace("_", ""))
    js = frontend_text("capture-ask.js")
    assert f"captureNeedsWords.maxChars = {server};" in js


def test_every_save_path_checks_it() -> None:
    ask = frontend_text("capture-ask.js")
    assert ask.count("const tooLong = captureNeedsWords.overLimit(content);") == 2
    assert "captureNeedsWords.overLimit(text)" in frontend_text("capture-card.js")
