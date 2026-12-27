"""L-documents-7840: a line written right to left is laid out that way in the editors, with its bullet or quote bar on
the right. L-documents-9300: Ctrl+F while a writing-check menu holds the focus opens the note's Find, not the page
search. Measured in the running app by tests/_docrows_editor_live.js."""

from __future__ import annotations

import pytest

from tests._live_server import run_node


@pytest.fixture(scope="module")
def seen(tmp_path_factory: pytest.TempPathFactory) -> dict:
    return run_node(tmp_path_factory.mktemp("docrows-editor"), "_docrows_editor_live.js")


def test_a_right_to_left_line_is_laid_out_that_way(seen: dict) -> None:
    by_text = {line["text"]: line for line in seen["doc"]}
    assert by_text["plain line"]["direction"] == "ltr", seen["doc"]
    item = next(line for text, line in by_text.items() if "פריט" in text)
    quote = next(line for text, line in by_text.items() if "ציטוט" in text)
    assert item["direction"] == "rtl" and item["hang"] != "0px", item
    assert quote["direction"] == "rtl" and quote["bar"] == "3px", quote
    assert seen["note"][0] == "ltr" and seen["note"][-1] == "rtl", seen["note"]


def test_ctrl_f_from_a_menu_over_a_note_finds_in_the_note(seen: dict) -> None:
    assert seen["find"] == {"note": True, "field": "search", "page": False}, seen["find"]
