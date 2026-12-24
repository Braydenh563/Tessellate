"""New code lines stay readable: a line of more than 160 characters added since a base is refused (L-general-3707).

    python scripts/long_lines.py BASE          # the lines this tree adds since BASE; exit 1 when there are any
    python scripts/long_lines.py --staged      # the lines the index adds since HEAD

The 800-line bar this replaces counted lines, so code was packed into longer ones and moved into more files: from
2026-10-05 to 12-22 the JS files went from 93 to 686 and the JS lines over 120 characters from 1,917 to 12,466. Only
lines a change adds are read, so nothing old has to move, a merge of two branches cannot turn it red, and no number
has to be raised. What a line cannot be cut in is not counted: the words inside its quotes (a sentence, a selector,
an SVG path) and a link in a comment. Vendored files, fixtures and markup are not code of ours to wrap.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIMIT = 160
PATHS = ("src/*.py", "scripts/*.py", "tests/*.py", "frontend/js/*.js", "frontend/css/*.css", ":!src/tessellate/vendor", ":!tests/fixtures")
QUOTED = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'|`(?:[^`\\$]|\\.|\$(?!\{))*`")
LINK = re.compile(r"https?://\S+")


def length(line: str) -> int:
    """A line's length with each quoted text and link counted as nothing."""
    return len(LINK.sub("", QUOTED.sub('""', line)).rstrip())


def added(diff: str) -> list[tuple[str, int, str]]:
    """(file, line number, text) of each line a `git diff -U0` adds."""
    out, name, at = [], "", 0
    for line in diff.split("\n"):
        if line.startswith("+++ "):
            name = line[4:].removeprefix("b/").strip()
        elif line.startswith("@@"):
            at = int(re.search(r"\+(\d+)", line).group(1))
        elif line.startswith("+"):
            out.append((name, at, line[1:]))
            at += 1
    return out


def moved(diff: str) -> set[str]:
    """Lines the diff also takes away: moved from one file to another, not written now."""
    return {ln[1:].strip() for ln in diff.split("\n") if ln.startswith("-") and not ln.startswith("---")}


def too_long(diff: str) -> list[str]:
    old = moved(diff)
    return [f"{f}:{n}: {length(t)} characters" for f, n, t in added(diff) if length(t) > LIMIT and t.strip() not in old]


def main(argv: list[str]) -> int:
    against = ["--cached", "HEAD"] if argv[:1] == ["--staged"] else argv[:1] or ["HEAD"]
    # A base this checkout does not have is an error, never an empty diff that reads as clean.
    done = subprocess.run(["git", "diff", "-U0", "--no-color", "--no-ext-diff", *against, "--", *PATHS], cwd=ROOT,
                          capture_output=True, text=True, errors="replace", check=False)
    if done.returncode:
        print(f"long_lines: {done.stderr.strip()[:200]}")
        return 2
    found = too_long(done.stdout)
    if found:
        print(f"{len(found)} new lines over {LIMIT} characters (quoted text not counted); break them:")
        print("\n".join(found))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
