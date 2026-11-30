"""Which tests assert on the text of a source file instead of on behaviour (L-general-9).

A test that reads `frontend/`, `src/` or the app's JS and greps it passes when the
text is there, not when the feature works, so a new one must say why behaviour
cannot be asserted: its module docstring carries the phrase `Reads source text
because`. The files that existed when the rule began are in
`tests/source_text_seed.json` and may only be removed. `scripts/gate.sh` prints the
count.

    python scripts/source_text_tests.py            # the count
    python scripts/source_text_tests.py --list     # the files
    python scripts/source_text_tests.py --seed     # rewrite the seed (only ever shorter)
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
SEED = TESTS / "source_text_seed.json"
PHRASE = "Reads source text because"
READS = re.compile(r"\.read_text\(|app_js_text\(|\.read_bytes\(")
SOURCE = re.compile(r'app_js_text\(|"frontend"|"src"|FRONTEND|SRC_DIR|\.js["\']|\.css["\']|\.html["\']|\.py["\']')


def source_text_tests() -> list[str]:
    found = []
    for path in sorted(TESTS.glob("test_*.py")):
        text = path.read_text(encoding="utf-8", errors="replace")
        if READS.search(text) and SOURCE.search(text):
            found.append(path.name)
    return found


def docstring(name: str) -> str:
    try:
        return ast.get_docstring(ast.parse((TESTS / name).read_text(encoding="utf-8"))) or ""
    except SyntaxError:
        return ""


def undeclared(seed: set[str] | None = None) -> list[str]:
    seed = set(json.loads(SEED.read_text(encoding="utf-8"))) if seed is None else seed
    return [n for n in source_text_tests() if n not in seed and PHRASE.lower() not in " ".join(docstring(n).split()).lower()]


if __name__ == "__main__":
    names = source_text_tests()
    if "--seed" in sys.argv:
        old = set(json.loads(SEED.read_text(encoding="utf-8"))) if SEED.exists() else None
        keep = names if old is None else [n for n in names if n in old]
        SEED.write_text(json.dumps(keep, indent=0) + "\n", encoding="utf-8")
        print(f"seed: {len(keep)} files")
    elif "--list" in sys.argv:
        print("\n".join(names))
    else:
        print(len(names))
