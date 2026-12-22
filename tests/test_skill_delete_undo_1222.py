"""Taking back one skill's delete leaves every other skill alone (hunt 2026-12-22).

Deleting a skill in the Library put two steps on the undo stack, its own and the
settings change under it: the first Ctrl+Z brought the skill back and the second
deleted it again. Each step also wrote the whole list as it once was, so a skill
made after the delete was gone when the delete was undone.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

DATA = (JS_DIR / "settings-data.js").read_text(encoding="utf-8")
SKILLS = (JS_DIR / "library-create-skills.js").read_text(encoding="utf-8")

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _slice(source: str, head: str, end: str) -> str:
    start = source.index(head)
    return source[start : source.index(end, start) + len(end)]


def _side(change: dict, side: str, now):
    script = (
        "let prefsCache = " + json.dumps({"skills": now}) + ";\n"
        + _slice(DATA, "  const settingItemKey = ", ";\n")
        + _slice(DATA, "  function settingPartsSide(", "\n  }\n")
        + _slice(DATA, "  function settingSide(", "\n  }\n")
        + f"console.log(JSON.stringify(settingSide({json.dumps(change)}, {json.dumps(side)}) ?? null));"
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


A, B, C = ({"name": name, "prompt": "Do it"} for name in "ABC")
B2 = {**B, "prompt": "Do it twice"}


def test_a_delete_from_the_library_is_one_step():
    """Read from source: the wiring between files, which only a browser would run end to end."""
    body = _slice(SKILLS, "async function deleteSavedSkill(", "\n}\n")
    assert "pushUndo(" not in body and "customSkills()" in body


@needs_node
def test_undo_puts_the_one_skill_back_among_the_later_ones():
    gone = {"key": "skills", "old": [A, B], "new": [B]}
    assert _side(gone, "old", [B, C]) == [A, B, C]
    assert _side(gone, "new", [A, B, C]) == [B, C]


@needs_node
def test_undo_of_an_add_or_an_edit_keeps_what_came_after():
    assert _side({"key": "skills", "old": [A], "new": [A, B]}, "old", [A, B, C]) == [A, C]
    assert _side({"key": "skills", "old": [A, B], "new": [A, B2]}, "old", [A, B2, C]) == [A, B, C]
    #: B was already deleted by hand: nothing to take out, and C is not part of it.
    assert _side({"key": "skills", "old": [A], "new": [A, B]}, "old", [A, C]) == [A, C]
    #: The first skill of all: nothing was set before it.
    first = {"key": "skills", "old": None, "unset": True, "new": [A]}
    assert _side(first, "old", [A, C]) == [C]
    assert _side(first, "old", [A]) is None


@needs_node
def test_a_new_order_and_a_plain_value_go_back_whole():
    assert _side({"key": "skills", "old": [A, B], "new": [B, A]}, "old", [B, A]) == [A, B]
    assert _side({"key": "theme", "old": "dark", "new": "light"}, "old", None) == "dark"
