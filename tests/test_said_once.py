"""Source text: pytest has no layout engine (`heads.js rest` and the pictures are the check); what is kept here is the shared parts.
A thing is said once on a screen (docs/DESIGN.md, "At rest"; L-ui-modernisation-6954): with nothing there a head is the page's plain
name, an empty state repeats none of the dock's buttons, and that no model is connected is one notice a page.
"""

from __future__ import annotations

from pathlib import Path

FRONT = Path(__file__).resolve().parent.parent / "frontend"


def _js(name: str) -> str:
    return (FRONT / "js" / name).read_text(encoding="utf-8")


def test_an_empty_pages_head_is_its_plain_name() -> None:
    body = _js("library-doc-types.js").split("nounCount.dock = function", 1)[1].split("\n};", 1)[0]
    assert "`No ${many}`" not in body and "many[0].toUpperCase() + many.slice(1)" in body


def test_an_empty_state_repeats_no_button_of_its_dock() -> None:
    page = (FRONT / "surfaces/notes.html").read_text(encoding="utf-8")
    for word, name, start in (("New goal", "goals-view.js", "function emptyState("), ("New list", "goals-view.js", "function emptyState("),
                              ("Read notes now", "questions-view.js", "function questionsEmpty("), ("New task", "tasks-view.js", "function emptyState(")):
        #: A phone's button reads "+ New", so there its whole name is the label.
        assert f"{word}</" in page or f'aria-label="{word}"' in page, f"the dock holds {word}"
        assert word not in _js(name).split(start, 1)[1].split("\n  }\n", 1)[0], word


def test_the_writing_rooms_rule_line_waits_for_the_notice_to_go() -> None:
    css = (FRONT / "css/writing-desk-lazy.css").read_text(encoding="utf-8")
    assert "#draft-offline:not(.hidden) ~ .draft-columns .draft-rule-line {\n  display: none;" in css
