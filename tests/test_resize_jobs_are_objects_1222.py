"""A resize job is `{ read, write }` (prefs.js). A bare function passed to
`observeSize` is taken without complaint and never runs: Find anything's row of
kinds was drawn for the width it opened at and never fitted again."""

import re

from tests._app_js import JS_DIR

CALL = re.compile(r"\b(?:observeSize|onViewportResize|resizeNextFrame)\(([^\n]*)")


def test_no_resize_job_is_a_bare_function():
    """A rule over every script: a bare function throws nothing and never runs, so only the source shows it."""
    bad = []
    for path in sorted(JS_DIR.glob("*.js")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for args in CALL.findall(line):
                # The job is the last thing before any options: an arrow or a
                # `function` that is not a member of an object literal.
                if re.match(r"[^{]*(?:\([\w, ]*\)|\b\w+) => |[^{]*\bfunction\b", args) and "function " not in line[: line.find("(")]:
                    bad.append(f"{path.name}:{number}: {line.strip()[:120]}")
    assert not bad, bad


def test_the_finders_kind_row_fits_again_when_its_width_changes():
    """Node has no layout to resize, so the line that asks for the refit is read."""
    text = (JS_DIR / "search-kinds.js").read_text(encoding="utf-8")
    assert "observeSize(bar, { write: render }, true)" in text
