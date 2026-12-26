"""Source text: the popover width and Enter need a browser, which the sweep measured; this pins the fallback and the flex rule (L-documents-177)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "frontend"


def test_quoted_replacement_is_a_candidate() -> None:
    text = (ROOT / "js/documents-suggest-panel.js").read_text()
    body = text[text.index("function docSuggestAlternatives") :]
    body = body[: body.index("One drawing")]
    assert "quoted.length === 1" in body and "out.push(quoted[0])" in body


def test_head_word_does_not_shrink() -> None:
    css = "".join(p.read_text() for p in (ROOT / "css").glob("*.css"))
    block = css[css.index(".doc-suggest-head .doc-finding-words {") :].split("}")[0]
    assert "flex: 0 0 auto" in block
