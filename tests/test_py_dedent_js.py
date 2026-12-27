"""Source text: the indent function is cut out of documents-code.js and run in node on a fake indent context.

Enter after `return`, `pass`, `break`, `continue` or `raise` in a Python file stayed in the block, so the next
line was unreachable code (roam 1227); VS Code steps back one level."""

from __future__ import annotations

import shutil

import pytest

from tests.test_wiki_rename_js import _function, _run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _asked(line: str, typed: bool = True):
    cx = (
        f"const line = {line!r};\n"
        "const cx = { unit: 4, simulatedBreak: %s,\n"
        "  state: { doc: { lineAt: () => ({ from: 0, text: line }) } },\n"
        "  lineIndent: () => line.length - line.trimStart().length };" % ("line.length" if typed else "null")
    )
    source = _function("documents-code.js", "docPyDedentAt")
    return _run(f"{source}\n{cx}\nconsole.log(JSON.stringify(docPyDedentAt(cx, line.length) ?? 'grammar'));")


@pytest.mark.parametrize("line", ["    return x * 2", "    pass", "    break", "    continue", "    raise ValueError('a(')", "        return"])
def test_enter_after_the_end_of_a_block_steps_back(line):
    assert _asked(line) == len(line) - len(line.lstrip()) - 4


@pytest.mark.parametrize("line", ["    return (", "    return [1,", "    returned = 1", "    x = 1", "    return a and \\", "return"])
def test_anything_still_open_or_at_the_edge_is_the_grammars(line):
    assert _asked(line) == ("grammar" if line != "return" else 0)


def test_reindenting_an_existing_line_is_left_to_the_grammar():
    assert _asked("    return x", typed=False) == "grammar"
