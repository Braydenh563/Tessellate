"""Source text: the notices and rows of L-documents-2129 live in browser code, so the sentences are pinned in the files and the Python trail is run."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"


def _runner():
    ns = {"__name__": "mm"}
    src = (ROOT / "src/tessellate/api/run_sandbox_assets/py_runner.py.txt").read_text(encoding="utf-8")
    try:
        exec(compile(src, "py_runner", "exec"), ns)
    except ImportError:
        return None
    return ns


def test_python_error_lists_the_calls_leading_to_it():
    ns = _runner()
    if ns is None:
        return
    rows = []
    code = "def inner():\n    1 / 0\n\ndef outer():\n    inner()\n\nouter()\n"
    ns["_mm_run"](code, lambda *a: rows.append(a))
    info = [r for r in rows if r[0] == "info"]
    assert [r[2] for r in info] == [7, 5]
    assert "outer" not in info[0][1] or "line 7" in info[0][1]
    assert rows[-1][0] == "error" and rows[-1][2] == 2


def test_run_says_it_skips_breakpoints():
    src = (JS / "documents-code-tools.js").read_text(encoding="utf-8")
    assert "Run does not stop at breakpoints. Press F5 to debug" in src
    assert "docDebugBreaks.before(prepared, type, id)" in (JS / "documents-code.js").read_text(encoding="utf-8")


def test_problems_panel_says_checking_is_off_when_large():
    src = (JS / "documents-code-run.js").read_text(encoding="utf-8")
    assert "Checking is off above" in src


def test_over_limit_save_offers_no_retry():
    src = (JS / "documents-save.js").read_text(encoding="utf-8")
    assert "error.status >= 400 && error.status < 500 ? {} : { action:" in src and "docSaveRetryOption(error)" in src


def test_references_menu_one_row_per_line():
    src = (JS / "documents-code-names.js").read_text(encoding="utf-8")
    assert "One row per line" in src


def test_a_failed_bare_assert_says_what_was_compared():
    """"the assert on this line was false" said nothing to fix (audit b3#29).
    Each side still runs once, and a written message is left alone."""
    ns = _runner()
    if ns is None:
        return
    rows = []
    code = (
        "calls = []\n"
        "def count(x):\n    calls.append(1)\n    return len(x)\n\n"
        "def test_eq():\n    assert count([]) == 1\n\n"
        "def test_in():\n    assert 3 in [1, 2]\n\n"
        "def test_none():\n    assert None is not None\n\n"
        "def test_said():\n    assert 1 == 2, 'my words'\n\n"
        "def test_bare():\n    assert False\n\n"
        "def test_once():\n    assert count([1]) < 5\n    assert len(calls) == 2\n"
    )
    counts = ns["_mm_tests"](code, lambda *a: None, lambda *row: rows.append(row))
    said = {row[0]: (row[1], row[3], row[4]) for row in rows}
    assert said["test_eq"] == ("fail", "AssertionError: assert 0 == 1", 7)
    assert said["test_in"][1] == "AssertionError: assert 3 in [1, 2]"
    assert said["test_none"][1] == "AssertionError: assert None is not None"
    assert said["test_said"][1] == "AssertionError: my words"
    assert said["test_bare"][1] == "AssertionError: the assert on this line was false."
    assert said["test_once"][0] == "pass" and counts == {"passed": 1, "failed": 5, "skipped": 0}
