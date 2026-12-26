"""Source text: the finder is browser-only code, so its behaviour is read from the source. L-chat-958 and L-chat-959: Find anything draws no suggestion list under its own results, a row's snippet
does not open with its title again, and "In Default space" is left off when every row says it."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _run(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    return json.loads(subprocess.run([node, "-"], input=script, capture_output=True, text=True, check=True).stdout)


def _cut(name: str, start: str, end: str) -> str:
    js = (ROOT / "frontend/js" / name).read_text(encoding="utf-8")
    at = js.index(start)
    return js[at : js.index(end, at) + len(end)]


def test_the_space_is_left_off_when_every_row_says_the_same_one():
    js = (ROOT / "frontend/js/search.js").read_text(encoding="utf-8")
    assert "oneSpace = finderState.oneSpace(rows)" in js and 'oneSpace ? "" : hit.where' in js
    note, other, action = {"where": "In Default space"}, {"where": "In Work"}, {"kind": "action"}
    lists = [[note, note], [note, action, note], [note, other], [note], [note, {"where": ""}]]
    cut = _cut("search.js", "finderState.oneSpace = ", "\n};\n")
    said = _run(f"const finderState = {{}};{cut}console.log(JSON.stringify({json.dumps(lists)}.map(finderState.oneSpace)))")
    assert said == [True, True, False, False, False]


def test_the_suggestion_list_stays_down_while_results_are_drawn_under_the_box():
    js = (ROOT / "frontend/js/search-suggest.js").read_text(encoding="utf-8")
    assert 'input.id === "finder-input"' in js and '.finder-row' in js


def test_a_snippet_that_opens_with_the_row_title_drops_it():
    title = "The long title of a note about walls"
    hits = [
        {"title": title, "snippet": f"{title}: the lime mortar goes in last"},
        {"title": title, "snippet": title},
        {"title": title, "snippet": f"{title} r)."},
        {"title": title, "snippet": "Short."},
    ]
    script = (
        "const document = { createElement: () => ({}) }, wikiLinks = { shown: /x^/g };"
        "const renderInlineMarkdown = (el, text) => { el.text = text; };"
        + _cut("search-kinds.js", "  function snippetLine(hit) {", "\n  }\n")
        + f"console.log(JSON.stringify({json.dumps(hits)}.map((hit) => snippetLine(hit)?.text ?? null)))"
    )
    assert _run(script) == ["the lime mortar goes in last", None, None, "Short."]


def test_the_actions_are_read_again_once_a_guess_is_refused():
    """The first search for "insurance" kept "Your SearXNG instance": the word was read as a slip of "instance" until
    the server said it is a word, and only the command palette and Settings then looked again."""
    handler = _cut("search.js", 'document.addEventListener("meaning-ready"', "\n    });")
    run = (
        "let open = true, asked = 0, finderHits = [{ kind: 'action' }], heard;"
        "const overlay = { classList: { contains: () => !open } }, finderSearch = () => (asked += 1);"
        "const document = { addEventListener: (name, fn) => (heard = fn) };"
        f"{handler}"
        "const got = []; heard(); got.push(asked); finderHits = [{ kind: 'note' }]; heard(); got.push(asked);"
        "finderHits = [{ kind: 'action' }]; open = false; heard(); got.push(asked); console.log(JSON.stringify(got));"
    )
    assert _run(run) == [1, 1, 1]
