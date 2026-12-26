"""Crafted text cannot make one sentence pattern run for seconds (L-general-3834).

Timed by growth, not by the clock: four times the text may take about four times as long, never
sixteen, whatever the computer. A run too short to time counts as fast.
"""

from __future__ import annotations

import importlib
import pkgutil
import re
import time
from datetime import datetime

import pytest

import tessellate
from tessellate.ai import composer_chat, composer_items, lexical_filing, promises_read, tool_say_links
from tessellate.api import bounds, chat_request, routes_document_story, wb_convert
from tessellate.core import webclip
from tessellate.core.lazyre import LazyPattern
from tessellate.entry import app_import, filing_offer, highlight_import, manager_text, meetings, people

#: Quicker than this at the longer length is fast, and too short to compare.
_FAST = 0.03


def _best(read, text: str) -> float:
    taken = []
    for _ in range(3):
        start = time.process_time()
        read(text)
        taken.append(time.process_time() - start)
        if taken[-1] < _FAST:
            break
    return min(taken)


def _grows_evenly(read, made) -> bool:
    long = _best(read, made(16_000))
    return long < _FAST or long < 9 * max(_best(read, made(4_000)), 0.001)


CASES = {
    "note of line breaks": (lexical_filing.clean, lambda n: f"a{chr(10) * n}b"),
    "a person's link": (people._TARGET.search, lambda n: f"@a{' ' * n}b"),
    "a heading's blanks": (meetings._HEADING.search, lambda n: f"#{' ' * n}"),
    "a heading's gaps": (meetings._HEADING.search, lambda n: f"# a{' ' * n}b"),
    "a labelled line": (meetings._LABELLED.search, lambda n: f"with: a{' ' * n}b"),
    "an embed": (manager_text.readable_embeds, lambda n: f"![[{' ' * n}"),
    "a clause": (filing_offer._to_a_stop, lambda n: f"a{' ' * n}b"),
    "a book's title": (highlight_import._KINDLE_HEAD.search, lambda n: f"a{' ' * n}b"),
    "a date added": (highlight_import._KINDLE_ADDED.search, lambda n: f"Added on a{' ' * n}b"),
    "a written date": (app_import._WRITTEN_KEYS.search, lambda n: f"date: a{' ' * n}b"),
    "an import's link": (app_import._REF.search, lambda n: f"![[{'a' * n}"),
    "a table rule": (tool_say_links._RULE.search, lambda n: f"|{'-' * n}x"),
    "a page's attributes": (lambda text: list(webclip._ATTR.finditer(text)), lambda n: "a" * n),
    "a document's heading": (routes_document_story._HEADING.search, lambda n: f"# a{' ' * n}b"),
    "an item's heading": (composer_items._HEADING.search, lambda n: f"# a{' ' * n}b"),
    "a drawn arrow": (wb_convert._PU_REL.search, lambda n: f'a "" {"-" * n}'),
    "a list of people": (promises_read._WHOSE.search, lambda n: "Mom, " * (n // 5)),
}


@pytest.mark.parametrize("name", list(CASES))
def test_four_times_the_text_is_not_sixteen_times_the_work(name):
    read, made = CASES[name]
    assert _grows_evenly(read, made)


def _patterns():
    """Every pattern a module holds at its top level, in a tuple or a dict too."""

    def within(value, depth=0):
        if isinstance(value, (re.Pattern, LazyPattern)):
            yield value
        elif depth < 4 and isinstance(value, (list, tuple, set, frozenset)):
            for one in value:
                yield from within(one, depth + 1)
        elif depth < 4 and isinstance(value, dict):
            yield from within([*value, *value.values()], depth)

    for module in pkgutil.walk_packages(tessellate.__path__, "tessellate."):
        if "__main__" in module.name or "desktop" in module.name:
            continue
        try:
            loaded = importlib.import_module(module.name)
        except ImportError:  # an optional library this computer lacks
            continue
        for name, value in list(vars(loaded).items()):
            for pattern in within(value):
                yield f"{module.name}.{name}", pattern


def test_a_line_pattern_does_not_start_across_line_breaks():
    r"""`^\s*` with MULTILINE reads a run of empty lines again from each of them: `^[^\S\n]*` does not."""
    held = list(_patterns())
    assert len(held) > 3000
    across = {where for where, p in held if int(p.flags) & re.M and str(p.pattern).replace("(?m)", "").startswith(r"^\s*")}
    assert not across, sorted(across)


@pytest.mark.parametrize("marks", [",", " ,", "\n,", "_", "=", "?!"])
def test_a_run_of_marks_in_a_question_is_cut(marks):
    body = chat_request.ChatRequest(question=f"when is{marks * 9_000}the dentist")
    assert len(body.question) < 250
    assert body.question.startswith("when is") and body.question.endswith("the dentist")
    if marks != marks.strip():
        assert body.question.split()[-2:] == ["the", "dentist"], body.question[-30:]


def test_the_marks_a_person_pastes_are_kept():
    table = "| a | b |\n" + "| --- " * 12 + "|\n" + "| 1 | 2 |\n" + "=" * 100
    assert bounds.squeeze_blanks(table) == table


@pytest.mark.parametrize("opening", ["Waiting on ", "I lent ", "Chase ", "Borrowed ", "Still have ", "The book is ", ""])
def test_a_note_of_many_names_is_read_at_once(opening):
    """Each "Mom" could be read two ways, so 28 in a row were 2 to the 28th: a short note, and it never came back."""
    names = ", ".join(["Mom"] * 14)
    text = f"{opening}{names} x"

    def read(text: str) -> None:
        promises_read.read_note(text, datetime(2026, 1, 1))

    assert _best(read, text) < 0.5
    assert _best(read, text.replace(names, f"{names}, {names}, {names}")) < 0.5


def test_which_one_is_is_read_one_way():
    question = "which one is" + " one is" * 16 + " x"
    assert _best(composer_chat._COMPARE.search, question + " one is" * 200) < 0.5


def test_people_are_still_read_as_they_were():
    found = [m["who"] for m in promises_read._WHOSE.finditer("Mom's bag, Mom Smith's car, Mommy's hat, Dad and Al Bo's van")]
    assert found == ["Mom", "Mom Smith", "Mommy", "Dad and Al Bo"]
