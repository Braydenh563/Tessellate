"""Source text: the behaviour is in the browser and was measured there; this pins the wiring. L-documents-1552: the first Replace press selects the next match and replaces it, instead of only selecting."""

from pathlib import Path

PANEL = Path("frontend/js/documents-find-panel.js").read_text()


def test_replace_selects_the_next_match_first_when_the_caret_is_not_on_one() -> None:
    body = PANEL[PANEL.index("const replaceVia = (everything)"):]
    body = body[: body.index("one.addEventListener")]
    assert "L-documents-1552" in body
    assert body.index("CM.search.findNext(view);\n      }") < body.index("CM.search.replaceNext")
    assert "!everything && query().valid && query().search" in body
