"""Source text: two tests read ci.yml, which only GitHub can run; the rest run scripts/ci_red.py.

The reds of the last finished CI run, run again before a base is handed out or pushed.
"""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ci_red", ROOT / "scripts" / "ci_red.py")
ci_red = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci_red)

LOG = """2026-12-22T10:01:02.1234567Z tests/test_a.py::test_one PASSED
2026-12-22T10:01:03.1234567Z \x1b[31mFAILED\x1b[0m tests/test_a.py::\x1b[1mtest_two\x1b[0m - AssertionError: FAILED twice
2026-12-22T10:01:03.1234567Z \x1b[31mFAILED\x1b[0m tests/test_b.py::test_three[how do I {}-a note]
2026-12-22T10:01:03.1234567Z ERROR tests/test_c.py
2026-12-22T10:01:03.1234567Z ##[error]Process completed with exit code 1.
"""


def _job(name: str, conclusion: str, number: int = 1) -> dict:
    return {"name": name, "conclusion": conclusion, "id": number}


def test_the_failures_are_read_out_of_a_ci_log():
    assert ci_red.red_tests(LOG) == {"tests/test_a.py::test_two", "tests/test_b.py::test_three[how do I {}-a note]", "tests/test_c.py"}


def test_a_run_counts_only_when_one_version_finished_both_legs():
    one, two = "Tests (Python 3.11, leg 1 of 2)", "Tests (Python 3.12, leg 2 of 2)"
    assert not ci_red.whole([_job(one, "failure"), _job(two, "failure")])
    assert not ci_red.whole([_job(one, "failure"), _job("Tests (Python 3.11, leg 2 of 2)", "cancelled")])
    assert ci_red.whole([_job(one, "failure"), _job("Tests (Python 3.11, leg 2 of 2)", "success")])


def test_the_job_names_are_the_workflows_own():
    """Reads the workflow: a renamed job would make the script call every run unfinished, and only GitHub runs the file."""
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for name in ("Tests (Python ${{ matrix.python-version }}, leg ${{ matrix.shard }} of 2)", "Tests (PDF extra)", "Gate (lint set)"):
        assert f"name: {name}" in text
        assert ci_red.LEG.match(name.replace("${{ matrix.python-version }}", "3.12").replace("${{ matrix.shard }}", "1"))


@pytest.mark.parametrize("body, code", [("assert True", 0), ("assert False", 1)])
def test_the_exit_code_is_the_state_here_not_the_state_in_ci(tmp_path, monkeypatch, capsys, body, code):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text(f"def test_two():\n    {body}\n", encoding="utf-8")
    legs = [_job(f"Tests (Python 3.11, leg {n} of 2)", c, n) for n, c in ((1, "failure"), (2, "success"))]
    answers = {
        "runs?": json.dumps({"workflow_runs": [{"id": 8, "head_sha": "b" * 40, "created_at": "later"}, {"id": 7, "head_sha": "a" * 40, "created_at": "now"}]}),
        "runs/8/": json.dumps({"jobs": [_job("Gate (lint set)", "failure")]}),
        "runs/7/": json.dumps({"jobs": legs}),
        "jobs/1/": "x FAILED tests/test_a.py::test_two - boom\n",
    }
    monkeypatch.setattr(ci_red, "ROOT", tmp_path)
    monkeypatch.setattr(ci_red, "_git", lambda *a: "https://example.com/someone/thing.git")
    monkeypatch.setattr(ci_red, "_api", lambda path: next(v for k, v in answers.items() if k in path))
    monkeypatch.setattr("sys.argv", ["ci_red.py", "a-branch"])
    assert ci_red.main() == code
    out = capsys.readouterr().out
    assert "at aaaaaaaaaa" in out and "1 red in CI" in out
    assert ("tests/test_a.py::test_two" in out) == bool(code)


def test_a_push_does_not_cancel_the_run_that_would_name_the_reds():
    """Reads the workflow: only GitHub runs it, and a cancelled run is how the branch went 58 hours unseen."""
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "\n  cancel-in-progress: false\n" in text
