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
    assert "docDebugBreaks.notice(prepared, type)" in (JS / "documents-code.js").read_text(encoding="utf-8")


def test_problems_panel_says_checking_is_off_when_large():
    src = (JS / "documents-code-run.js").read_text(encoding="utf-8")
    assert "Checking is off above" in src


def test_over_limit_save_offers_no_retry():
    src = (JS / "documents-save.js").read_text(encoding="utf-8")
    assert "error.status >= 400 && error.status < 500 ? undefined" in src and "docSaveRetryOption(error)" in src


def test_references_menu_one_row_per_line():
    src = (JS / "documents-code-tools.js").read_text(encoding="utf-8")
    assert "One row per line" in src
