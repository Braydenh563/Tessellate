"""Source text: the rule covers every stylesheet; what a browser computes was measured by hand.

`overflow-clip-margin` is computed as 0 when its value is maths and no box keyword comes first.

Measured in Chromium 159: `var(--space-5)` (a `calc()`) read 0px, so the Appearance folds clipped the rings
their margin was there to keep; `padding-box var(--space-5)` read 12.8px. A plain length needs no keyword.
"""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"
MATHS = re.compile(r"(?:calc|min|max|clamp)\(")


def _sheets() -> dict[str, str]:
    return {path.name: re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S) for path in sorted(CSS.glob("*.css"))}


def _is_maths(value: str, tokens: dict[str, list[str]], seen: frozenset = frozenset()) -> bool:
    if MATHS.search(value):
        return True
    return any(
        _is_maths(said, tokens, seen | {name})
        for name in re.findall(r"var\(\s*(--[\w-]+)", value)
        if name not in seen
        for said in tokens.get(name, [])
    )


def test_a_computed_clip_margin_names_its_box_first():
    sheets = _sheets()
    tokens: dict[str, list[str]] = {}
    for text in sheets.values():
        for name, value in re.findall(r"(--[\w-]+)\s*:\s*([^;{}]+)", text):
            tokens.setdefault(name, []).append(value)
    bad = [
        f"{sheet}: {value.strip()}"
        for sheet, text in sheets.items()
        for value in re.findall(r"overflow-clip-margin\s*:\s*([^;}]+)", text)
        if not re.match(r"\s*(?:content|padding|border)-box\b", value) and _is_maths(value, tokens)
    ]
    assert not bad, f"computed as 0px: start the value with padding-box: {bad}"
