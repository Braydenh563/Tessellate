"""Source text: L-ui-modernisation-6971, one title and a quiet side list. The live numbers are in the CHANGELOG line."""

from __future__ import annotations

from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def _read(name: str) -> str:
    return (FRONTEND / name).read_text(encoding="utf-8")


def test_the_bar_title_steps_down_while_the_first_heading_is_shown():
    js = _read("js/documents-scroll-status.js")
    assert 'title.classList.toggle("is-quiet"' in js and "docTitleWatch();" in js
    css = _read("css/library-lazy.css")
    rule = css[css.index(".dock #doc-title.is-quiet {") :]
    assert "var(--text-lg)" in rule[: rule.index("}")] and "font-weight: 500" in rule[: rule.index("}")]


def test_new_is_quiet_on_the_writing_page_caret_too():
    assert '<button id="doc-new" class="ghost small split-button-main"' in _read("surfaces/documents.html")
    assert 'opener.classList.remove("icon-only");' in _read("js/documents-file-kind.js")
    assert ".doc-new-split .menu-wrap > .split-button-caret.ghost {" in _read("css/library-lazy.css")


def test_a_markdown_row_says_its_time_alone():
    js = _read("js/documents-surface.js")
    facts = js[js.index("function docItemFacts(") : js.index("function renderDocList(")]
    assert 'if ((doc.file_type || "md") === "md") return when;' in facts
