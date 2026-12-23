"""The gate picks the tests a change can break by what they run and name (L-general-3701)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pick_tests, node_scripts = _script("pick_tests"), _script("node_scripts")

SOURCE = "LIMIT = 3\n\n\ndef inner():\n    return LIMIT\n\n\ndef other():\n    return 1\n"
DIFF = """diff --git a/src/tessellate/x.py b/src/tessellate/x.py
--- a/src/tessellate/x.py
+++ b/src/tessellate/x.py
@@ -9 +9 @@ def other():
-    return "the old words"
+    return 1
"""


def _scores(diff: str, tests: dict[str, str], ran: dict[str, list[str]]) -> dict[str, float]:
    return pick_tests.scores(pick_tests.Change(diff), tests, ran, lambda name: SOURCE)


def test_a_test_that_runs_the_changed_function_is_picked_without_naming_it():
    tests = {"tests/test_a.py": "assert app()", "tests/test_b.py": "assert app()"}
    score = _scores(DIFF, tests, {"src/tessellate/x.py::other": ["tests/test_a.py"], "src/tessellate/x.py::inner": ["tests/test_b.py"]})
    assert score.get("tests/test_a.py") == 1 and "tests/test_b.py" not in score


def test_a_changed_constant_touches_the_functions_that_use_it():
    diff = DIFF.replace("@@ -9 +9 @@ def other():", "@@ -1 +1 @@").replace("    return 1", "LIMIT = 3")
    assert pick_tests.touched(pick_tests.Change(diff), lambda name: SOURCE) == {"src/tessellate/x.py::inner"}


def test_a_test_that_quotes_words_taken_out_is_picked():
    score = _scores(DIFF, {"tests/test_a.py": 'assert "the old words" in page', "tests/test_b.py": "assert page"}, {})
    assert score["tests/test_a.py"] > 1 and "tests/test_b.py" not in score


def test_the_time_goes_to_what_is_worth_most_for_its_seconds():
    """One slow file costs what hundreds of quick ones do; a changed test runs whatever it costs."""
    score = {"slow": 2.0, "quick": 1.0, "mine": 1000.0, "stranger": 0.01}
    taken, left = pick_tests.pick(score, {"slow": 100.0, "quick": 0.1, "mine": 500.0, "stranger": 0.1}, 520.0)
    assert taken == ["mine", "quick"] and sorted(left) == ["slow", "stranger"]


def test_a_test_naming_a_changed_function_is_never_dropped_for_its_score():
    tests = {f"tests/test_{n}.py": "def test_x():\n    distinctive_name()" for n in range(40)}
    diff = DIFF.replace("def other():", "def distinctive_name():")
    taken, _ = pick_tests.pick(_scores(diff, tests, {}), {}, 1000.0)
    assert len(taken) == 40


def test_the_map_joins_what_each_worker_recorded(tmp_path):
    for n, test in enumerate(("tests/test_a.py", "tests/test_b.py")):
        (tmp_path / f"map-{n}.json").write_text(json.dumps({"ran": {test: ["src/x.py::f"]}, "secs": {test: 1.5}}))
    assert pick_tests.build(tmp_path) == {
        "ran": {"src/x.py::f": ["tests/test_a.py", "tests/test_b.py"]}, "secs": {"tests/test_a.py": 1.5, "tests/test_b.py": 1.5}}


def test_a_name_declared_twice_in_a_built_script_is_found(tmp_path):
    """Two merged branches that each added one stub; a piece of a script with places to fill says nothing."""
    twice = tmp_path / "test_twice.py"
    twice.write_text('SCRIPT = f"""\nconst stub = () => 1;\n{body}\nconst stub = () => 2;\n"""\n')
    piece = tmp_path / "test_piece.py"
    piece.write_text('SCRIPT = """\nconst a = %s;\nconst b = { ...\n"""\n')
    assert node_scripts.faults([twice, piece]) == ["test_twice.py:1: Identifier 'stub' has already been declared"]


def test_no_script_a_test_builds_declares_a_name_twice():
    assert node_scripts.faults(sorted((ROOT / "tests").glob("*.py"))) == []
