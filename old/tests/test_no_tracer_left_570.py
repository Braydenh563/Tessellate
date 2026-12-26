"""L-general-570: the conftest guard sees a tracer, profiler or tracemalloc left changed."""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_a_test_that_leaves_a_tracer_fails(tmp_path):
    (tmp_path / "test_leaky.py").write_text(
        textwrap.dedent(
            """
            import sys
            def test_leaks():
                sys.setprofile(lambda *a: None)
            """
        )
    )
    conf = (ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")
    start = conf.index("@pytest.fixture(autouse=True)\ndef _no_tracer_left_behind")
    end = conf.index("#: The suite's fixed day")
    (tmp_path / "conftest.py").write_text("import sys\nimport pytest\n\n" + conf[start:end])
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(tmp_path)],
        capture_output=True, text=True, cwd=tmp_path,
    )
    assert done.returncode != 0
    assert "left a tracer" in done.stdout
