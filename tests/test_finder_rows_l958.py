"""Source text: the list that never opens cannot be asserted from a run; the row words run in node (L-chat-958, L-chat-959).

Find anything: no suggestion list over the results, rows that do not repeat themselves (L-chat-958, L-chat-959).

Measured at 1440 with 'launch' typed over eight note rows: the list stood at 318,240 804x224 over the kind
tabs and the first rows, repeated their titles, and took the first Escape (the input still read 'launch');
the snippets began with the title again and every row ended 'In Default space'. Now there is no list once
a row is drawn, one Escape closes the panel, snippets start after the title and the shared space is left out.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, frontend_text

SEARCH = frontend_text("search.js")
KINDS = frontend_text("search-kinds.js")
SUGGEST = frontend_text("search-suggest.js")


def _function(name: str, text: str = KINDS) -> str:
    start = text.index(f"function {name}(")
    depth, i = 0, text.index("{", start)
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[start : j + 1]
    raise AssertionError(name)


def _run(call: str, spaces: list[dict]) -> object:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = f"const spacesCache = {json.dumps(spaces)};\n{_function('snippet')}\n{_function('where')}\nconsole.log(JSON.stringify({call}));"
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout)


SPACES = [{"name": "Default space"}, {"name": "Work"}]


@pytest.mark.parametrize(
    ("title", "snippet", "want"),
    [
        ("Launch risks", "Launch risks 1. The store review may slip.", "1. The store review may slip."),
        ("Launch plan", "Launch plan Launch plan Backlog Ship the editor", "Backlog Ship the editor"),
        ("Launch risks", "## Launch risks: the store review", "the store review"),
        ("Launch risks", "Launch risks", ""),
        ("Notes on launch", "The launch went well", "The launch went well"),
        ("", "No title at all", "No title at all"),
    ],
)
def test_a_snippet_starts_after_its_own_title(title: str, snippet: str, want: str) -> None:
    assert _run(f"snippet({json.dumps({'title': title, 'snippet': snippet})})", SPACES) == want


def test_the_space_is_said_only_when_it_tells_the_reader_something() -> None:
    here = json.dumps({"where": "In Default space"})
    assert _run(f"where({here}, true)", SPACES) == ""  # every row from one space
    assert _run(f"where({here}, false)", SPACES) == "In Default space"  # a mixed list names each
    assert _run(f"where({here}, false)", [{"name": "Default space"}]) == ""  # one space in the notebook
    note = json.dumps({"where": "On the note \u201cPlan\u201d"})
    assert _run(f"where({note}, true)", SPACES) == "On the note \u201cPlan\u201d"


def test_a_box_with_results_under_it_offers_no_list_and_no_escape_of_its_own() -> None:
    assert 'data-suggest-pane="finder-results"' in (JS_DIR.parent / "index.html").read_text(encoding="utf-8")
    covers = SUGGEST[SUGGEST.index("function searchSuggestCovers") : SUGGEST.index("function searchSuggestItems")]
    assert '.querySelector(".finder-row")' in covers
    assert re.search(r"function searchSuggestItems\(input\) \{\n\s+if \(searchSuggestCovers\(input\)\) return \[\];", SUGGEST)
    assert "if (searchSuggest.input.dataset.suggestPane) return;" in SUGGEST
    assert "window.fillSearchSuggest?.();" in _function("finderRender", SEARCH)
