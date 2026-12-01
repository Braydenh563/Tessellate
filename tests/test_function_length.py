"""LEDGER L-world-class-905 (audit 1028 K25): no function over 150 lines.

At 2026-11-29 the longest function under `src/tessellate` is under the bar, so
the seed is empty and a function that crosses it fails; split it by step into
helpers, as the complexity ratchet asks (tests/test_complexity.py). Files over
800 lines are the other half of K24 (tests/test_file_size_ratchet_l624.py).

Reads source text because the rule is about the length of function definitions in the source, so the source is the thing under test.
"""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "tessellate"
BAR = 150


def _long() -> list[tuple[int, str]]:
    found = []
    for path in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = (node.end_lineno or node.lineno) - node.lineno + 1
                if length > BAR:
                    found.append(
                        (
                            length,
                            f"{path.relative_to(SRC).as_posix()}::{node.name} (line {node.lineno})",
                        )
                    )
    return sorted(found, reverse=True)


def test_no_function_is_over_150_lines():
    assert not _long(), f"split by step (longest first): {_long()[:5]}"
