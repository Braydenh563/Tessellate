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


def test_the_newest_finished_job_is_read_while_the_rest_of_its_run_goes_on(tmp_path, monkeypatch, capsys):
    """Waiting for a whole run had people chasing the reds of an older head."""
    newest = [_job("Tests (Python 3.13, leg 1 of 2)", None, 5), _job("Tests (PDF extra)", "failure", 6), _job("Lint (ruff)", "failure", 9)]
    answers = {
        "runs?": json.dumps({"workflow_runs": [{"id": n, "head_sha": c * 40, "created_at": "t"} for n, c in ((9, "c"), (8, "b"), (7, "a"))]}),
        "runs/9/": json.dumps({"jobs": [_job("Gate (lint set)", None)]}),
        "runs/8/": json.dumps({"jobs": newest}),
        "jobs/6/": "x FAILED tests/test_new.py::test_two - boom\n",
    }
    monkeypatch.setattr(ci_red, "_git", lambda *a: "https://example.com/someone/thing.git")
    monkeypatch.setattr(ci_red, "_api", lambda path: next(v for k, v in answers.items() if k in path))
    monkeypatch.setattr("sys.argv", ["ci_red.py", "a-branch", "--list"])
    monkeypatch.setattr(ci_red, "ROOT", tmp_path)
    ci_red.main()
    out = capsys.readouterr().out
    assert "at bbbbbbbbbb" in out and "1 red in 1 finished test jobs; still running, so not read: Tests (Python 3.13, leg 1 of 2)\n" in out


def _run(monkeypatch, tmp_path, *runs: list[dict]) -> int:
    """The script against these runs' jobs, newest first; job 1's log has one red."""
    answers = {"runs?": json.dumps({"workflow_runs": [{"id": n, "head_sha": str(n) * 40, "created_at": "t"} for n in range(len(runs))]})}
    answers |= {f"runs/{n}/": json.dumps({"jobs": jobs}) for n, jobs in enumerate(runs)}
    answers["jobs/1/"] = "x FAILED tests/test_a.py::test_two - boom\n"
    monkeypatch.setattr(ci_red, "ROOT", tmp_path)
    monkeypatch.setattr(ci_red, "_git", lambda *a: "https://example.com/someone/thing.git")
    monkeypatch.setattr(ci_red, "_api", lambda path: next(v for k, v in answers.items() if k in path))
    monkeypatch.setattr("sys.argv", ["ci_red.py", "a-branch", "--list"])
    return ci_red.main()


LEG_ONE, LEG_TWO = "Tests (Python 3.11, leg 1 of 2)", "Tests (Python 3.11, leg 2 of 2)"


def test_a_run_where_only_the_gate_or_the_pdf_job_passed_is_passed_over(tmp_path, monkeypatch, capsys):
    """It said "0 red" for a newer run whose legs were cancelled, with an older run's leg red."""
    newer = [_job("Gate (lint set)", "success"), _job("Tests (PDF extra)", "success"), _job(LEG_ONE, "cancelled")]
    _run(monkeypatch, tmp_path, newer, [_job(LEG_ONE, "failure")])
    out = capsys.readouterr().out
    assert "at 1111111111" in out and "1 red in 1 finished" in out


def test_a_cancelled_leg_is_named(tmp_path, monkeypatch, capsys):
    _run(monkeypatch, tmp_path, [_job(LEG_ONE, "success"), _job(LEG_TWO, "cancelled", 2)])
    assert f"cancelled, so not read: {LEG_TWO}" in capsys.readouterr().out


def test_no_leg_read_is_never_nought_red(tmp_path, monkeypatch, capsys):
    assert _run(monkeypatch, tmp_path, [_job("Gate (lint set)", "success"), _job(LEG_ONE, "cancelled")], [_job(LEG_TWO, None)]) == 1
    out = capsys.readouterr().out
    assert "unknown" in out and "0 red" not in out


def test_the_job_names_are_the_workflows_own():
    """Reads the workflow: a renamed job would make the script call every run unfinished, and only GitHub runs the file."""
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for name in ("Tests (Python ${{ matrix.python-version }}, leg ${{ matrix.shard }} of 2)", "Tests (PDF extra)", "Gate (lint set)"):
        assert f"name: {name}" in text
        job = name.replace("${{ matrix.python-version }}", "3.12").replace("${{ matrix.shard }}", "1")
        assert ci_red.LEG.match(job)
        assert bool(ci_red.SUITE.match(job)) == ("matrix" in name)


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
    assert "at aaaaaaaaaa" in out and "1 red in 2 finished" in out
    assert ("tests/test_a.py::test_two" in out) == bool(code)


def test_a_push_does_not_cancel_the_run_that_would_name_the_reds():
    """Reads the workflow: only GitHub runs it, and a cancelled run is how the branch went 58 hours unseen."""
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "\n  cancel-in-progress: false\n" in text
