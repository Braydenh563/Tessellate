"""Read mode is a place to act (the owner, 2026-12-22: "I want to be able to tick checkboxes and do similar actions in
the documents read mode"). A box ticks its own line, found by position; the whole drive is
`scratchpad/ui-sweeps/readmode.js`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import JS_DIR

CSS_DIR = Path(__file__).resolve().parents[1] / "frontend" / "css"
node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _js(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _node(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _tasks(body: str):
    return _node(
        f"const renderMarkdown = {{}};\n{_js('read-tasks.js')}\nconst t = renderMarkdown.tasks;\nconsole.log(JSON.stringify((() => {{ {body} }})()));"
    )


@node
def test_a_lines_marks_are_the_ones_the_page_draws():
    """Runs the shipped code in node: list, ordered, quoted and table marks count; code, a link and a remark do not."""
    lines = [
        "- [ ] a",
        "2. [x] b",
        "> - [ ] c",
        "| one | [ ] | [x]|",
        "Inline `[ ]` and [ ] here",
        "[x](url) [x]y",
        "- [ ] a %%[ ] no%%",
        "- **[x]** bold",
    ]
    assert _tasks(f"return {json.dumps(lines)}.map((l) => t.marksIn(l).map((m) => [m.at, m.done]));") == [
        [[3, False]], [[4, True]], [[5, False]], [[9, False], [15, True]], [[18, False]], [], [[3, False]], [[5, True]],
    ]  # fmt: skip


@node
def test_ticks_made_over_newer_words_land_on_them_or_say_no():
    """Two windows: this one ticked, the other wrote. Ticks alone move over; a real edit, or a line that can't be told apart, asks."""
    base = "- [ ] milk\n- [ ] eggs\n\nEnd"
    ticked = "- [ ] milk\n- [x] eggs\n\nEnd"
    newer = "# New heading\n\n- [x] milk\n- [ ] eggs\n\nEnd, and more words"
    ask = "return t.rebase(...{});"
    assert _tasks(ask.format(json.dumps([base, ticked, newer]))) == newer.replace(
        "- [ ] eggs", "- [x] eggs"
    )
    assert _tasks(ask.format(json.dumps([base, ticked + "!", newer]))) is None
    assert _tasks(ask.format(json.dumps([base, ticked, "- [ ] eggs\n- [ ] eggs"]))) is None
    twins = ["- [ ] milk\n- [ ] milk", "- [ ] milk\n- [x] milk", "- [x] milk\n- [ ] milk"]
    assert _tasks(ask.format(json.dumps(twins))) == "- [x] milk\n- [x] milk"


@node
def test_a_remark_that_takes_a_line_says_which():
    """A remark alone on its line goes whole; every line under it is one further down in the document than on the page."""
    text = _js("documents-comments.js")
    parse = text[text.index("  // DOC-COMMENT-BEGIN") : text.index("  // DOC-COMMENT-END")]
    source = "one\n\n%%alone%%\n\ntwo %%beside%% it\n%%again%%\nthree"
    gone, out = _node(
        f"{parse}\nconst gone = []; const out = docCommentStrip({json.dumps(source)}, gone); console.log(JSON.stringify([gone, out]));"
    )
    page, lines = out.split("\n"), source.split("\n")

    def back(line: int) -> int:
        for cut in gone:
            line += cut["count"] if line >= cut["line"] else 0
        return line

    assert gone and [
        lines[back(page.index(word))].split(" ")[0] for word in ("one", "two it", "three")
    ] == ["one", "two", "three"]


def test_every_item_carries_its_line_at_every_depth():
    """Source text: a callout, a quote with a list and a column pass their first line down, so a box names its own."""
    nav, md = _js("navigation.js"), _js("markdown.js")
    assert "function renderMarkdown(container, text, depth = 0, base = 0) {" in nav
    assert "li.dataset.srcLine = blockLine;" in nav
    assert "mdCalloutElement(quoted, depth, blockLine)" in nav and "depth + 1, line + 1);" in md
    assert "renderMarkdown.quote(host, body, depth + 1, blockLine)" in nav
    assert "renderMarkdown(spare, text, 0, lineBase)" in _js("documents-preview.js")


def test_a_wrapped_item_hangs_under_its_words():
    """Measured by the sweep (0px between an item's lines, was 25); the words' indent is given back to the box and to lists under it."""
    css = (CSS_DIR / "01-forms-settings.css").read_text(encoding="utf-8")
    rule = css.split("\n.md-task {")[1].split("}")[0]
    assert "padding-inline-start: 1.6em;" in rule
    assert (
        "margin-inline-start: -1.6em;"
        in css.split(".md-task > :is(input, .cm-md-task-hit, ul, ol) {")[1].split("}")[0]
    )
