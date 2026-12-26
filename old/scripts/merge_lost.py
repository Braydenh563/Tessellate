"""What a merge dropped that nobody removed: `python scripts/merge_lost.py [merge]` (-v lists the removals too).

A conflict settled by taking one side whole loses the other side's new markup without a word (the Update rates button,
2026-12-22). Prints each id, function and CSS name one parent had and the merge has not, unless the other parent took
it out of what they both came from. No output and exit 0 is the pass.
"""

from __future__ import annotations

import re
import subprocess
import sys

KINDS = {
    ".html": (("id", re.compile(r'\sid="([\w-]+)"')),),
    ".js": (("function", re.compile(r"\bfunction (\w+)\(")),),
    ".py": (("def", re.compile(r"^\s*(?:async )?def (\w+)\(", re.M)),),
    ".css": (("css", re.compile(r"([.#][a-zA-Z][\w-]+)(?=[^{};]*\{)")),),
}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout


def names(commit: str) -> dict[tuple[str, str], str]:
    """Every (kind, name) the app's own source declares at a commit, and one file it is in."""
    found: dict[tuple[str, str], str] = {}
    for path in git("ls-tree", "-r", "--name-only", commit, "frontend", "src").splitlines():
        kinds = KINDS.get("." + path.rsplit(".", 1)[-1])
        if not kinds or "vendor" in path:
            continue
        text = git("show", f"{commit}:{path}")
        for kind, pattern in kinds:
            for name in pattern.findall(text):
                found[(kind, name)] = path
    return found


def lost(merge: str) -> tuple[list[str], list[str]]:
    first, second = f"{merge}^1", f"{merge}^2"
    base, ours, theirs, result = (names(c) for c in (git("merge-base", first, second).strip(), first, second, merge))
    dropped, removed = [], []
    for side, had, other in (("the branch", ours, theirs), ("what was merged in", theirs, ours)):
        for key in sorted(set(had) - set(result)):
            line = f"{key[0]} {key[1]} ({had[key]}), from {side}"
            (removed if key in base and key not in other else dropped).append(line)
    return dropped, removed


def main(args: list[str]) -> int:
    merge = next((a for a in args if not a.startswith("-")), "HEAD")
    dropped, removed = lost(merge)
    for line in dropped:
        print("lost:", line)
    if "-v" in args:
        for line in removed:
            print("removed on purpose:", line)
    return 1 if dropped else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
