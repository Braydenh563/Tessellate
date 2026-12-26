"""Resolve a z-index to the integer it draws at (docs/DESIGN.md, Layers).

Components write `var(--layer-*)` or `calc(var(--layer-*) +/- n)` and the role
tokens in `00-tokens-shell.css :root` are themselves `calc` of a base step, so
an order test that read digits out of the stylesheet would find a token name.
These helpers read the tokens and return the number, so a test says what it
always said (A draws over B) without caring how the layer is spelled.

Not named `test_*.py` on purpose: pytest would collect it.
"""

from __future__ import annotations

import re
from functools import lru_cache

from tests._css_paths import CSS_DIR

#: One z-index value as a stylesheet spells it: an integer, `var(--layer-x)`, or
#: `calc(var(--layer-x) +/- n)` (one level of parentheses).
Z_VALUE = r"(-?\d+|var\(--layer-[\w-]+\)|calc\(\s*var\(--layer-[\w-]+\)\s*[+-]\s*\d+\s*\))"
#: `z-index: <value>` with the value captured.
Z_DECL = re.compile(r"z-index:\s*" + Z_VALUE)


@lru_cache(maxsize=1)
def _token_text() -> str:
    text = (CSS_DIR / "00-tokens-shell.css").read_text(encoding="utf-8")
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def layer_tokens(css: str | None = None) -> dict[str, str]:
    """`--layer-*` name to its declared value text, from `css` (default: the token block)."""
    text = _token_text() if css is None or "--layer-" not in css else re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return dict(re.findall(r"(--layer-[\w-]+)\s*:\s*([^;]+);", text))


def resolve_z(css: str | None, value: str) -> int:
    """The integer a z-index value draws at; `css` is any text holding the tokens (None reads the token block)."""
    tokens = layer_tokens(css)

    def one(expr: str) -> int:
        expr = expr.strip()
        if re.fullmatch(r"-?\d+", expr):
            return int(expr)
        var = re.fullmatch(r"var\((--layer-[\w-]+)\)", expr)
        if var:
            return one(tokens[var.group(1)])
        calc = re.fullmatch(r"calc\(\s*(.+?)\s*([+-])\s*(\d+)\s*\)", expr)
        if calc:
            base, sign, n = one(calc.group(1)), calc.group(2), int(calc.group(3))
            return base + n if sign == "+" else base - n
        raise AssertionError(f"not a z-index this helper resolves: {expr!r}")

    return one(value)


def z_in(block: str, css: str | None = None, *, last: bool = False) -> int:
    """Resolve the first (or last) `z-index` declaration in a rule body."""
    found = Z_DECL.findall(block)
    assert found, f"no z-index in {block[:80]!r}"
    return resolve_z(css, found[-1] if last else found[0])
